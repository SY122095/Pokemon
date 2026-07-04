"""他チームのリプレイ・運営配布リプレイの取得(要件書FR-13)。

Kaggle CLI (`kaggle competitions ...`)をラップする。実行には
Kaggle API認証情報(`~/.kaggle/kaggle.json`)が設定済みであることが前提。
コマンド仕様は docs/2_データ説明.md が参照する
https://github.com/Kaggle/kaggle-cli/blob/main/docs/simulation_competitions.md
に基づく:

    kaggle competitions leaderboard <competition> -s
    kaggle competitions team-submissions <team_id>
    kaggle competitions episodes <submission_id> -v
    kaggle competitions replay <episode_id> -p <dir>
    kaggle competitions logs <episode_id> <agent_index> -p <dir>

未検証事項(Week1でのKaggle CLI疎通確認タスクに対応):
  - 各コマンドの実際の出力フォーマット(CSV/JSON等)は未確認。
    `_extract_ids` はCSV想定で先頭列を雑に抽出する暫定実装であり、
    実際の出力を確認次第、正式なパーサへ置き換える。
  - レート制限・認証設定はローカル環境で未検証。
"""
from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

COMPETITION_SLUG = "pokemon-tcg-ai-battle"  # docs/1_コンペ概要.md記載のコンペURLより


class KaggleCliUnavailable(RuntimeError):
    pass


def _ensure_cli() -> None:
    if shutil.which("kaggle") is None:
        raise KaggleCliUnavailable(
            "kaggle CLIが見つかりません。`pip install kaggle` と "
            "~/.kaggle/kaggle.json の認証情報設定が必要です。"
        )


def _run(args: list[str]) -> str:
    _ensure_cli()
    result = subprocess.run(["kaggle", *args], capture_output=True, text=True, check=True)
    return result.stdout


def fetch_leaderboard(competition: str = COMPETITION_SLUG) -> str:
    return _run(["competitions", "leaderboard", competition, "-s"])


def fetch_team_submissions(team_id: str) -> str:
    return _run(["competitions", "team-submissions", team_id])


def fetch_episodes(submission_id: str) -> str:
    return _run(["competitions", "episodes", submission_id, "-v"])


def fetch_replay(episode_id: str, out_dir: Path) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    _run(["competitions", "replay", episode_id, "-p", str(out_dir)])
    return out_dir


def fetch_agent_log(episode_id: str, agent_index: int, out_dir: Path) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    _run(["competitions", "logs", episode_id, str(agent_index), "-p", str(out_dir)])
    return out_dir


def collect_top_team_replays(team_ids: list[str], out_dir: Path, max_episodes_per_team: int = 5) -> list[Path]:
    """team-submissions -> episodes -> replay を辿って主要チームのリプレイを
    一括取得する(FR-13の定期収集フロー)。取得失敗はスキップする。"""
    saved: list[Path] = []
    for team_id in team_ids:
        try:
            submissions_raw = fetch_team_submissions(team_id)
        except Exception:
            continue
        for sub_id in _extract_ids(submissions_raw):
            try:
                episodes_raw = fetch_episodes(sub_id)
            except Exception:
                continue
            for ep_id in _extract_ids(episodes_raw)[:max_episodes_per_team]:
                try:
                    fetch_replay(ep_id, out_dir)
                    saved.append(out_dir / f"{ep_id}.json")
                except Exception:
                    continue
    return saved


def _extract_ids(csv_text: str) -> list[str]:
    """kaggle CLIのCSV/表形式出力から先頭列の数値IDを雑に抽出する暫定実装。"""
    ids: list[str] = []
    for line in csv_text.splitlines():
        token = line.split(",")[0].strip()
        if token.isdigit():
            ids.append(token)
    return ids
