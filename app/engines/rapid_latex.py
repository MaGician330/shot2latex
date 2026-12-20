"""Default local engine: RapidLaTeX-OCR (ONNX, CPU).

The upstream package downloads its weights from a GitHub release into
``site-packages`` and accepts only paths/bytes/ndarrays.  We instead fetch the
weights into ``models/rapid_latex`` (inside the project) through a mirror and
hand the explicit paths to ``LaTeXOCR``.
"""

from __future__ import annotations

import logging
import os
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any, Dict, List, Tuple

import numpy as np
from PIL import Image

from ..config import PROJECT_ROOT, apply_model_cache_env
from .base import EngineError, EngineUnavailable, OcrEngine

logger = logging.getLogger("shot2latex.engines.rapid_latex")

RELEASE_URL = "https://github.com/RapidAI/RapidLaTeXOCR/releases/download/v0.0.0"
DEFAULT_PREFIXES: List[str] = [
    "",
    "https://ghproxy.net/",
    "https://gh-proxy.com/",
]


def mirror_prefixes() -> List[str]:
    """Extra download prefixes can be injected via SHOT2LATEX_MODEL_MIRROR."""
    extra = [
        item.strip()
        for item in os.environ.get("SHOT2LATEX_MODEL_MIRROR", "").split(",")
        if item.strip()
    ]
    return extra + DEFAULT_PREFIXES

MODEL_FILES = ("image_resizer.onnx", "encoder.onnx", "decoder.onnx", "tokenizer.json")


MIN_SPEED_BYTES = 30 * 1024
SPEED_WINDOW_SEC = 15.0


def _fetch(url: str, target: Path, timeout: int = 30) -> None:
    tmp = target.with_suffix(target.suffix + ".part")
    request = urllib.request.Request(url, headers={"User-Agent": "shot2latex/0.0.1"})
    started = time.time()
    with urllib.request.urlopen(request, timeout=timeout) as response, open(tmp, "wb") as handle:
        total = int(response.headers.get("content-length") or 0)
        written = 0
        while True:
            chunk = response.read(256 * 1024)
            if not chunk:
                break
            handle.write(chunk)
            written += len(chunk)
            elapsed = time.time() - started
            if elapsed > SPEED_WINDOW_SEC and written / elapsed < MIN_SPEED_BYTES:
                raise IOError(
                    f"下载速度过低（{written / elapsed / 1024:.0f} KB/s），已放弃该来源"
                )
    size = tmp.stat().st_size
    if total and size < total:
        tmp.unlink(missing_ok=True)
        raise IOError(f"{target.name} 下载不完整（{size}/{total} 字节）")
    os.replace(tmp, target)


def auto_download_enabled() -> bool:
    return os.environ.get("SHOT2LATEX_AUTO_DOWNLOAD", "1") not in ("0", "false", "False")


def ensure_models(model_dir: Path, allow_download: bool = True) -> Dict[str, Path]:
    model_dir.mkdir(parents=True, exist_ok=True)
    paths: Dict[str, Path] = {}
    for name in MODEL_FILES:
        target = model_dir / name
        if not target.exists() or target.stat().st_size == 0:
            if not allow_download:
                raise EngineError(
                    f"缺少模型文件 {name}。请把它们放进 {model_dir}，"
                    "或运行 .venv\\Scripts\\python fetch_models.py 下载。"
                )
            errors: List[str] = []
            for prefix in mirror_prefixes():
                url = f"{prefix}{RELEASE_URL}/{name}"
                try:
                    logger.info("downloading %s from %s", name, prefix or "github.com")
                    _fetch(url, target)
                    break
                except (urllib.error.URLError, OSError, TimeoutError) as exc:
                    errors.append(f"{prefix or 'github.com'}: {exc}")
                    logger.warning("mirror failed for %s (%s)", name, exc)
            else:
                raise EngineError(
                    f"模型文件 {name} 下载失败。已尝试的源：\n  "
                    + "\n  ".join(errors)
                    + f"\n可手动下载到 {model_dir} 后重试。"
                )
        paths[name] = target
    return paths


class RapidLatexEngine(OcrEngine):
    name = "rapid_latex"
    label = "RapidLaTeX-OCR (ONNX, 本地免费)"

    def __init__(self, engine_cfg: Dict[str, Any]):
        self._cfg = engine_cfg or {}
        self._model = None
        self._lock = threading.Lock()

    def _model_dir(self) -> Path:
        raw = str(self._cfg.get("model_dir") or "models/rapid_latex")
        path = Path(raw)
        if not path.is_absolute():
            path = PROJECT_ROOT / path
        return path

    def _load(self) -> None:
        if self._model is not None:
            return
        with self._lock:
            if self._model is not None:
                return
            apply_model_cache_env()
            try:
                from rapid_latex_ocr import LaTeXOCR
            except ImportError as exc:
                raise EngineUnavailable(
                    f"rapid_latex 引擎依赖导入失败：{exc}。"
                    "请执行 .venv\\Scripts\\python -m pip install -r requirements.txt"
                ) from exc

            files = ensure_models(self._model_dir(), allow_download=auto_download_enabled())
            try:
                self._model = LaTeXOCR(
                    image_resizer_path=str(files["image_resizer.onnx"]),
                    encoder_path=str(files["encoder.onnx"]),
                    decoder_path=str(files["decoder.onnx"]),
                    tokenizer_json=str(files["tokenizer.json"]),
                )
            except Exception as exc:  # noqa: BLE001 - onnx load errors
                raise EngineError(f"模型加载失败：{exc}") from exc
            logger.info("rapid_latex model ready (%s)", self._model_dir())

    def warmup(self) -> None:
        self._load()

    def recognize(self, image: Image.Image) -> str:
        self._load()
        assert self._model is not None
        array = np.array(image.convert("RGB"))
        try:
            result: Tuple[str, float] = self._model(array)
        except Exception as exc:  # noqa: BLE001 - inference errors
            raise EngineError(f"识别失败：{exc}") from exc
        latex = result[0] if isinstance(result, tuple) else result
        if not isinstance(latex, str):
            raise EngineError("识别结果格式异常")
        return latex

    def close(self) -> None:
        self._model = None
