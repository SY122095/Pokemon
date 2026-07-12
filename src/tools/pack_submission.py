"""提出パッケージ生成・検証(要件書FR-10/FR-10a/FR-16、仕様書2.1節・3.14節)。

仕様書2.1節のDecision Gateに基づき、`main.py` と同じ階層に `cg/`(SDK)と
`ptcg_agent/`(自作パッケージ)をサブフォルダとして同梱する構成を採用する。
サンプル提出物(data/sample_submission)自体が `cg/` サブフォルダを含む
複数ファイル構成であり、コンペ概要の「main.pyはサブフォルダ内では不可」
という制約はmain.py自身の配置場所の制約であって複数ファイル・複数フォルダの
同梱を妨げるものではないと解釈できる。ただし実際にKaggle環境で通ることの
最終確認はWeek1の初回提出で行うこと(FR-10a)。
"""
from __future__ import annotations

import shutil
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
SDK_SRC = REPO_ROOT / "data" / "sample_submission" / "cg"
AGENT_SRC = REPO_ROOT / "src" / "ptcg_agent"
CARD_CSV = REPO_ROOT / "data" / "EN_Card_Data.csv"


class PackagingError(RuntimeError):
    pass


def build_submission_dir(
    out_dir: Path,
    main_py_src: Path,
    deck_csv_src: Path,
    meta_prior_src: Path | None = None,
) -> Path:
    out_dir = Path(out_dir)
    if out_dir.exists():
        shutil.rmtree(out_dir)
    out_dir.mkdir(parents=True)

    shutil.copy2(main_py_src, out_dir / "main.py")
    shutil.copy2(deck_csv_src, out_dir / "deck.csv")
    shutil.copytree(SDK_SRC, out_dir / "cg")
    shutil.copytree(
        AGENT_SRC, out_dir / "ptcg_agent", ignore=shutil.ignore_patterns("__pycache__", "*.pyc")
    )

    if meta_prior_src is not None and Path(meta_prior_src).exists():
        shutil.copy2(meta_prior_src, out_dir / "meta_prior.json")

    return out_dir


def validate_before_pack(out_dir: Path) -> None:
    from ptcg_agent.cardlib.card_db import load_card_db
    from ptcg_agent.cardlib.deck_rules import load_deck_csv, validate_deck

    deck = load_deck_csv(str(out_dir / "deck.csv"))
    card_db = load_card_db(str(CARD_CSV))
    result = validate_deck(deck, card_db)
    if not result.ok:
        raise PackagingError(f"デッキ検証エラー: {result.errors}")

    if not (out_dir / "main.py").exists():
        raise PackagingError("main.pyがtar.gz直下に存在しません。")


def make_tarball(out_dir: Path, tarball_path: Path) -> Path:
    tarball_path = Path(tarball_path)
    tarball_path.parent.mkdir(parents=True, exist_ok=True)
    with tarfile.open(tarball_path, "w:gz") as tar:
        for item in sorted(out_dir.iterdir()):
            tar.add(item, arcname=item.name)
    return tarball_path


def self_check(tarball_path: Path) -> None:
    """生成物を実際に展開し、main.agent()をimportしてダミーobsに応答できるか
    確認する(要件FR-10の疎通確認)。サブプロセスで実行し、提出物側の import
    汚染が開発環境(src/, conftest.py)に影響しないようにする。"""
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        with tarfile.open(tarball_path, "r:gz") as tar:
            tar.extractall(tmp_path, filter="data")

        script = (
            "import os, sys\n"
            f"sys.path.insert(0, r'{tmp_path}')\n"
            f"os.chdir(r'{tmp_path}')\n"
            "import main as submission_main\n"
            "deck_result = submission_main.agent({'select': None, 'current': None, 'logs': []})\n"
            "assert isinstance(deck_result, list) and len(deck_result) == 60, deck_result\n"
            "print('SELF_CHECK_OK', len(deck_result))\n"
        )
        proc = subprocess.run([sys.executable, "-c", script], capture_output=True, text=True)
        if proc.returncode != 0 or "SELF_CHECK_OK" not in proc.stdout:
            raise PackagingError(
                f"提出物の自己診断に失敗しました。\nstdout={proc.stdout}\nstderr={proc.stderr}"
            )


def pack(
    main_py_src: Path,
    deck_csv_src: Path,
    build_dir: Path,
    tarball_path: Path,
    meta_prior_src: Path | None = None,
) -> Path:
    out_dir = build_submission_dir(build_dir, main_py_src, deck_csv_src, meta_prior_src)
    validate_before_pack(out_dir)
    tarball = make_tarball(out_dir, tarball_path)
    self_check(tarball)
    return tarball


def main() -> int:
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("--main", default=str(REPO_ROOT / "submission" / "main.py"))
    parser.add_argument("--deck", default=str(REPO_ROOT / "submission" / "deck.csv"))
    parser.add_argument("--build-dir", default=str(REPO_ROOT / "build" / "submission"))
    parser.add_argument("--out", default=str(REPO_ROOT / "build" / "submission.tar.gz"))
    parser.add_argument("--meta-prior", default=None)
    args = parser.parse_args()

    tarball = pack(
        Path(args.main),
        Path(args.deck),
        Path(args.build_dir),
        Path(args.out),
        Path(args.meta_prior) if args.meta_prior else None,
    )
    print(f"OK: {tarball}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
