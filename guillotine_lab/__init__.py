"""Exact toy lab for guillotine container loading and ALNS.

Inspired only by the abstract of arXiv:2612.39109 (learning-guided ALNS
for guillotine container loading with practical constraints).  This lab
does not reproduce the paper's algorithm, instances or numbers.  It
formalises, in 2D with integer sizes and exact Fraction arithmetic:

* guillotine packability by recursive bipartition DP,
* free (non-guillotine) packability by corner-point backtracking,
* practical constraints: orientation, support, fragility (nothing on
  top), weight cap, load balance (centre of mass), priority values,
* progressive penalties for infeasible solutions and the exact penalty
  threshold where the penalised optimum becomes feasible,
* a permutation-decoder ALNS with destroy/repair operators, adaptive
  operator weights (exact Fractions) and threshold acceptance,
* block merging of identical boxes and its effect on search size.

Standard library only.  Randomness, where used, is seeded and therefore
reproducible; counts reported from it are exact for the stated seed.
"""

from fractions import Fraction
from functools import lru_cache
import itertools
import random

__all__ = [
    "Box", "Placed", "orientations", "guillotine_packable",
    "free_placements", "free_packable", "best_area", "best_value",
    "support_fraction", "centre_of_mass", "placement_ok",
    "decode", "alns", "greedy_order", "penalised_best",
    "pinwheel_boxes", "census_instances",
]


class Box:
    """An axis-aligned rectangle; integer sizes, optional rotation ban."""

    __slots__ = ("w", "h", "rotatable", "weight", "value", "fragile")

    def __init__(self, w, h, rotatable=True, weight=1, value=None,
                 fragile=False):
        self.w = w
        self.h = h
        self.rotatable = rotatable
        self.weight = weight
        self.value = w * h if value is None else value
        self.fragile = fragile

    @property
    def area(self):
        return self.w * self.h

    def __repr__(self):
        return f"Box({self.w}x{self.h})"


class Placed:
    """A box placed at integer corner (x, y) with placed size (w, h)."""

    __slots__ = ("box", "x", "y", "w", "h")

    def __init__(self, box, x, y, w, h):
        self.box = box
        self.x, self.y, self.w, self.h = x, y, w, h

    @property
    def area(self):
        return self.w * self.h

    def overlaps(self, other):
        return not (self.x + self.w <= other.x or
                    other.x + other.w <= self.x or
                    self.y + self.h <= other.y or
                    other.y + other.h <= self.y)


def orientations(box):
    if box.rotatable and box.w != box.h:
        return ((box.w, box.h), (box.h, box.w))
    return ((box.w, box.h),)


# ----------------------------------------------------------------------
# Guillotine packability: recursive bipartition of the subset.
# A subset is guillotine-packable in a W x H region iff it is empty,
# a single box that fits, or some full cut (vertical at x or horizontal
# at y) splits it into two nonempty parts packable in the two sides.
# ----------------------------------------------------------------------

def guillotine_packable(boxes, W, H):
    boxes = tuple(boxes)
    n = len(boxes)
    if n == 0:
        return True
    if sum(b.area for b in boxes) > W * H:
        return False

    @lru_cache(maxsize=None)
    def area_of(mask):
        return sum(boxes[i].area for i in range(n) if mask >> i & 1)

    @lru_cache(maxsize=None)
    def pack(mask, w, h):
        if mask == 0:
            return True
        if area_of(mask) > w * h:
            return False
        idx = [i for i in range(n) if mask >> i & 1]
        if len(idx) == 1:
            b = boxes[idx[0]]
            return any(bw <= w and bh <= h for bw, bh in orientations(b))
        # A single box placed in a corner plus a guillotine remainder is
        # covered by the bipartition recursion below (singleton parts).
        low = idx[0]
        rest = mask ^ (1 << low)
        sub = rest
        while True:
            part = sub | (1 << low)
            other = mask ^ part
            if other:
                for x in range(1, w):
                    if pack(part, x, h) and pack(other, w - x, h):
                        return True
                    if pack(other, x, h) and pack(part, w - x, h):
                        return True
                for y in range(1, h):
                    if pack(part, w, y) and pack(other, w, h - y):
                        return True
                    if pack(other, w, y) and pack(part, w, h - y):
                        return True
            if sub == 0:
                break
            sub = (sub - 1) & rest
        return False

    return pack((1 << n) - 1, W, H)


