"""CLI: python -m tonegen "Tele clean country twang" -o tele.json"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

from .generator import ToneGenerationError, generate_tone
from .tone import to_spark_preset


def _slug(name: str) -> str:
    return re.sub(r"[^\w-]+", "_", name, flags=re.UNICODE).strip("_") or "tone"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="tonegen", description="텍스트 설명으로 SoundShed(Spark 40) 톤 JSON 만들기")
    ap.add_argument("prompt", help='원하는 소리 설명, 예: "Tele clean country twang"')
    ap.add_argument("-o", "--out", help="저장할 파일 경로 (기본: <톤이름>.json)")
    ap.add_argument("--format", choices=["tone", "spark"], default="tone",
                    help="tone = SoundShed Tone JSON (기본), spark = Spark 프리셋 JSON")
    ap.add_argument("--effort", choices=["low", "medium", "high", "xhigh", "max"], default="medium")
    ap.add_argument("--stdout", action="store_true", help="파일 대신 화면에 출력")
    args = ap.parse_args(argv)

    try:
        tone, warnings = generate_tone(args.prompt, effort=args.effort)
    except ToneGenerationError as e:
        print(f"생성 실패: {e}", file=sys.stderr)
        return 1

    data = tone if args.format == "tone" else to_spark_preset(tone)
    text = json.dumps(data, indent=2, ensure_ascii=False)

    for w in warnings:
        print(f"참고: {w}", file=sys.stderr)

    if args.stdout:
        print(text)
    else:
        out = Path(args.out or f"{_slug(tone['name'])}.json")
        out.write_text(text + "\n", encoding="utf-8")
        print(f"저장: {out}  ({tone['name']})", file=sys.stderr)
        for fx in tone["fx"]:
            mark = "ON " if fx["enabled"] else "off"
            print(f"  [{mark}] {fx['name']}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
