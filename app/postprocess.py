"""LaTeX output normalisation.

Engines can return wrapped output (``$$ ... $$``, ```latex fences```,
``\\[ ... \\]``).  The clipboard should receive the bare formula body.
"""

from __future__ import annotations

import re

_FENCE_RE = re.compile(r"^```[a-zA-Z]*\s*|\s*```$", re.MULTILINE)
_DISPLAY_RE = re.compile(r"^\s*(?:\$\$|\\\[|\\\(|\$)(.*?)(?:\$\$|\\\]|\\\)|\$)\s*$", re.DOTALL)
_ENV_WRAP_RE = re.compile(
    r"^\s*\\begin\{(?:equation|displaymath|math)\*?\}(.*?)\\end\{(?:equation|displaymath|math)\*?\}\s*$",
    re.DOTALL,
)
_SPACE_RE = re.compile(r"[ \t]{2,}")
_TRAILING_PUNCT_RE = re.compile(r"(?:\s|\\,|\\;|\\!|\\quad|\\qquad|[.,;:，。；：])+$")


def clean_latex(raw: str) -> str:
    text = (raw or "").strip()
    if not text:
        return ""

    text = _FENCE_RE.sub("", text).strip()
    text = re.sub(r"^(?:latex|tex)\s*[:：]\s*", "", text, flags=re.IGNORECASE)
    text = _ENV_WRAP_RE.sub(r"\1", text).strip()
    for _ in range(2):
        stripped = _DISPLAY_RE.sub(r"\1", text).strip()
        if stripped == text:
            break
        text = stripped

    text = _TRAILING_PUNCT_RE.sub("", text)
    lines = [_SPACE_RE.sub(" ", line).strip() for line in text.splitlines()]
    text = "\n".join([line for line in lines if line])
    return text.strip()
