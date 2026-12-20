"""Offline end-to-end check: recognise 公式.png without starting the server.

Usage:
    .venv\\Scripts\\python self_test.py
    .venv\\Scripts\\python self_test.py --image 公式.png --engine rapid_latex
"""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from app.config import apply_model_cache_env, load_config  # noqa: E402
from app.engines import get_engine  # noqa: E402
from app.postprocess import clean_latex  # noqa: E402
from app.preprocess import preprocess_bytes  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--image", default="公式.png")
    parser.add_argument("--engine", default="")
    args = parser.parse_args()

    image_path = Path(args.image)
    if not image_path.is_absolute():
        image_path = ROOT / image_path
    if not image_path.exists():
        print(f"找不到图片: {image_path}")
        return 1

    apply_model_cache_env()
    cfg = load_config()
    engine_name = args.engine or str(cfg.get("engine") or "rapid_latex")
    print(f"引擎: {engine_name}")

    started = time.perf_counter()
    try:
        engine = get_engine(engine_name, cfg)
        engine.warmup()
        image, size = preprocess_bytes(image_path.read_bytes())
        latex = clean_latex(engine.recognize(image))
    except Exception as exc:  # noqa: BLE001 - CLI surface
        print(f"\n失败: {exc}")
        return 1

    elapsed = time.perf_counter() - started
    print(f"图片尺寸: {size[0]}x{size[1]}")
    print(f"耗时: {elapsed:.2f}s")
    print("LaTeX:")
    print(latex)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
