"""
Rebuild Byte-Offset Index for backend/data/company_profiles.jsonl (PL-743.1)
Run after editing company_profiles.jsonl to regenerate company_profiles.idx.json.
"""

from __future__ import annotations

import json
import pathlib
from typing import Dict, Tuple

ROOT_DIR = pathlib.Path(__file__).resolve().parent.parent
DEFAULT_JSONL = ROOT_DIR / "backend" / "data" / "company_profiles.jsonl"
DEFAULT_IDX = ROOT_DIR / "backend" / "data" / "company_profiles.idx.json"


def build_index(
    jsonl_path: pathlib.Path = DEFAULT_JSONL,
    idx_path: pathlib.Path = DEFAULT_IDX,
) -> Dict[str, Tuple[int, int]]:
    index: Dict[str, Tuple[int, int]] = {}
    with jsonl_path.open("rb") as fh:
        while True:
            offset = fh.tell()
            raw_line = fh.readline()
            if not raw_line:
                break
            stripped = raw_line.strip()
            if not stripped:
                continue
            record = json.loads(stripped.decode("utf-8"))
            sym = str(record["symbol"]).upper().strip()
            index[sym] = (offset, len(raw_line))

    idx_path.write_text(
        json.dumps(index, separators=(",", ":"), ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    return index


if __name__ == "__main__":
    idx = build_index()
    print(f"Indexed {len(idx)} company profiles into {DEFAULT_IDX}")
