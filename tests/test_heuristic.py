"""heuristic.pyの退避(撤退)・KO判定ロジックの単体テスト。

自己対戦統合テストで「瀕死のアクティブを一切退避させない」という実際の
弱点が見つかり修正した(heuristic.py参照)。ここではcg SDKの実オブジェクトを
使わず、アクセスされる属性だけを持つ軽量なスタブで直接ロジックを検証する。
"""
from types import SimpleNamespace

from cg.api import Option, OptionType

from ptcg_agent.heuristic import _choose_main, _lethal_attack_index, _should_retreat


class FakeAttack:
    def __init__(self, damage: int):
        self.damage = damage
        self.text = ""


def _pokemon(hp: int, max_hp: int):
    return SimpleNamespace(hp=hp, maxHp=max_hp)


def _player(active_hp: int, active_max_hp: int, bench_count: int = 0):
    return SimpleNamespace(
        active=[_pokemon(active_hp, active_max_hp)],
        bench=[_pokemon(50, 50) for _ in range(bench_count)],
    )


def _state(your_index: int, you, opp):
    players = [None, None]
    players[your_index] = you
    players[1 - your_index] = opp
    return SimpleNamespace(yourIndex=your_index, players=players)


def _attack_option(attack_id: int) -> Option:
    return Option(type=OptionType.ATTACK, attackId=attack_id)


def test_should_retreat_when_hp_critical_and_bench_available():
    state = _state(0, _player(10, 100, bench_count=1), _player(100, 100))
    assert _should_retreat(state) is True


def test_should_not_retreat_when_hp_healthy():
    state = _state(0, _player(80, 100, bench_count=1), _player(100, 100))
    assert _should_retreat(state) is False


def test_should_not_retreat_without_bench():
    state = _state(0, _player(10, 100, bench_count=0), _player(100, 100))
    assert _should_retreat(state) is False


def test_lethal_attack_index_prefers_ko():
    options = [_attack_option(1), _attack_option(2)]
    attack_db = {1: FakeAttack(30), 2: FakeAttack(100)}
    state = _state(0, _player(10, 100, bench_count=1), _player(50, 100))
    idx = _lethal_attack_index([0, 1], options, attack_db, state)
    assert idx == 1  # 100ダメージの方がOHKOになる


def test_lethal_attack_index_none_when_no_ko_possible():
    options = [_attack_option(1)]
    attack_db = {1: FakeAttack(10)}
    state = _state(0, _player(10, 100), _player(100, 100))
    idx = _lethal_attack_index([0], options, attack_db, state)
    assert idx is None


def test_choose_main_retreats_when_low_hp_and_no_lethal():
    options = [
        Option(type=OptionType.ATTACK, attackId=1),
        Option(type=OptionType.RETREAT),
        Option(type=OptionType.END),
    ]
    attack_db = {1: FakeAttack(10)}
    state = _state(0, _player(5, 100, bench_count=1), _player(100, 100))
    idx = _choose_main(options, attack_db, prefer_variance=False, current=state)
    assert options[idx].type == OptionType.RETREAT


def test_choose_main_attacks_for_lethal_even_at_low_hp():
    options = [
        Option(type=OptionType.ATTACK, attackId=1),
        Option(type=OptionType.RETREAT),
        Option(type=OptionType.END),
    ]
    attack_db = {1: FakeAttack(999)}
    state = _state(0, _player(5, 100, bench_count=1), _player(50, 100))
    idx = _choose_main(options, attack_db, prefer_variance=False, current=state)
    assert options[idx].type == OptionType.ATTACK


def test_choose_main_without_current_falls_back_to_attacking():
    """currentが渡せない/解決できない場合でも例外を出さず攻撃を選べること。"""
    options = [Option(type=OptionType.ATTACK, attackId=1), Option(type=OptionType.END)]
    attack_db = {1: FakeAttack(10)}
    idx = _choose_main(options, attack_db, prefer_variance=False, current=None)
    assert options[idx].type == OptionType.ATTACK
