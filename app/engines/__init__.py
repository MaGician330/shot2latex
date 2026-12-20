"""Engine registry with lazy loading."""

from __future__ import annotations

import importlib
import importlib.util
import logging
import threading
from typing import Any, Dict, List, Optional

from .base import EngineError, EngineUnavailable, OcrEngine

logger = logging.getLogger("shot2latex.engines")

_SPECS: Dict[str, Dict[str, str]] = {
    "rapid_latex": {
        "module": "app.engines.rapid_latex",
        "cls": "RapidLatexEngine",
        "label": "RapidLaTeX-OCR (ONNX, 本地免费)",
        "requires": "rapid_latex_ocr",
    },
    "pix2tex": {
        "module": "app.engines.pix2tex_engine",
        "cls": "Pix2TexEngine",
        "label": "pix2tex / LaTeX-OCR (PyTorch)",
        "requires": "pix2tex",
    },
    "llm_vision": {
        "module": "app.engines.llm_vision",
        "cls": "LlmVisionEngine",
        "label": "LLM 视觉模型 (OpenAI 兼容 API)",
        "requires": "",
    },
}

_lock = threading.Lock()
_instances: Dict[str, OcrEngine] = {}


def _spec(name: str) -> Dict[str, str]:
    spec = _SPECS.get(name)
    if spec is None:
        raise EngineUnavailable(f"未知引擎：{name}（可选：{', '.join(_SPECS)}）")
    return spec


def is_installed(name: str) -> bool:
    spec = _spec(name)
    requirement = spec["requires"]
    if not requirement:
        return True
    return importlib.util.find_spec(requirement) is not None


def get_engine(name: str, cfg: Optional[Dict[str, Any]] = None) -> OcrEngine:
    with _lock:
        cached = _instances.get(name)
        if cached is not None:
            return cached
        spec = _spec(name)
        if not is_installed(name):
            raise EngineUnavailable(
                f"引擎 {name} 的依赖未安装（需要 pip 安装 {spec['requires']}）。"
                "请先安装，或把 config.json 的 engine 改回 rapid_latex。"
            )
        try:
            module = importlib.import_module(spec["module"])
            factory = getattr(module, spec["cls"])
            engine_cfg = (cfg or {}).get("engines", {}).get(name, {})
            instance = factory(engine_cfg)
        except EngineUnavailable:
            raise
        except Exception as exc:  # noqa: BLE001 - surface as a user-facing error
            raise EngineUnavailable(f"引擎 {name} 初始化失败：{exc}") from exc
        _instances[name] = instance
        logger.info("engine %s loaded", name)
        return instance


def describe(cfg: Optional[Dict[str, Any]] = None) -> List[Dict[str, Any]]:
    info: List[Dict[str, Any]] = []
    llm_cfg = (cfg or {}).get("engines", {}).get("llm_vision", {})
    for name, spec in _SPECS.items():
        installed = is_installed(name)
        reason = ""
        if not installed:
            reason = f"缺少依赖 {spec['requires']}"
        elif name == "llm_vision" and not llm_cfg.get("api_key"):
            installed = False
            reason = "未配置 api_key"
        elif name == "llm_vision" and not llm_cfg.get("model"):
            installed = False
            reason = "未配置 model"
        info.append(
            {
                "name": name,
                "label": spec["label"],
                "available": installed,
                "reason": reason,
            }
        )
    return info


def reset() -> None:
    with _lock:
        for engine in _instances.values():
            try:
                engine.close()
            except Exception:  # noqa: BLE001 - best effort cleanup
                logger.debug("engine close failed", exc_info=True)
        _instances.clear()


__all__ = [
    "EngineError",
    "EngineUnavailable",
    "OcrEngine",
    "describe",
    "get_engine",
    "is_installed",
    "reset",
]
