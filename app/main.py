"""FastAPI entry point for shot2latex v0.0.1."""

from __future__ import annotations

import logging
import threading
import time
from contextlib import asynccontextmanager
from typing import Any, Dict, Optional

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.concurrency import run_in_threadpool

from . import __version__
from .config import WEB_DIR, apply_model_cache_env, load_config, llm_api_key, public_config
from .engines import EngineError, EngineUnavailable, describe, get_engine
from .postprocess import clean_latex
from .preprocess import preprocess_bytes

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)-7s %(name)s: %(message)s",
)
logger = logging.getLogger("shot2latex")

MAX_UPLOAD_BYTES = 10 * 1024 * 1024
ALLOWED_TYPES = {
    "image/png": "png",
    "image/jpeg": "jpg",
    "image/jpg": "jpg",
    "image/bmp": "bmp",
    "image/x-ms-bmp": "bmp",
    "application/octet-stream": "unknown",
}

CONFIG: Dict[str, Any] = {}
STATE: Dict[str, Any] = {"ready": False, "error": "", "engine": "", "loading": False}


def _warmup(engine_name: str) -> None:
    STATE["loading"] = True
    try:
        engine = get_engine(engine_name, CONFIG)
        engine.warmup()
        STATE["ready"] = True
        STATE["error"] = ""
        STATE["engine"] = engine_name
        logger.info("engine '%s' warmed up", engine_name)
    except Exception as exc:  # noqa: BLE001 - reported through /api/status
        STATE["ready"] = False
        STATE["error"] = str(exc)
        STATE["engine"] = engine_name
        logger.error("engine warmup failed: %s", exc)
    finally:
        STATE["loading"] = False


@asynccontextmanager
async def lifespan(_: FastAPI):
    global CONFIG
    apply_model_cache_env()
    CONFIG = load_config()
    engine_name = str(CONFIG.get("engine") or "rapid_latex")
    STATE["engine"] = engine_name
    threading.Thread(target=_warmup, args=(engine_name,), daemon=True, name="warmup").start()
    logger.info("shot2latex v%s starting, engine=%s", __version__, engine_name)
    yield


app = FastAPI(title="shot2latex", version=__version__, lifespan=lifespan)


@app.get("/api/status")
async def status() -> Dict[str, Any]:
    return {
        "version": __version__,
        "ready": STATE["ready"],
        "loading": STATE["loading"],
        "engine": STATE["engine"],
        "error": STATE["error"],
        "engines": describe(CONFIG),
        "config": public_config(CONFIG),
        "has_llm_key": bool(llm_api_key(CONFIG)),
    }


@app.get("/api/engines")
async def engines() -> Dict[str, Any]:
    return {"engines": describe(CONFIG), "current": STATE["engine"]}


@app.post("/api/recognize")
async def recognize(
    file: UploadFile = File(...),
    engine: Optional[str] = Form(default=None),
) -> JSONResponse:
    content_type = (file.content_type or "").lower()
    if content_type not in ALLOWED_TYPES:
        raise HTTPException(
            status_code=415,
            detail=f"不支持的文件类型：{content_type or '未知'}，请上传 png / jpg / bmp 图片",
        )

    data = await file.read()
    if not data:
        raise HTTPException(status_code=400, detail="文件内容为空")
    if len(data) > MAX_UPLOAD_BYTES:
        raise HTTPException(
            status_code=413,
            detail=f"图片过大（{len(data) / 1048576:.1f}MB），上限 10MB",
        )

    engine_name = (engine or STATE.get("engine") or "rapid_latex").strip()
    try:
        recogniser = get_engine(engine_name, CONFIG)
    except EngineUnavailable as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    def _run() -> str:
        image, _size = preprocess_bytes(data)
        return clean_latex(recogniser.recognize(image))

    started = time.perf_counter()
    try:
        latex = await run_in_threadpool(_run)
    except EngineError as exc:
        logger.warning("recognise failed (%s): %s", engine_name, exc)
        raise HTTPException(status_code=500, detail=str(exc)) from exc
    except HTTPException:
        raise
    except Exception as exc:  # noqa: BLE001 - guard against odd decoder errors
        logger.exception("recognise crashed")
        raise HTTPException(status_code=500, detail=f"识别失败：{exc}") from exc

    elapsed = int((time.perf_counter() - started) * 1000)
    if not latex:
        raise HTTPException(status_code=422, detail="识别结果为空，请换一张更清晰的公式截图")
    return JSONResponse(
        {
            "latex": latex,
            "engine": engine_name,
            "elapsed_ms": elapsed,
            "filename": file.filename or "clipboard",
        }
    )


@app.get("/")
async def index() -> FileResponse:
    page = WEB_DIR / "index.html"
    if not page.exists():
        raise HTTPException(status_code=500, detail="缺少 web/index.html")
    return FileResponse(page, headers={"Cache-Control": "no-store"})


if WEB_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(WEB_DIR)), name="static")


def main() -> None:
    import uvicorn

    cfg = load_config()
    server = cfg.get("server", {})
    uvicorn.run(
        "app.main:app",
        host=str(server.get("host") or "127.0.0.1"),
        port=int(server.get("port") or 8000),
        reload=False,
    )


if __name__ == "__main__":
    main()
