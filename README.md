# Pokémon TCG AI Battle Challenge - Agent

[The Pokémon Company - PTCG AI Battle Challenge Simulation](https://www.kaggle.com/competitions/pokemon-tcg-ai-battle)(Kaggle Simulation部門)向けの対戦エージェント開発プロジェクトです。

シミュレータ(cabt Engine / `cg` SDK)上で動作する、探索(PIMC/MCTS)ベースの意思決定エージェントと、その開発・評価のためのローカルツール群を実装しています。

> **注意**: 本リポジトリは**コンペティション参加目的の非公開開発用**です。ライセンス上の注意点は末尾の「ライセンス・データ利用上の注意」を必ず参照してください。

---

## ドキュメント

戦略・要件・設計の全体像は `docs/` 配下にまとまっています。実装より先にこちらを読むことを推奨します。

| ファイル | 内容 |
|---|---|
| [docs/1_コンペ概要.md](docs/1_コンペ概要.md) | コンペティション概要(評価方法・スケジュール等) |
| [docs/2_データ説明.md](docs/2_データ説明.md) | 提供データセットの説明 |
| [docs/3_コンペルール.md](docs/3_コンペルール.md) | 公式ルール全文 |
| [docs/4_戦略ロードマップ.md](docs/4_戦略ロードマップ.md) | 上位入賞を狙う技術戦略・フェーズ別ロードマップ |
| [docs/5_要件定義書.md](docs/5_要件定義書.md) | 機能要件・非機能要件・制約条件 |
| [docs/6_仕様書.md](docs/6_仕様書.md) | モジュール設計・アーキテクチャ詳細仕様 |

---

## ディレクトリ構成

```
Pokemon/
  data/                  # コンペ提供データ(Kaggleから別途取得。本リポジトリには含めない)
  docs/                  # 戦略・要件・仕様ドキュメント
  src/
    ptcg_agent/          # 提出物本体(main.pyから同梱される自作パッケージ)
      cardlib/           # カードDB読み込み・デッキ構築ルールバリデータ
      belief.py          # 隠れ情報推定
      search.py          # PIMC/MCTS探索エンジン
      evaluate.py        # 盤面評価関数(勝率キャリブレーション)
      policy.py           # 統合意思決定ロジック
      heuristic.py         # 探索なしヒューリスティック(フォールバック兼Week1ベースライン)
      env_probe.py          # 実行環境計測フック(Week1限定)
    metagame/            # 他チーム/運営配布リプレイの収集・アーキタイプDB構築
    harness/             # ローカル自己対戦ハーネス・統計的評価(SPRT)・Elo
    tools/               # 提出パッケージ生成、デッキバリデータ、実験ログ等の開発ツール
  submission/            # 提出用 main.py + deck.csv(ビルド元)
  tests/                 # pytestテスト一式
  experiments/           # 実験記録の出力先(git管理外)
  conftest.py            # ローカル開発時にcg SDKをimport可能にするパス設定
```

---

## セットアップ

### 1. コンペ提供データの配置

本リポジトリには **コンペティション提供データを含めていません**(ライセンス上の制約とファイルサイズの都合、後述)。Kaggleの [Competition Data ページ](https://www.kaggle.com/competitions/pokemon-tcg-ai-battle/data) から一式をダウンロードし、以下の構成で `data/` に配置してください。

```
data/
  EN_Card_Data.csv
  JP_Card_Data.csv
  Card_ID_List_EN.pdf
  Card_ID_List_JP.pdf
  sample_submission/
    main.py
    deck.csv
    cg/                  # cg.dll (Windows) または libcg.so (Linux) を含むSDK本体
```

### 2. Python環境

Python 3.10+ を想定しています(型ヒントの `X | None` 記法を使用)。標準ライブラリのみで動作し、追加の依存パッケージは不要です(テスト実行には `pytest` が必要)。

```bash
pip install pytest
```

### 3. テストの実行

```bash
python -m pytest tests/
```

`conftest.py` が `data/sample_submission`(cg SDK)と `src/` を自動的に `sys.path` へ追加します。

### 4. 提出パッケージのビルド

```bash
PYTHONPATH=src:data/sample_submission python -m tools.pack_submission
```

`build/submission.tar.gz` が生成されます。生成後、実際に展開して `main.agent()` を呼び出す自己診断まで自動実行されます。

---

## ライセンス・データ利用上の注意

- `data/` 配下のカードデータ・画像・SDK(`cg.dll`/`libcg.so`含む)は Kaggle/The Pokémon Company が提供する **Competition Data** であり、コンペ参加目的以外での利用・複製・第三者への提供が禁止されています(`docs/3_コンペルール.md` 2.4条)。**本リポジトリには含めず、`.gitignore` で除外しています。** GitHub上のリポジトリは非公開(Private)で運用し、コンペ終了後は速やかに手元の `data/` を削除してください。
- `submission/deck.csv` はサンプル提出物からコピーした初期値です。独自のデッキへ差し替えた場合でも、収録カードそのもの(Pokémon Elements)の権利は Pokémon 社に帰属します。
- 優勝時はOSSライセンスでの公開義務がありますが、Kaggle/Sponsorが提供したデータ(`data/`配下一式)はオープンソースコードに含めてはいけません(コンペ固有ルール1.5.a条)。`src/`・`docs/` のコード・ドキュメントと、`data/` のコンペ提供データを明確に分離しているのはこのためです。