# ----------------------------------------------------------------------
# Free packability: backtracking over the full integer grid.  Corner
# points {0} u {x_i + w_i} would suffice for pure area, but practical
# constraints (weight, fragility) distinguish boxes, so which box sits
# in the corner matters; the full grid stays exact for all of them.
# Containers in this lab are small, so the grid is cheap.
# ----------------------------------------------------------------------

def free_placements(boxes, W, H, limit=1, predicate=None):
    """Return up to ``limit`` placements (lists of Placed) of all boxes.

    If ``predicate`` is given, only placements satisfying it are
    returned and the search continues until ``limit`` such placements
    are found or the space is exhausted (no arbitrary truncation).
    """
    boxes = list(boxes)

    def signature(b):
        return (b.w, b.h, b.rotatable, b.weight, b.fragile, b.value)

    order = sorted(range(len(boxes)),
                   key=lambda i: (-boxes[i].area, signature(boxes[i])))
    placed = []
    found = []
    failed = set()

    def rec(k):
        if len(found) >= limit:
            return
        if k == len(order):
            if predicate is None or predicate(placed):
                found.append(list(placed))
            return
        # Failed-state memo: future feasibility and the predicate only
        # depend on the multiset of placed geometry/weight/fragility.
        state = (k, tuple(sorted(
            (p.x, p.y, p.w, p.h, p.box.weight, p.box.fragile)
            for p in placed)))
        if state in failed:
            return
        before = len(found)
        b = boxes[order[k]]
        # Symmetry breaking among identical consecutive boxes.
        prev = placed[-1] if k and signature(boxes[order[k - 1]]) \
            == signature(b) else None
        xs = range(W + 1)
        ys = range(H + 1)
        seen = set()
        for bw, bh in orientations(b):
            if bw > W or bh > H:
                continue
            for x in xs:
                if x + bw > W:
                    continue
                for y in ys:
                    if y + bh > H or (x, y, bw, bh) in seen:
                        continue
                    if prev is not None and (y, x, bw) < \
                            (prev.y, prev.x, prev.w):
                        continue
                    seen.add((x, y, bw, bh))
                    cand = Placed(b, x, y, bw, bh)
                    if any(cand.overlaps(p) for p in placed):
                        continue
                    placed.append(cand)
                    rec(k + 1)
                    placed.pop()
                    if len(found) >= limit:
                        return
        if len(found) == before:
            failed.add(state)

    if sum(b.area for b in boxes) <= W * H:
        rec(0)
    return found


def free_packable(boxes, W, H):
    return bool(free_placements(boxes, W, H, limit=1))


# ----------------------------------------------------------------------
# Practical constraints on a complete placement.
# ----------------------------------------------------------------------

def support_fraction(p, placed):
    """Fraction of p's bottom edge supported from below (exact).

    Boxes on the floor (y == 0) are fully supported.  Otherwise the
    supported width is the total overlap of p's bottom edge with the
    top edges of boxes directly beneath it.
    """
    if p.y == 0:
        return Fraction(1)
    supported = 0
    for q in placed:
        if q is p or q.y + q.h != p.y:
            continue
        lo = max(p.x, q.x)
        hi = min(p.x + p.w, q.x + q.w)
        if hi > lo:
            supported += hi - lo
    return Fraction(supported, p.w)


