"""実験記録(要件書FR-18、仕様書3.17節)。

手法・パラメータ設定・自己対戦結果・LB提出結果を構造化して記録し、
後からアブレーションや手法説明(Hackathon部門レポート、優勝時の説明義務)に
転用できる形にする。`experiments/`配下にJSON Linesで追記する。
"""
from __future__ import annotations

import json
import time
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_LOG_PATH = REPO_ROOT / "experiments" / "experiment_log.jsonl"


def log_experiment(
    name: str,
    config: dict,
    result: dict,
    notes: str = "",
    path: Path = DEFAULT_LOG_PATH,
) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    entry = {
        "timestamp": time.time(),
        "name": name,
        "config": config,
        "result": result,
        "notes": notes,
    }
    with path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")


def load_experiments(path: Path = DEFAULT_LOG_PATH) -> list[dict]:
    path = Path(path)
    if not path.exists():
        return []
    entries = []
    with path.open(encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                entries.append(json.loads(line))
    return entries
