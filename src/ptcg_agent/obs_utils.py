"""Observation/SelectData/Option を扱うための共通ユーティリティ。

`Option` はカードそのものではなく area(領域)+index(領域内の位置)+playerIndex の
組で対象を指すため、実際のCard IDを引くには `State`(current)や`SelectData.deck`
を参照して解決する必要がある。この解決ロジックを heuristic.py / belief.py /
search.py から共通利用する。
"""
from __future__ import annotations

from cg.api import AreaType, Card, Option, SelectData, State


def resolve_card(current: State | None, sel: SelectData, option: Option) -> Card | None:
    """OptionからCard(id/serial/playerIndex)を解決する。解決できない場合はNone。"""
    if option.area is None:
        return None

    if option.area == AreaType.DECK:
        if sel.deck is None or option.index is None or option.index >= len(sel.deck):
            return None
        return sel.deck[option.index]

    if current is None or option.playerIndex is None or option.index is None:
        return None

    player = current.players[option.playerIndex]

    if option.area == AreaType.HAND:
        if player.hand is None or option.index >= len(player.hand):
            return None
        return player.hand[option.index]
    if option.area == AreaType.BENCH:
        if option.index >= len(player.bench):
            return None
        pokemon = player.bench[option.index]
        return None if pokemon is None else pokemon
    if option.area == AreaType.ACTIVE:
        if not player.active or option.index >= len(player.active):
            return None
        return player.active[option.index]
    if option.area == AreaType.DISCARD:
        if option.index >= len(player.discard):
            return None
        return player.discard[option.index]
    if option.area == AreaType.PRIZE:
        if option.index >= len(player.prize):
            return None
        return player.prize[option.index]
    if option.area == AreaType.STADIUM:
        if option.index >= len(current.stadium):
            return None
        return current.stadium[option.index]
    return None


def resolve_card_id(current: State | None, sel: SelectData, option: Option) -> int | None:
    card = resolve_card(current, sel, option)
    return None if card is None else card.id


def result_to_outcome(result: int, your_index: int) -> float:
    """State.result (勝者playerIndex, -1=未終了, 2=引き分け) を自分視点の勝敗値[0,1]へ変換する。"""
    if result == your_index:
        return 1.0
    if result == 2:
        return 0.5
    return 0.0
