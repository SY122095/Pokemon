"""pytest / ローカル開発用のパス設定。

本番の提出物では `cg` パッケージは main.py と同じディレクトリに配置される
（tools/pack_submission.py が data/sample_submission/cg をコピーする）ため
このファイルは不要になる。ローカル開発・テスト時にのみ `cg` と `src/` を
import 可能にするためのものであり、提出物には含めない。
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SDK_DIR = ROOT / "data" / "sample_submission"
SRC_DIR = ROOT / "src"

for p in (str(SDK_DIR), str(SRC_DIR)):
    if p not in sys.path:
        sys.path.insert(0, p)
