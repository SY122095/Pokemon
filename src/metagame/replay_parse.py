"""リプレイファイルの解析(要件書FR-13 / 仕様書3.4.2節)。

未確定事項: 実際のcabt Engineリプレイのファイル形式(JSON schema)は
本コード作成時点で未取得(Week1でのリプレイ疎通確認タスクの対象)。
コンペ概要に「Kaggle Environments向けに構築されたシミュレータ」との記載が
あるため、kaggle-environments標準の
`{"steps": [[{per-agent state}, ...], ...]}` 形式で、各stateの中に
本SDKと同一の Observation 相当のdictが含まれる想定で実装する。
実データ取得後、本モジュールのパース処理を実データに合わせて調整すること。
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from cg.api import Observation, to_observation_class


@dataclass
class ParsedMatch:
    # プレイヤーインデックスごとに、対戦中に見えた(revealされた)Card IDの集合
    player_revealed_cards: dict[int, set[int]] = field(default_factory=dict)
    # BC(模倣学習)用の(観測, 選択行動)ペア列。行動情報が取得できない場合は空。
    action_trace: list[tuple[dict, list[int]]] = field(default_factory=list)
    result: int | None = None


def _collect_revealed_from_observation(obs: Observation, revealed: dict[int, set[int]]) -> None:
    for log in obs.logs:
        if log.playerIndex is None:
            continue
        for attr in ("cardId", "cardIdTarget", "cardIdActive", "cardIdBench", "cardIdBefore", "cardIdAfter"):
            val = getattr(log, attr, None)
            if val is not None:
                revealed.setdefault(log.playerIndex, set()).add(val)

    if obs.current is None:
        return
    for player_index, player in enumerate(obs.current.players):
        seen = revealed.setdefault(player_index, set())
        for c in player.discard:
            seen.add(c.id)
        pokemons = [p for p in player.active if p is not None] + list(player.bench)
        for p in pokemons:
            seen.add(p.id)
            for e in p.energyCards:
                seen.add(e.id)
            for t in p.tools:
                seen.add(t.id)
        for c in player.prize:
            if c is not None:
                seen.add(c.id)


def parse_replay(path: Path) -> ParsedMatch:
    data: Any = json.loads(Path(path).read_text(encoding="utf-8"))
    revealed: dict[int, set[int]] = {}
    action_trace: list[tuple[dict, list[int]]] = []
    result: int | None = None

    steps = data.get("steps") if isinstance(data, dict) else None
    if not steps:
        return ParsedMatch(player_revealed_cards=revealed, action_trace=action_trace, result=result)

    for step in steps:
        agents = step if isinstance(step, list) else [step]
        for agent_state in agents:
            obs_dict = agent_state.get("observation") if isinstance(agent_state, dict) else None
            if not obs_dict:
                continue
            try:
                obs = to_observation_class(obs_dict)
            except Exception:
                continue
            _collect_revealed_from_observation(obs, revealed)
            if obs.current is not None and obs.current.result is not None and obs.current.result != -1:
                result = obs.current.result

            action = agent_state.get("action") if isinstance(agent_state, dict) else None
            if action is not None:
                action_trace.append((obs_dict, action))

    return ParsedMatch(player_revealed_cards=revealed, action_trace=action_trace, result=result)


def parse_replay_dir(dir_path: Path) -> list[ParsedMatch]:
    matches = []
    for p in sorted(Path(dir_path).glob("*.json")):
        try:
            matches.append(parse_replay(p))
        except Exception:
            continue
    return matches
