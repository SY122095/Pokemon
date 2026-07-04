"""cg SDKのネイティブ関数(all_card_data/all_attack)から取得できるマスタデータを
扱いやすい辞書へ変換するヘルパー。CSV由来のcardlib.card_dbとは別の情報源であり、
Attack.damageが整数で取得できるため、攻撃選択のヒューリスティック・評価関数側は
基本的にこちらを利用する。
"""
from __future__ import annotations

from cg.api import Attack, CardData, all_attack, all_card_data


def load_attack_db() -> dict[int, Attack]:
    return {a.attackId: a for a in all_attack()}


def load_card_data_db() -> dict[int, CardData]:
    return {c.cardId: c for c in all_card_data()}