def centre_of_mass(placed):
    """Exact (x, y) centre of mass, mass = box weight."""
    total = sum(p.box.weight for p in placed)
    cx = sum(Fraction(p.box.weight) * Fraction(2 * p.x + p.w, 2)
             for p in placed) / total
    cy = sum(Fraction(p.box.weight) * Fraction(2 * p.y + p.h, 2)
             for p in placed) / total
    return cx, cy


def placement_ok(placed, W, H, support_min=None, balance_tol=None,
                 weight_cap=None):
    """Check practical constraints; None disables a constraint."""
    if weight_cap is not None:
        if sum(p.box.weight for p in placed) > weight_cap:
            return False
    if support_min is not None:
        if any(support_fraction(p, placed) < support_min
               for p in placed):
            return False
    # Fragile boxes carry nothing on top of them.
    for p in placed:
        if not p.box.fragile:
            continue
        for q in placed:
            if q is p or q.y != p.y + p.h:
                continue
            if max(p.x, q.x) < min(p.x + p.w, q.x + q.w):
                return False
    if balance_tol is not None and placed:
        cx, _ = centre_of_mass(placed)
        if abs(cx - Fraction(W, 2)) > balance_tol:
            return False
    return True


# ----------------------------------------------------------------------
# Exact optima over subsets (small n).
# ----------------------------------------------------------------------

def _subsets_by(boxes, key):
    idx = list(range(len(boxes)))
    subs = []
    for r in range(len(boxes) + 1):
        for comb in itertools.combinations(idx, r):
            subs.append(comb)
    subs.sort(key=lambda c: -sum(key(boxes[i]) for i in c))
    return subs


def best_area(boxes, W, H, mode="guillotine", **constraints):
    """Maximum packed area; mode 'guillotine' or 'free'.

    Constraints (support_min, balance_tol, weight_cap) apply to free
    mode placements; guillotine mode ignores placement constraints
    except weight_cap, which is subset-level.
    """
    weight_cap = constraints.get("weight_cap")
    for comb in _subsets_by(boxes, lambda b: b.area):
        sub = [boxes[i] for i in comb]
        if weight_cap is not None and \
                sum(b.weight for b in sub) > weight_cap:
            continue
        if mode == "guillotine":
            if guillotine_packable(sub, W, H):
                return sum(b.area for b in sub)
        else:
            ok = lambda placed: placement_ok(placed, W, H, **constraints)
            if free_placements(sub, W, H, limit=1, predicate=ok):
                return sum(b.area for b in sub)
    return 0


def best_value(boxes, W, H, mode="free", **constraints):
    """Maximum packed value (priority weights), exact subset search."""
    weight_cap = constraints.get("weight_cap")
    for comb in _subsets_by(boxes, lambda b: b.value):
        sub = [boxes[i] for i in comb]
        if weight_cap is not None and \
                sum(b.weight for b in sub) > weight_cap:
            continue
        if mode == "guillotine":
            if guillotine_packable(sub, W, H):
                return sum(b.value for b in sub)
        else:
            ok = lambda placed: placement_ok(placed, W, H, **constraints)
            if free_placements(sub, W, H, limit=1, predicate=ok):
                return sum(b.value for b in sub)
    return 0


# ----------------------------------------------------------------------
# Progressive penalties: allow infeasible (overweight / unbalanced /
# unsupported) subsets, charge lambda per unit violation, and find the
# exact lambda where the penalised optimum switches to feasible.
# ----------------------------------------------------------------------

def penalised_best(boxes, W, H, lam, weight_cap):
    """Max over guillotine-packable subsets of area - lam*overweight.

    Returns (score, area, overweight) as exact Fractions/ints.
    """
    best = None
    for comb in _subsets_by(boxes, lambda b: b.area):
        sub = [boxes[i] for i in comb]
        if not guillotine_packable(sub, W, H):
            continue
        area = sum(b.area for b in sub)
        over = max(0, sum(b.weight for b in sub) - weight_cap)
        score = Fraction(area) - lam * over
        if best is None or score > best[0]:
            best = (score, area, over)
    return best


