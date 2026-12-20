"""Optional engine: any OpenAI-compatible vision chat completion endpoint."""

from __future__ import annotations

import base64
import io
import json
import logging
import urllib.error
import urllib.request
from typing import Any, Dict

from PIL import Image

from .base import EngineError, EngineUnavailable, OcrEngine

logger = logging.getLogger("shot2latex.engines.llm_vision")

SYSTEM_PROMPT = (
    "You are a math OCR engine. Convert the formula in the image into LaTeX. "
    "Reply with the LaTeX source only: no explanations, no markdown fences, no "
    "\\$\\$ delimiters, no natural language."
)


class LlmVisionEngine(OcrEngine):
    name = "llm_vision"
    label = "LLM 视觉模型 (OpenAI 兼容 API)"

    def __init__(self, engine_cfg: Dict[str, Any]):
        self._cfg = engine_cfg or {}
        self._base_url = str(self._cfg.get("base_url") or "").rstrip("/")
        self._api_key = str(self._cfg.get("api_key") or "")
        self._model = str(self._cfg.get("model") or "")
        self._timeout = int(self._cfg.get("timeout") or 60)

    def _check(self) -> None:
        if not self._base_url:
            raise EngineUnavailable("llm_vision 未配置 base_url")
        if not self._api_key:
            raise EngineUnavailable(
                "llm_vision 未配置 api_key（写进 config.json，或设环境变量 SHOT2LATEX_LLM_API_KEY）"
            )
        if not self._model:
            raise EngineUnavailable("llm_vision 未配置 model")

    def _payload(self, image: Image.Image) -> bytes:
        buffer = io.BytesIO()
        image.convert("RGB").save(buffer, format="PNG")
        encoded = base64.b64encode(buffer.getvalue()).decode("ascii")
        payload: Dict[str, Any] = {
            "model": self._model,
            "temperature": 0,
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": "Extract the LaTeX of this formula."},
                        {
                            "type": "image_url",
                            "image_url": {"url": f"data:image/png;base64,{encoded}"},
                        },
                    ],
                },
            ],
        }
        return json.dumps(payload).encode("utf-8")

    def recognize(self, image: Image.Image) -> str:
        self._check()
        url = f"{self._base_url}/chat/completions"
        request = urllib.request.Request(
            url,
            data=self._payload(image),
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {self._api_key}",
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=self._timeout) as response:
                raw = response.read().decode("utf-8", errors="replace")
        except urllib.error.HTTPError as exc:
            body = exc.read().decode("utf-8", errors="replace")[:300]
            raise EngineError(f"LLM 接口返回 HTTP {exc.code}：{body}") from exc
        except urllib.error.URLError as exc:
            raise EngineError(f"无法连接 LLM 接口 {url}：{exc.reason}") from exc
        except TimeoutError as exc:
            raise EngineError("LLM 接口请求超时") from exc

        try:
            data = json.loads(raw)
            content = data["choices"][0]["message"]["content"]
        except (json.JSONDecodeError, KeyError, IndexError, TypeError) as exc:
            raise EngineError(f"LLM 返回内容无法解析：{raw[:200]}") from exc
        if isinstance(content, list):
            parts = [str(item.get("text", "")) for item in content if isinstance(item, dict)]
            content = "".join(parts)
        if not isinstance(content, str) or not content.strip():
            raise EngineError("LLM 返回了空结果")
        return content
