"""Engine interface: every recogniser implements this contract."""

from __future__ import annotations

from abc import ABC, abstractmethod

from PIL import Image


class EngineError(RuntimeError):
    """Raised when an engine cannot be used or fails to recognise."""


class EngineUnavailable(EngineError):
    """Raised when the requested engine's dependencies/credentials are missing."""


class OcrEngine(ABC):
    name: str = "base"
    label: str = "Base engine"

    @abstractmethod
    def recognize(self, image: Image.Image) -> str:
        """Return LaTeX source for the formula in ``image``."""

    def warmup(self) -> None:
        """Optional: load weights up front so the first request is fast."""

    def close(self) -> None:
        """Optional: release engine resources."""