# ----------------------------------------------------------------------
# Permutation decoder: guillotine free-rectangle insertion.
# Boxes are inserted in permutation order into the free rectangle with
# best area fit; the remainder is split along the short (or long) axis.
# Unplaced boxes simply do not contribute area.
# ----------------------------------------------------------------------

def decode(order, boxes, W, H, split="short"):
    free = [(0, 0, W, H)]  # x, y, w, h
    placed = []
    for i in order:
        b = boxes[i]
        best = None  # (waste, rect_idx, bw, bh)
        for ri, (x, y, w, h) in enumerate(free):
            for bw, bh in orientations(b):
                if bw <= w and bh <= h:
                    waste = w * h - bw * bh
                    if best is None or waste < best[0]:
                        best = (waste, ri, bw, bh)
        if best is None:
            continue
        _, ri, bw, bh = best
        x, y, w, h = free.pop(ri)
        placed.append(Placed(b, x, y, bw, bh))
        # Guillotine split of the L-shaped remainder into two rects.
        right_w, top_h = w - bw, h - bh
        short_first = (right_w <= top_h) if split == "short" \
            else (right_w > top_h)
        if short_first:
            # vertical cut first: right strip full height of the box,
            # top strip full width of the free rect
            if right_w > 0:
                free.append((x + bw, y, right_w, bh))
            if top_h > 0:
                free.append((x, y + bh, w, top_h))
        else:
            if top_h > 0:
                free.append((x, y + bh, bw, top_h))
            if right_w > 0:
                free.append((x + bw, y, right_w, h))
    return placed


def _score(order, boxes, W, H, split="short"):
    return sum(p.area for p in decode(order, boxes, W, H, split))


def greedy_order(boxes, key="area"):
    if key == "area":
        return sorted(range(len(boxes)), key=lambda i: -boxes[i].area)
    if key == "density":
        return sorted(range(len(boxes)),
                      key=lambda i: -Fraction(boxes[i].value,
                                              boxes[i].area))
    if key == "perimeter":
        return sorted(range(len(boxes)),
                      key=lambda i: -(boxes[i].w + boxes[i].h))
    raise ValueError(key)


# ----------------------------------------------------------------------
# ALNS on permutations: destroy (random / worst / related / segment),
# repair by best-position reinsertion, adaptive operator weights with
# exact Fraction updates, threshold acceptance that cools linearly.
# ----------------------------------------------------------------------

DESTROY_OPS = ("random", "worst", "related", "segment")


def _destroy(order, boxes, W, H, op, k, rng, split="short"):
    n = len(order)
    k = max(1, min(k, n))
    if op == "random":
        removed = rng.sample(order, k)
    elif op == "worst":
        # Boxes contributing least: unplaced first, then smallest area.
        placed_ids = {id(p.box) for p in decode(order, boxes, W, H, split)}
        ranked = sorted(order, key=lambda i: (
            id(boxes[i]) in placed_ids, boxes[i].area))
        removed = ranked[:k]
    elif op == "related":
        seed = rng.choice(order)
        sb = boxes[seed]
        ranked = sorted(order, key=lambda i: (
            abs(boxes[i].w - sb.w) + abs(boxes[i].h - sb.h), i))
        removed = ranked[:k]
    elif op == "segment":
        start = rng.randrange(n)
        removed = [order[(start + j) % n] for j in range(k)]
    else:
        raise ValueError(op)
    rest = [i for i in order if i not in set(removed)]
    return rest, removed


