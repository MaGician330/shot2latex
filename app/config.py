"""Configuration loading for shot2latex.

All writes stay inside the project directory: model caches are redirected to
``models/`` and the runtime config lives next to this package's parent folder.
"""

from __future__ import annotations

import json
import logging
import os
from pathlib import Path
from typing import Any, Dict

logger = logging.getLogger("shot2latex.config")

PROJECT_ROOT = Path(__file__).resolve().parent.parent
CONFIG_PATH = PROJECT_ROOT / "config.json"
EXAMPLE_PATH = PROJECT_ROOT / "config.example.json"
WEB_DIR = PROJECT_ROOT / "web"
MODELS_DIR = PROJECT_ROOT / "models"

DEFAULT_CONFIG: Dict[str, Any] = {
    "engine": "rapid_latex",
    "server": {"host": "127.0.0.1", "port": 8000},
    "engines": {
        "rapid_latex": {"model_dir": "models/rapid_latex"},
        "pix2tex": {"device": "cpu"},
        "llm_vision": {
            "base_url": "https://api.deepseek.com/v1",
            "api_key": "",
            "model": "",
            "timeout": 60,
        },
    },
}


def _merge(base: Dict[str, Any], override: Dict[str, Any]) -> Dict[str, Any]:
    merged: Dict[str, Any] = dict(base)
    for key in override:
        value = override[key]
        current = merged.get(key)
        if isinstance(value, dict) and isinstance(current, dict):
            merged[key] = _merge(current, value)
        else:
            merged[key] = value
    return merged


def ensure_dirs() -> None:
    MODELS_DIR.mkdir(parents=True, exist_ok=True)


def model_dir(cfg: Dict[str, Any]) -> Path:
    raw = str(cfg.get("engines", {}).get("rapid_latex", {}).get("model_dir") or "models/rapid_latex")
    path = Path(raw)
    if not path.is_absolute():
        path = PROJECT_ROOT / path
    path.mkdir(parents=True, exist_ok=True)
    return path


def load_config() -> Dict[str, Any]:
    """Read ``config.json`` (created from the example on first run)."""
    ensure_dirs()
    cfg: Dict[str, Any] = json.loads(json.dumps(DEFAULT_CONFIG))

    if not CONFIG_PATH.exists() and EXAMPLE_PATH.exists():
        try:
            CONFIG_PATH.write_text(EXAMPLE_PATH.read_text(encoding="utf-8"), encoding="utf-8")
            logger.info("created config.json from config.example.json")
        except OSError as exc:
            logger.warning("could not create config.json: %s", exc)

    if CONFIG_PATH.exists():
        try:
            raw = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
            if isinstance(raw, dict):
                cfg = _merge(cfg, raw)
        except (json.JSONDecodeError, OSError) as exc:
            logger.warning("config.json unreadable, using defaults: %s", exc)

    engine = os.environ.get("SHOT2LATEX_ENGINE")
    if engine:
        cfg["engine"] = engine
    port = os.environ.get("SHOT2LATEX_PORT")
    if port and port.isdigit():
        cfg["server"]["port"] = int(port)
    api_key = os.environ.get("SHOT2LATEX_LLM_API_KEY")
    if api_key:
        cfg["engines"]["llm_vision"]["api_key"] = api_key
    return cfg


def llm_api_key(cfg: Dict[str, Any]) -> str:
    return str(cfg.get("engines", {}).get("llm_vision", {}).get("api_key") or "")


def public_config(cfg: Dict[str, Any]) -> Dict[str, Any]:
    """Config safe to expose to the browser (never contains the API key)."""
    llm = cfg.get("engines", {}).get("llm_vision", {})
    return {
        "engine": cfg.get("engine"),
        "server": cfg.get("server"),
        "llm_vision": {
            "base_url": llm.get("base_url", ""),
            "model": llm.get("model", ""),
            "has_key": bool(llm.get("api_key")),
        },
    }


def apply_model_cache_env() -> Path:
    """Point every known cache variable at ``models/`` inside the project."""
    ensure_dirs()
    root = str(MODELS_DIR)
    for name in (
        "HF_HOME",
        "HUGGINGFACE_HUB_CACHE",
        "TRANSFORMERS_CACHE",
        "XDG_CACHE_HOME",
        "TORCH_HOME",
    ):
        os.environ.setdefault(name, root)
    os.environ.setdefault("HF_HUB_CACHE", root)
    return MODELS_DIR
