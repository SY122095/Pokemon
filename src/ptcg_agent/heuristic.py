"""探索を用いない軽量ヒューリスティック方策。

Week1のベースライン提出、および探索(search.py)が失敗/未実装の場合の
フォールバックとして共用する(仕様書3.9節)。

設計方針:
  - MAIN選択では攻撃可能なら最大ダメージの攻撃を優先する。
  - 劣勢時(prefer_variance=True)は、期待値でなくハイリスクな手
   (コインフリップ等で高い上振れを狙える攻撃)を選好する(要件書FR-07)。
  - どのルールにも当てはまらない選択は minCount 個を機械的に選ぶ
    (safe_fallback、最終防衛ライン)。
"""
from __future__ import annotations

import random

from cg.api import Observation, Option, OptionType, SelectContext, SelectType

# 「多いほど有利」なcontext(ベンチ・手札を増やす、ドロー枚数、回復量等)では
# maxCountを、それ以外(破棄・退化等、基本的に不利なもの)ではminCountを既定にする。
# 発見の経緯: 初期実装は常にminCountを選んでいたため、SETUP_BENCH_POKEMON等の
# 任意ベンチ展開を常に辞退してしまい、ヒューリスティックがランダム方策に
# 有意に負け越す不具合があった(自己対戦統合テストで検出)。
_PREFER_MAX_CONTEXTS = {
    SelectContext.SETUP_BENCH_POKEMON,
    SelectContext.TO_BENCH,
    SelectContext.TO_HAND,
    SelectContext.TO_FIELD,
    SelectContext.DRAW_COUNT,
    SelectContext.HEAL,
    SelectContext.REMOVE_DAMAGE_COUNTER,
    SelectContext.REMOVE_DAMAGE_COUNTER_COUNT,
}


def safe_fallback(obs: Observation) -> list[int]:
    """いかなる状況でも失敗しない最終防衛ロジック。minCount個を機械的に選ぶ。"""
    sel = obs.select
    if sel is None:
        return []
    n = min(max(sel.minCount, 0), len(sel.option))
    return list(range(n))


def decide(
    obs: Observation,
    attack_db: dict[int, "Attack"] | None = None,
    prefer_variance: bool = False,
) -> list[int]:
    """合法手の中からヒューリスティックに1つ以上のインデックスを選ぶ。

    obs.select is None (デッキ選択) の場合は呼び出し側(policy.py)が
    deck.csvの内容を返す責務を持つため、本関数は [] を返す。
    """
    sel = obs.select
    if sel is None:
        return []
    try:
        if sel.type == SelectType.MAIN:
            return [_choose_main(sel.option, attack_db, prefer_variance)]
        if sel.type == SelectType.ATTACK:
            return [_choose_attack_option(sel.option, attack_db, prefer_variance)]
        if sel.type == SelectType.YES_NO:
            return [_choose_yes_no(sel.option, sel.context)]
        return _choose_generic(sel)
    except Exception:
        return safe_fallback(obs)


def _attack_damage(option: Option, attack_db: dict[int, "Attack"] | None) -> int:
    if attack_db is None or option.attackId is None:
        return 0
    atk = attack_db.get(option.attackId)
    return 0 if atk is None else atk.damage


def _attack_is_gamble(option: Option, attack_db: dict[int, "Attack"] | None) -> bool:
    if attack_db is None or option.attackId is None:
        return False
    atk = attack_db.get(option.attackId)
    if atk is None:
        return False
    text = (atk.text or "").lower()
    return "coin" in text or "flip" in text


def _choose_main(options: list[Option], attack_db, prefer_variance: bool) -> int:
    # 発見の経緯: 当初はATTACKが選べるなら即攻撃していたが、MAIN選択は
    # 「1ターン中に複数回」提示され、PLAY/EVOLVE/ATTACH等の非終端行動を選んでも
    # 同じターン内で後から改めてATTACKを選べる(ATTACK/ENDのみがターンを終える
    # 終端行動)。そのため即攻撃は「そのターンの追加展開(エネルギー加速・
    # サポーター使用・進化)を毎回放棄する」ことを意味し、自己対戦統合テストで
    # ランダム方策にすら負け越す原因になっていた。展開系の非終端行動を優先し、
    # 打つ手がなくなってから攻撃・ターン終了へ進む順序に修正する。
    for preferred in (OptionType.PLAY, OptionType.EVOLVE, OptionType.ABILITY, OptionType.ATTACH):
        idx = next((i for i, o in enumerate(options) if o.type == preferred), None)
        if idx is not None:
            return idx

    attack_indices = [i for i, o in enumerate(options) if o.type == OptionType.ATTACK]
    if attack_indices:
        if prefer_variance:
            gambles = [i for i in attack_indices if _attack_is_gamble(options[i], attack_db)]
            if gambles:
                return max(gambles, key=lambda i: _attack_damage(options[i], attack_db))
        return max(attack_indices, key=lambda i: _attack_damage(options[i], attack_db))

    for preferred in (OptionType.RETREAT, OptionType.DISCARD):
        idx = next((i for i, o in enumerate(options) if o.type == preferred), None)
        if idx is not None:
            return idx

    end_idx = next((i for i, o in enumerate(options) if o.type == OptionType.END), None)
    if end_idx is not None:
        return end_idx
    return 0


def _choose_attack_option(options: list[Option], attack_db, prefer_variance: bool) -> int:
    if prefer_variance:
        gambles = [i for i, o in enumerate(options) if _attack_is_gamble(o, attack_db)]
        if gambles:
            return max(gambles, key=lambda i: _attack_damage(options[i], attack_db))
    return max(range(len(options)), key=lambda i: _attack_damage(options[i], attack_db))


def _choose_yes_no(options: list[Option], context) -> int:
    # 発見の経緯: 自己対戦統合テストでheuristic同士のミラー戦が50/50から大きく
    # 偏り(後攻が有意に勝ち越す)、原因はIS_FIRSTに常に"yes"(先攻を選択)して
    # いたことだった。本シミュレータでは先攻は初手ドローが無いため、後攻の
    # 追加ドローの方が有利に働くと推測されるため既定を"no"(後攻)にする。
    default_no_contexts = {SelectContext.MULLIGAN, SelectContext.MORE_DEVOLVE, SelectContext.IS_FIRST}
    want_yes = context not in default_no_contexts
    target = OptionType.YES if want_yes else OptionType.NO
    idx = next((i for i, o in enumerate(options) if o.type == target), None)
    if idx is not None:
        return idx
    return 0


def _choose_generic(sel) -> list[int]:
    """未対応のcontext向けの汎用フォールバック。
    ベンチ展開・ドロー・回復等「多いほど有利」なcontextはmaxCountを、
    それ以外(破棄・退化等)はminCountを既定選択数にする。"""
    n_options = len(sel.option)
    if sel.context in _PREFER_MAX_CONTEXTS:
        n = min(max(sel.maxCount, 0), n_options)
    else:
        n = min(max(sel.minCount, 0), n_options)
    if n == 0:
        return []
    indices = list(range(n_options))
    random.shuffle(indices)
    return sorted(indices[:n])
