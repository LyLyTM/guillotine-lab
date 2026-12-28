"""Benchmarks for guillotine-lab: 12 exact tables (seeded, reproducible).

Run: python3 benchmarks/bench.py
"""
import itertools
import random
import sys
import time
from collections import Counter
from fractions import Fraction
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from guillotine_lab import (  # noqa: E402
    Box, alns, best_area, best_value, census_instances, decode,
    free_packable, greedy_order, guillotine_packable, penalised_best,
    pinwheel_boxes,
)


def make(seed, n, lo, hi):
    rng = random.Random(seed)
    return [Box(rng.randint(lo, hi), rng.randint(lo, hi))
            for _ in range(n)]


def mean(xs):
    return Fraction(sum(xs), len(xs))


def main():
    t0 = time.time()

    print("== 1. Pinwheel: free tiling vs guillotine (5x5, four 3x2 + 1x1)")
    pw = pinwheel_boxes()
    print("  free packable all:", free_packable(pw, 5, 5),
          "| guillotine packable all:", guillotine_packable(pw, 5, 5))
    print("  best area free:", best_area(pw, 5, 5, "free"),
          "| best area guillotine:", best_area(pw, 5, 5, "guillotine"),
          "of 25")

    print("== 2. Census: guillotine gap vs free optimum (seeded)")
    for W, n, lo, hi, seed, count in [(5, 7, 1, 3, 5, 100),
                                      (6, 7, 2, 4, 2, 40),
                                      (6, 8, 1, 4, 3, 40)]:
        gaps = []
        for inst in census_instances(seed=seed, count=count, n=n,
                                     lo=lo, hi=hi):
            gaps.append(best_area(inst, W, W, "free")
                        - best_area(inst, W, W, "guillotine"))
        print(f"  {W}x{W} n={n} sizes {lo}-{hi}: gap dist "
              f"{dict(sorted(Counter(gaps).items()))} mean {mean(gaps)}")

    print("== 3. Value of rotation (guillotine optimum, census)")
    for W in (5, 6):
        diffs = []
        for inst in census_instances(seed=7, count=40, n=6, lo=1, hi=4):
            norot = [Box(b.w, b.h, rotatable=False) for b in inst]
            diffs.append(best_area(inst, W, W, "guillotine")
                         - best_area(norot, W, W, "guillotine"))
        print(f"  {W}x{W}: rotation gain dist "
              f"{dict(sorted(Counter(diffs).items()))} mean {mean(diffs)}")

    print("== 4. Support constraint sweep (6x6, n=7, sizes 1-4, free)")
    insts = census_instances(seed=11, count=30, n=7, lo=1, hi=4)
    for s in (None, Fraction(1, 4), Fraction(1, 2), Fraction(3, 4),
              Fraction(1)):
        vals = [best_area(i, 6, 6, "free", support_min=s) for i in insts]
        print(f"  support_min={s}: mean area {mean(vals)} "
              f"({float(mean(vals)):.2f})")

    print("== 5. Load-balance sweep (6x6, random weights 1-20, "
          "|COMx - 3| <= tol)")
    rng = random.Random(31)
    heavy = [[Box(rng.randint(1, 4), rng.randint(1, 4),
                  weight=rng.randint(1, 20)) for _ in range(7)]
             for _ in range(12)]
    for tol in (None, Fraction(1), Fraction(1, 2), Fraction(0)):
        vals = [best_area(i, 6, 6, "free", balance_tol=tol)
                for i in heavy]
        print(f"  balance_tol={tol}: mean area {mean(vals)} "
              f"({float(mean(vals)):.2f})")

    print("== 6. Fragility and weight cap")
    finsts = census_instances(seed=41, count=20, n=7, lo=1, hi=4)
    base = [best_area(i, 6, 6, "free") for i in finsts]
    frag = []
    for inst in finsts:
        mod = [Box(b.w, b.h, fragile=(k % 2 == 0))
               for k, b in enumerate(inst)]
        frag.append(best_area(mod, 6, 6, "free"))
    print(f"  half the boxes fragile: mean {mean(frag)} vs {mean(base)}, "
          f"binds in {sum(f < b for f, b in zip(frag, base))}/20")
    weighted = [[Box(b.w, b.h, weight=b.area) for b in inst]
                for inst in insts]
    for cap in (36, 30, 24, 18):
        vals = [best_area(i, 6, 6, "guillotine", weight_cap=cap)
                for i in weighted]
        print(f"  weight_cap={cap} (weight=area): mean area {mean(vals)}")

    print("== 7. Priority values vs area (4x4: one 4x4 v=10, four 2x2 v=9)")
    boxes = [Box(4, 4, value=10)] + [Box(2, 2, value=9) for _ in range(4)]
    print("  best area:", best_area(boxes, 4, 4, "free"),
          "| best value:", best_value(boxes, 4, 4, "free"),
          "| value of area-optimal (the 4x4): 10")

    print("== 8. Progressive penalty: exact switching thresholds")
    boxes = [Box(3, 3, weight=10), Box(3, 3, weight=10),
             Box(2, 2, weight=1), Box(2, 2, weight=1),
             Box(2, 3, weight=4)]
    print("  container 6x6, weight cap 15, feasible best area:",
          best_area(boxes, 6, 6, "guillotine", weight_cap=15))
    for lam in (Fraction(0), Fraction(1, 2), Fraction(9, 10),
                Fraction(1), Fraction(2), Fraction(4), Fraction(5)):
        score, area, over = penalised_best(boxes, 6, 6, lam, 15)
        print(f"  lambda={lam}: penalised score {score}, "
              f"chosen area {area}, overweight {over}")

    print("== 9. Decoder reachability vs guillotine optimum (6x6 n=8)")
    hard = [make(500 + s, 8, 2, 4) for s in range(4)]
    for s, inst in enumerate(hard):
        opt = best_area(inst, 6, 6, "guillotine")
        dec = max(sum(p.area for p in decode(perm, inst, 6, 6))
                  for perm in itertools.permutations(range(8)))
        print(f"  instance {s}: guillotine optimum {opt}, "
              f"best over all 40320 permutations {dec}")

    print("== 10. ALNS vs greedy vs random shuffles (6x6 n=8, 8 instances)")
    hard8 = [make(500 + s, 8, 2, 4) for s in range(8)]
    opt = [best_area(i, 6, 6, "guillotine") for i in hard8]
    greedy = [sum(p.area for p in decode(greedy_order(i), i, 6, 6))
              for i in hard8]
    print(f"  optimum mean {mean(opt)}, greedy mean {mean(greedy)}")
    for iters in (5, 10, 20, 40):
        vals, hits = [], 0
        for s, inst in enumerate(hard8):
            for seed in range(5):
                v = alns(inst, 6, 6, iterations=iters,
                         seed=1000 * seed + s)[0]
                vals.append(v)
                hits += v == opt[s]
        print(f"  ALNS {iters} iters: mean {mean(vals)}, "
              f"hits optimum {hits}/40")
    for shuffles in (40, 960):
        vals = []
        for s, inst in enumerate(hard8):
            rng = random.Random(900 + s)
            best = 0
            for _ in range(shuffles):
                order = list(range(8))
                rng.shuffle(order)
                best = max(best, sum(p.area for p in
                                     decode(order, inst, 6, 6)))
            vals.append(best)
        print(f"  random {shuffles} shuffles: mean {mean(vals)} "
              f"(ALNS 40 iters uses ~960 decodes in repair)")

    print("== 11. Adaptive weights and destroy size (ablations)")
    for iters in (10, 20):
        for label, kw in (("adaptive", {}), ("uniform",
                                              {"adaptive": False})):
            vals, hits = [], 0
            for s, inst in enumerate(hard8):
                for seed in range(5):
                    v = alns(inst, 6, 6, iterations=iters,
                             seed=1000 * seed + s, **kw)[0]
                    vals.append(v)
                    hits += v == opt[s]
            print(f"  6x6 {iters} iters {label}: mean {mean(vals)}, "
                  f"hits {hits}/40")
    big = [make(700 + s, 12, 2, 5) for s in range(6)]
    greedy = [sum(p.area for p in decode(greedy_order(i), i, 8, 8))
              for i in big]
    print(f"  8x8 n=12 sizes 2-5: greedy mean {mean(greedy)} of 64")
    for label, kw in (("adaptive k=2", {"destroy_k": 2}),
                      ("adaptive k=3", {}),
                      ("adaptive k=5", {"destroy_k": 5}),
                      ("uniform k=3", {"adaptive": False})):
        vals = [alns(i, 8, 8, iterations=30, seed=42 + s, **kw)[0]
                for s, i in enumerate(big)]
        print(f"  8x8 30 iters {label}: mean {mean(vals)}, "
              f"full 64 in {sum(v == 64 for v in vals)}/6")

    for shuffles in (30, 300):
        vals = []
        for s, inst in enumerate(big):
            rng = random.Random(900 + s)
            best = 0
            for _ in range(shuffles):
                order = list(range(12))
                rng.shuffle(order)
                best = max(best, sum(p.area for p in
                                     decode(order, inst, 8, 8)))
            vals.append(best)
        print(f"  8x8 random {shuffles} shuffles: mean {mean(vals)}")

    print("== 12. Block merging: granularity trap and symmetry")
    boxes = [Box(3, 3)] + [Box(2, 2) for _ in range(4)]
    print("  5x5, one 3x3 + four 2x2: best area free",
          best_area(boxes, 5, 5, "free"))
    block = [Box(3, 3), Box(4, 4)]  # four 2x2 forced into one block
    print("  four 2x2 forced into a single 4x4 block: best area",
          best_area(block, 5, 5, "free"))
    for n in (8, 12, 16):
        print(f"  {n} identical boxes: subsets 2^{n}={2 ** n} vs "
              f"counts n+1={n + 1}; permutations {n}! vs 1 block order")

    print(f"\ntotal {time.time() - t0:.1f}s")


if __name__ == "__main__":
    main()
