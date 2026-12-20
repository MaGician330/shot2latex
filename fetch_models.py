"""Download the RapidLaTeX-OCR weights into models/rapid_latex.

Usage (run from the project folder):

    .venv\\Scripts\\python fetch_models.py
    .venv\\Scripts\\python fetch_models.py --mirror https://your-proxy.example/
    set HTTPS_PROXY=http://127.0.0.1:7890 && .venv\\Scripts\\python fetch_models.py

The files can also be downloaded by hand and copied into models\\rapid_latex\\
with these exact names: image_resizer.onnx, encoder.onnx, decoder.onnx,
tokenizer.json.
"""

from __future__ import annotations

import argparse
import logging
import os
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

logging.basicConfig(level=logging.INFO, format="%(message)s")


def main() -> int:
    parser = argparse.ArgumentParser(description="下载 RapidLaTeX-OCR ONNX 权重")
    parser.add_argument("--mirror", default="", help="额外镜像前缀，可逗号分隔")
    parser.add_argument("--dir", default="models/rapid_latex", help="保存目录")
    parser.add_argument("--force", action="store_true", help="已存在也重新下载")
    args = parser.parse_args()

    if args.mirror:
        os.environ["SHOT2LATEX_MODEL_MIRROR"] = args.mirror

    from app.engines.rapid_latex import RELEASE_URL, ensure_models

    target = Path(args.dir)
    if not target.is_absolute():
        target = ROOT / target
    if args.force:
        for name in ("image_resizer.onnx", "encoder.onnx", "decoder.onnx", "tokenizer.json"):
            (target / name).unlink(missing_ok=True)

    print("权重地址（官方）:", RELEASE_URL)
    print("保存目录:", target)
    try:
        files = ensure_models(target)
    except Exception as exc:  # noqa: BLE001 - CLI surface
        print("\n下载失败:", exc)
        print("\n可从下面地址手动下载后放进上面的目录：")
        for name in ("image_resizer.onnx", "encoder.onnx", "decoder.onnx", "tokenizer.json"):
            print(f"  {RELEASE_URL}/{name}")
        return 1

    for name, path in files.items():
        print(f"  {name:22s} {path.stat().st_size / 1048576:7.2f} MB")
    print("\n完成，重启 start.bat 即可识别。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
