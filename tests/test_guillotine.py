import random
import unittest
from fractions import Fraction

from guillotine_lab import (
    Box, Placed, alns, best_area, best_value, centre_of_mass,
    census_instances, decode, free_packable, greedy_order,
    guillotine_packable, penalised_best, pinwheel_boxes,
    placement_ok, support_fraction,
)


def make(seed, n, lo, hi):
    rng = random.Random(seed)
    return [Box(rng.randint(lo, hi), rng.randint(lo, hi))
            for _ in range(n)]


class TestGuillotineVsFree(unittest.TestCase):
    def test_pinwheel_tiles_freely_but_not_guillotine(self):
        pw = pinwheel_boxes()
        self.assertTrue(free_packable(pw, 5, 5))
        self.assertFalse(guillotine_packable(pw, 5, 5))

    def test_pinwheel_best_areas(self):
        pw = pinwheel_boxes()
        self.assertEqual(best_area(pw, 5, 5, "free"), 25)
        self.assertEqual(best_area(pw, 5, 5, "guillotine"), 19)

    def test_simple_guillotine(self):
        boxes = [Box(2, 2), Box(2, 2), Box(4, 2)]
        self.assertTrue(guillotine_packable(boxes, 4, 4))
        self.assertTrue(free_packable(boxes, 4, 4))

    def test_too_big(self):
        self.assertFalse(guillotine_packable([Box(6, 1)], 5, 5))
        self.assertFalse(free_packable([Box(6, 1)], 5, 5))

    def test_rotation_ban(self):
        self.assertTrue(guillotine_packable([Box(3, 2)], 2, 3))
        self.assertFalse(guillotine_packable(
            [Box(3, 2, rotatable=False)], 2, 3))

    def test_guillotine_never_beats_free_census(self):
        for inst in census_instances(seed=3, count=20, n=6, lo=1, hi=4):
            self.assertLessEqual(best_area(inst, 6, 6, "guillotine"),
                                 best_area(inst, 6, 6, "free"))


class TestConstraints(unittest.TestCase):
    def test_support_fraction_exact(self):
        pillar = Placed(Box(1, 2), 0, 0, 1, 2)
        beam = Placed(Box(4, 1), 0, 2, 4, 1)
        self.assertEqual(support_fraction(pillar, [pillar, beam]),
                         Fraction(1))
        self.assertEqual(support_fraction(beam, [pillar, beam]),
                         Fraction(1, 4))

    def test_centre_of_mass_exact(self):
        heavy = Placed(Box(2, 2, weight=10), 2, 0, 2, 2)
        left = Placed(Box(2, 2, weight=1), 0, 0, 2, 2)
        right = Placed(Box(2, 2, weight=1), 4, 0, 2, 2)
        cx, cy = centre_of_mass([left, heavy, right])
        self.assertEqual(cx, Fraction(3))
        self.assertEqual(cy, Fraction(1))

    def test_balance_exact_search_not_truncated(self):
        # Heavy box in the middle balances exactly; the search must
        # find that placement however late it is generated.
        boxes = [Box(2, 2, weight=10), Box(2, 2, weight=1),
                 Box(2, 2, weight=1)]
        self.assertEqual(best_area(boxes, 6, 2, "free",
                                   balance_tol=Fraction(0)), 12)

    def test_fragile_nothing_on_top(self):
        fragile = Placed(Box(2, 1, fragile=True), 0, 0, 2, 1)
        on_top = Placed(Box(2, 1), 0, 1, 2, 1)
        beside = Placed(Box(2, 1), 2, 0, 2, 1)
        self.assertFalse(placement_ok([fragile, on_top], 4, 2))
        self.assertTrue(placement_ok([fragile, beside], 4, 2))

    def test_weight_cap(self):
        boxes = [Box(2, 2, weight=5), Box(2, 2, weight=5)]
        self.assertEqual(best_area(boxes, 4, 2, "guillotine",
                                   weight_cap=9), 4)
        self.assertEqual(best_area(boxes, 4, 2, "guillotine",
                                   weight_cap=10), 8)

    def test_priority_value(self):
        boxes = [Box(4, 4, value=10)] + [Box(2, 2, value=9)
                                          for _ in range(4)]
        self.assertEqual(best_value(boxes, 4, 4, "free"), 36)


class TestPenalty(unittest.TestCase):
    BOXES = [Box(3, 3, weight=10), Box(3, 3, weight=10),
             Box(2, 2, weight=1), Box(2, 2, weight=1),
             Box(2, 3, weight=4)]

    def test_feasible_best(self):
        self.assertEqual(best_area(self.BOXES, 6, 6, "guillotine",
                                   weight_cap=15), 19)

    def test_switching_thresholds(self):
        # lambda <= 9/10: area 32, overweight 11 wins.
        self.assertEqual(penalised_best(self.BOXES, 6, 6,
                                        Fraction(1, 2), 15),
                         (Fraction(53, 2), 32, 11))
        # 9/10 < lambda <= 4: area 23, overweight 1 wins.
        self.assertEqual(penalised_best(self.BOXES, 6, 6,
                                        Fraction(2), 15),
                         (Fraction(21), 23, 1))
        # lambda > 4: feasible optimum.
        score, area, over = penalised_best(self.BOXES, 6, 6,
                                           Fraction(5), 15)
        self.assertEqual((area, over), (19, 0))


class TestDecoderAndAlns(unittest.TestCase):
    def test_decode_respects_container_and_overlap(self):
        inst = make(500, 8, 2, 4)
        placed = decode(greedy_order(inst), inst, 6, 6)
        for p in placed:
            self.assertLessEqual(p.x + p.w, 6)
            self.assertLessEqual(p.y + p.h, 6)
        for i, p in enumerate(placed):
            for q in placed[i + 1:]:
                self.assertFalse(p.overlaps(q))

    def test_alns_hits_optimum_hard_census(self):
        for s in range(8):
            inst = make(500 + s, 8, 2, 4)
            opt = best_area(inst, 6, 6, "guillotine")
            best, _, _, _ = alns(inst, 6, 6, iterations=40, seed=s)
            self.assertEqual(best, opt)

    def test_alns_weights_are_fractions(self):
        inst = make(700, 12, 2, 5)
        best, _, weights, uses = alns(inst, 8, 8, iterations=30, seed=42)
        self.assertEqual(best, 64)
        self.assertTrue(all(isinstance(w, Fraction)
                            for w in weights.values()))
        self.assertEqual(sum(uses.values()), 30)

    def test_alns_deterministic(self):
        inst = make(501, 8, 2, 4)
        a = alns(inst, 6, 6, iterations=20, seed=7)
        b = alns(inst, 6, 6, iterations=20, seed=7)
        self.assertEqual(a[0], b[0])
        self.assertEqual(a[1], b[1])

    def test_block_granularity_trap(self):
        boxes = [Box(3, 3)] + [Box(2, 2) for _ in range(4)]
        self.assertEqual(best_area(boxes, 5, 5, "free"), 21)
        self.assertEqual(best_area([Box(3, 3), Box(4, 4)], 5, 5,
                                   "free"), 16)


if __name__ == "__main__":
    unittest.main()
