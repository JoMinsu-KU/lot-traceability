"""Sharp marginal lot counts for lossless, serial, discrete assembly logs."""
from dataclasses import dataclass
from itertools import accumulate
import numpy as np


@dataclass
class Ledger:
    sizes: list
    opened: list  # zero-based output order containing each lot opening
    draws: list   # shipped quantities; remaining stock is a separate sink

    def validate(self):
        if not self.sizes or not self.draws or len(self.opened) != len(self.sizes):
            raise ValueError("invalid ledger dimensions")
        if any(int(x) != x or x <= 0 for x in self.sizes + self.draws):
            raise ValueError("quantities must be positive integers")
        if sorted(self.opened) != self.opened or any(int(x) != x or x < 0 or x >= len(self.draws) for x in self.opened):
            raise ValueError("invalid opening bin")
        received = np.bincount(self.opened, weights=self.sizes, minlength=len(self.draws))
        if np.any(np.cumsum(received) < np.cumsum(self.draws)):
            raise ValueError("inventory deficit")


def margins(log, cuts=()):
    """A cut i certifies an empty tray immediately before lot i (0-based)."""
    log.validate()
    ns, nb = len(log.sizes), len(log.draws)
    if any(int(i) != i or not 0 < i < ns for i in cuts):
        raise ValueError("invalid cut")
    supplied = [0, *accumulate(log.sizes)]
    issued = [0, *accumulate(log.draws)]
    issued.append(supplied[-1])
    for i in cuts:
        j = log.opened[i]
        if not issued[j] <= supplied[i] <= issued[j+1]:
            raise ValueError("empty certificate outside opening bin")
    lo, hi = (np.zeros((ns, nb+1), dtype=int) for _ in range(2))
    edges = [0, *sorted(set(cuts)), ns]
    for a, b in zip(edges, edges[1:]):
        sizes = np.array(log.sizes[a:b], dtype=int)
        opened = np.array(log.opened[a:b])
        left = np.zeros_like(sizes)
        right = np.zeros_like(sizes)
        stock = 0
        for j, (u, v) in enumerate(zip(issued, issued[1:])):
            d = max(0, min(v, supplied[b])-max(u, supplied[a]))
            new = np.where(opened == j, sizes, 0)
            stock += int(new.sum()) - d
            if stock < 0:
                raise ValueError("infeasible segment")
            left += new
            right += new
            lo[a:b, j] = np.maximum(0, left-stock)
            hi[a:b, j] = np.minimum(right, d)
            left = np.maximum(0, left-d)
            right = np.minimum(stock, right)
        if stock:
            raise ValueError("unbalanced segment")
    return lo, hi

