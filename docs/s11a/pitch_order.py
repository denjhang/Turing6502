"""Offline S11A candidate. Produce (operation, parameter) pairs, no USB I/O."""
from functools import lru_cache
from itertools import permutations

from small_patch import DIGIT_CODES, K


def digits(old, target):
    return tuple(j for j in range(5) if ((old ^ target) >> (4*j)) & 15)


def raw_steps(old, target, order):
    for j in order:
        v = (target >> (4*j)) & 15
        old = (old & ~(15 << (4*j))) | (v << (4*j))
        yield j, DIGIT_CODES[j][v], old


def cost(steps, target):
    # Minimise worst error should the host stall after ANY completed write.
    # Tie-break by number of requests, then equal-dwell absolute error.
    errors = [abs(k-target) for _, _, k in steps]
    return max(errors, default=0), len(steps), sum(errors)


@lru_cache(maxsize=4096)
def plan(old, target):
    """old must be the confirmed step. None forces all digits to be set."""
    if not 0 <= target < 1 << 20 or old is not None and not 0 <= old < 1 << 20:
        raise ValueError("step outside 20-bit range")
    if old == target:
        return ()
    if target in K:
        return ((6, K.index(target)),)
    changed = digits(old, target) if old is not None else tuple(range(5))
    if old is None:
        # No assumptions about RAM on power-up. Use with volume already zero.
        best = tuple(raw_steps(0, target, reversed(changed)))
    else:
        best = min((tuple(raw_steps(old, target, seq))
                    for seq in permutations(changed)), key=lambda s: cost(s, target))
    score = cost(best, target)
    if len(changed) > 1:
        for code, anchor in enumerate(K):
            if abs(anchor-target) > score[0] or anchor == old:
                continue
            tail = digits(anchor, target)
            if 1 + len(tail) > len(changed):
                continue
            steps = ((6, code, anchor), *raw_steps(anchor, target, reversed(tail)))
            if cost(steps, target) < score:
                best, score = steps, cost(steps, target)
    return tuple((op, value) for op, value, _ in best)
