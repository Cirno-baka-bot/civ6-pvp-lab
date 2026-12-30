"""逐击核对回放记录，不依赖实际训练产物。"""

import json
from pathlib import Path
from random import Random
from tempfile import TemporaryDirectory
import unittest

from code_probe import Q, wound_q8
from melee import Preview, _Case, _Strike, _exchange, _fight, _scenario, choose
from replay import _build, _duel
from train_melee import _save


class ReplayTests(unittest.TestCase):
    def test_entire_record_with_swapped_seats(self) -> None:
        rng = Random(263)
        weights = tuple(tuple(rng.uniform(-2, 2) for _ in range(20)) for _ in range(2))
        data = json.loads(_duel(*weights))
        base = _scenario(10034)
        army = base.forces[0]
        case = _Case((army, army), base.density, base.seed)
        for opening, game in enumerate(data["games"]):
            rolls = Random(base.seed)
            self.assertEqual(_fight(case, (weights[opening], weights[1-opening])), game["winner"] ^ opening)
            hp = [[x[0] for x in army] for _ in range(2)]
            used: set[tuple[int, int]] = set()
            for action in game["actions"]:
                s = action["side"]
                self.assertEqual(s, opening ^ (action["turn"] % 2))
                menu = [Preview(**row) for row in action["options"]]
                chosen = menu[action["index"]]
                self.assertEqual(chosen, choose(menu, weights[s]))
                i, j = chosen.source, chosen.target
                self.assertNotIn((action["turn"], i), used)
                used.add((action["turn"], i))
                a, b = hp[s][i], hp[1-s][j]
                self.assertEqual((a, b), (chosen.own_hp, chosen.enemy_hp))
                delta = (army[i][1] - army[j][1]) * Q - wound_q8(a) + wound_q8(b)
                self.assertEqual(tuple(action["remaining"]), _exchange(a, b, delta, rolls.getrandbits(32)))
                hp[s][i], hp[1-s][j] = action["remaining"]
            self.assertTrue(any(hp[game["winner"]]))
            self.assertFalse(any(hp[1-game["winner"]]))

    def test_random_unchanged_and_single_choice(self) -> None:
        case = _Case((((100, 20),), ((1, 20),)), 1, 456)
        trace: list[_Strike] = []
        self.assertEqual(_fight(case, (None, None), record=trace), _fight(case, (None, None)))
        self.assertEqual(len(trace[0].options), 1)
        self.assertEqual(trace[0].index, 0)

    def test_export_and_existing_file(self) -> None:
        with TemporaryDirectory() as temp:
            root = Path(temp)
            for label in ("melee-01", "melee-02"):
                (root / label).mkdir()
                _save(root / label / "policy.json", (1.0,) * 20)
            target = root / "battle.html"
            _build(root, target)
            self.assertNotIn("__DUEL__", target.read_text(encoding="utf8"))
            with self.assertRaises(FileExistsError):
                _build(root, target)
