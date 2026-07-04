"""自己対戦ログの保存・読み込み(仕様書3.10節)。

将来、運営配布リプレイ(FR-12)や自前収集リプレイ(metagame.replay_parse)と
同一の粒度で扱えるよう、対戦結果の要約をJSON Linesで保存する。
"""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from pathlib import Path


@dataclass
class LoggedMatch:
    timestamp: float
    agent0_name: str
    agent1_name: str
    deck0: list[int]
    deck1: list[int]
    result: int
    steps: int
    notes: str = ""


def append_match(path: Path, match: LoggedMatch) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(asdict(match), ensure_ascii=False) + "\n")


def load_matches(path: Path) -> list[LoggedMatch]:
    path = Path(path)
    if not path.exists():
        return []
    matches = []
    with path.open(encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            matches.append(LoggedMatch(**json.loads(line)))
    return matches
