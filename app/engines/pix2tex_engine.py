"""Optional engine: pix2tex (LaTeX-OCR) with PyTorch backend.

The adapter is importable without pix2tex installed; the UI then shows it as
unavailable until the user installs the dependency.
"""

from __future__ import annotations

import logging
import threading
from typing import Any, Dict

from PIL import Image

from .base import EngineError, EngineUnavailable, OcrEngine

logger = logging.getLogger("shot2latex.engines.pix2tex")


class Pix2TexEngine(OcrEngine):
    name = "pix2tex"
    label = "pix2tex / LaTeX-OCR (PyTorch)"

    def __init__(self, engine_cfg: Dict[str, Any]):
        self._cfg = engine_cfg or {}
        self._model = None
        self._lock = threading.Lock()

    def _load(self) -> None:
        if self._model is not None:
            return
        with self._lock:
            if self._model is not None:
                return
            try:
                from pix2tex.cli import LatexOCR
            except ImportError as exc:
                raise EngineUnavailable(
                    "未安装 pix2tex，请执行："
                    ".venv\\Scripts\\python -m pip install pix2tex[gui]"
                ) from exc
            try:
                self._model = LatexOCR()
            except Exception as exc:  # noqa: BLE001 - model download / device errors
                raise EngineError(f"pix2tex 模型加载失败：{exc}") from exc

    def warmup(self) -> None:
        self._load()

    def recognize(self, image: Image.Image) -> str:
        self._load()
        assert self._model is not None
        try:
            latex = self._model(image.convert("RGB"))
        except Exception as exc:  # noqa: BLE001 - inference errors
            raise EngineError(f"pix2tex 识别失败：{exc}") from exc
        if not isinstance(latex, str):
            raise EngineError("pix2tex 返回结果格式异常")
        return latex

    def close(self) -> None:
        self._model = None