def _repair(rest, removed, boxes, W, H, split="short", regret=False):
    """Reinsert removed boxes one at a time at their best position."""
    order = list(rest)
    pending = list(removed)
    while pending:
        choices = []  # (gain, regret_gain, box, position)
        base = _score(order, boxes, W, H, split)
        for i in pending:
            gains = []
            for pos in range(len(order) + 1):
                cand = order[:pos] + [i] + order[pos:]
                gains.append((_score(cand, boxes, W, H, split) - base,
                              pos))
            gains.sort(reverse=True)
            best_gain, best_pos = gains[0]
            second = gains[1][0] if len(gains) > 1 else best_gain
            choices.append((best_gain, best_gain - second, i, best_pos))
        if regret:
            choices.sort(key=lambda c: (-c[1], -c[0], c[2]))
        else:
            choices.sort(key=lambda c: (-c[0], c[2]))
        _, _, box_i, pos = choices[0]
        order.insert(pos, box_i)
        pending.remove(box_i)
    return order


def alns(boxes, W, H, iterations=200, seed=0, destroy_k=3,
         adaptive=True, split="short", regret=False,
         reaction=Fraction(1, 5), start=None):
    """Run ALNS; returns (best_area, best_order, weights, op_stats).

    Weights are exact Fractions.  Scores: new global best = 5,
    improvement over current = 2, accepted non-improving = 1, else 0.
    Acceptance: candidate accepted if score >= current - threshold,
    threshold cools linearly from 2 to 0 over the run (exact Fraction).
    """
    rng = random.Random(seed)
    order = list(start) if start is not None else greedy_order(boxes)
    cur = _score(order, boxes, W, H, split)
    best_order, best = list(order), cur
    weights = {op: Fraction(1) for op in DESTROY_OPS}
    uses = {op: 0 for op in DESTROY_OPS}
    total_uses = {op: 0 for op in DESTROY_OPS}
    scores = {op: Fraction(0) for op in DESTROY_OPS}
    segment = max(1, iterations // 10)
    for t in range(iterations):
        if adaptive:
            total = sum(weights.values())
            r = Fraction(rng.randrange(10 ** 6), 10 ** 6) * total
            acc = Fraction(0)
            op = DESTROY_OPS[-1]
            for cand_op in DESTROY_OPS:
                acc += weights[cand_op]
                if r < acc:
                    op = cand_op
                    break
        else:
            op = DESTROY_OPS[rng.randrange(len(DESTROY_OPS))]
        rest, removed = _destroy(order, boxes, W, H, op, destroy_k, rng,
                                 split)
        cand_order = _repair(rest, removed, boxes, W, H, split, regret)
        cand = _score(cand_order, boxes, W, H, split)
        threshold = Fraction(2 * (iterations - t), iterations)
        uses[op] += 1
        total_uses[op] += 1
        if cand > best:
            scores[op] += 5
            best, best_order = cand, list(cand_order)
            order, cur = cand_order, cand
        elif cand > cur:
            scores[op] += 2
            order, cur = cand_order, cand
        elif Fraction(cand) >= Fraction(cur) - threshold:
            scores[op] += 1
            order, cur = cand_order, cand
        if adaptive and (t + 1) % segment == 0:
            for o in DESTROY_OPS:
                if uses[o]:
                    avg = scores[o] / uses[o]
                    weights[o] = (1 - reaction) * weights[o] \
                        + reaction * avg
                    uses[o] = 0
                    scores[o] = Fraction(0)
    return best, best_order, weights, total_uses


# ----------------------------------------------------------------------
# Instances.
# ----------------------------------------------------------------------

def pinwheel_boxes():
    """Four 3x2 rectangles and a 1x1 square: tile 5x5, no first cut."""
    return [Box(3, 2) for _ in range(4)] + [Box(1, 1)]


def census_instances(seed=0, count=40, n=5, lo=1, hi=3):
    """Deterministic pseudo-random small instances (sizes lo..hi)."""
    rng = random.Random(seed)
    insts = []
    for _ in range(count):
        insts.append([Box(rng.randint(lo, hi), rng.randint(lo, hi))
                      for _ in range(n)])
    return insts
