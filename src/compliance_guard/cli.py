from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg", ".bmp", ".webp"}


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(prog="compliance-guard")
    commands = parser.add_subparsers(dest="command", required=True)
    check = commands.add_parser("check", help="check a privacy notice (txt or image)")
    check.add_argument("path")
    evaluate = commands.add_parser("eval", help="run the synthetic benchmark")
    evaluate.add_argument("--limit", type=int, default=0)
    evaluate.add_argument("--ocr", type=int, default=6)
    commands.add_parser("report", help="write README table, docs page and result card")
    commands.add_parser("serve", help="run the local API on 127.0.0.1:8120")
    args = parser.parse_args()

    if args.command == "check":
        from .graph import check_document

        path = Path(args.path)
        state = (check_document(image_path=str(path), doc_id=path.stem) if path.suffix.lower() in IMAGE_SUFFIXES
                 else check_document(path.read_text(encoding="utf-8"), doc_id=path.stem))
        print(json.dumps(state["audit"], ensure_ascii=False, indent=2))
    elif args.command == "eval":
        from .evaluate import run

        report = run(args.limit, args.ocr)
        print(json.dumps({key: value for key, value in report.items() if key != "rows"}, ensure_ascii=False, indent=2))
    elif args.command == "report":
        from .report import write_all

        write_all()
    elif args.command == "serve":
        import uvicorn

        uvicorn.run("compliance_guard.api:app", host="127.0.0.1", port=8120)
