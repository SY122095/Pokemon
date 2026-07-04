"""実行環境・タイムアウト計測(要件書FR-14/FR-14a、仕様書3.13節)。

main.py の冒頭でこのモジュールのフックを呼び出し、実行環境の情報・
各手番の経過時間・obs_dictの生キー一覧をstderrへ出力する。
Week1のヒューリスティックエージェント提出でのみ`ENABLED = True`にし、
計測完了後(Week2以降)は`ENABLED = False`にして通常運用時のオーバーヘッドを
なくす(要件書8章の未確定事項1〜3をこの提出自体で解消することが目的)。

注記: 提出物(main.py)から実際に呼び出されるため、`tools/`(開発専用・
提出物に同梱しない)ではなく`ptcg_agent/`(提出物に同梱される)配下に置く。
"""
from __future__ import annotations

import os
import sys
import time

ENABLED = True

_static_logged = False
_turn_start: float | None = None


def _try_import(name: str) -> str:
    try:
        __import__(name)
        return "available"
    except Exception as e:
        return f"unavailable({e.__class__.__name__})"


def log_static_env_once() -> None:
    global _static_logged
    if _static_logged or not ENABLED:
        return
    _static_logged = True
    info = {
        "python_version": sys.version,
        "platform": sys.platform,
        "cpu_count": os.cpu_count(),
        "numpy": _try_import("numpy"),
        "torch": _try_import("torch"),
        "lightgbm": _try_import("lightgbm"),
        "scipy": _try_import("scipy"),
    }
    print(f"[env_probe] static_env={info}", file=sys.stderr, flush=True)


def on_turn_start() -> None:
    global _turn_start
    if not ENABLED:
        return
    _turn_start = time.monotonic()


def on_turn_end(obs_dict: dict) -> None:
    if not ENABLED:
        return
    global _turn_start
    elapsed = None
    if _turn_start is not None:
        elapsed = time.monotonic() - _turn_start
        _turn_start = None

    keys = sorted(obs_dict.keys()) if isinstance(obs_dict, dict) else None
    current = obs_dict.get("current") if isinstance(obs_dict, dict) else None
    turn = current.get("turn") if isinstance(current, dict) else None
    time_related_keys = {
        k: v
        for k, v in (obs_dict.items() if isinstance(obs_dict, dict) else [])
        if isinstance(k, str) and ("time" in k.lower() or "overage" in k.lower() or "remain" in k.lower())
    }
    print(
        f"[env_probe] turn={turn} elapsed_sec={elapsed} obs_keys={keys} "
        f"time_related_keys={time_related_keys}",
        file=sys.stderr,
        flush=True,
    )
