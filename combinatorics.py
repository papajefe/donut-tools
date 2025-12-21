# /// script
# requires-python = ">=3.14"
# dependencies = []
# ///

"""
Combinatorial number system for ranking/unranking combinations with replacement.

Usage:
    from combinatorics import rank_combination, unrank_combination

    # Convert berry indices (0,0,1,2,2,2,3,5) to unique index
    index = rank_combination((0, 0, 1, 2, 2, 2, 3, 5), n=33)

    # Convert index back to berry indices
    combo = unrank_combination(index, n=33, r=8)
"""

from math import comb


def count_combinations_with_replacement(n: int, r: int) -> int:
    """Count combinations with replacement: C(n+r-1, r)."""
    return comb(n + r - 1, r)


def rank_combination(combo: tuple[int, ...], n: int) -> int:
    """
    Convert sorted berry indices to unique combination index.

    Uses bijection: combinations_with_replacement(n, r) <-> combinations(n+r-1, r)
    Transform: (c[0], c[1], ..., c[r-1]) -> (c[0], c[1]+1, c[2]+2, ..., c[r-1]+r-1)
    Then rank the transformed tuple as a regular combination.
    """
    r = len(combo)
    # Transform to regular combination space
    transformed = tuple(c + i for i, c in enumerate(combo))
    # Rank using combinatorial number system
    return _rank_regular_combination(transformed, n + r - 1)


def unrank_combination(index: int, n: int, r: int) -> tuple[int, ...]:
    """
    Convert index back to sorted berry indices.

    Unrank as regular combination from C(n+r-1, r), then reverse transform.
    """
    # Unrank as regular combination
    transformed = _unrank_regular_combination(index, n + r - 1, r)
    # Reverse transform: subtract position from each element
    return tuple(c - i for i, c in enumerate(transformed))


def _rank_regular_combination(combo: tuple[int, ...], n: int) -> int:
    """
    Rank a regular combination using combinatorial number system.

    For a sorted combination (c[0] < c[1] < ... < c[r-1]) from {0, 1, ..., n-1},
    the rank is: C(c[0], 1) + C(c[1], 2) + ... + C(c[r-1], r)
    """
    rank = 0
    for i, c in enumerate(combo):
        rank += comb(c, i + 1)
    return rank


def _unrank_regular_combination(index: int, n: int, r: int) -> tuple[int, ...]:
    """
    Unrank to a regular combination using combinatorial number system.

    Find the lexicographically smallest combination with the given rank.
    """
    result = []
    remaining = index

    for i in range(r, 0, -1):
        # Find largest c such that C(c, i) <= remaining
        c = i - 1  # Start from minimum possible value
        while c < n and comb(c + 1, i) <= remaining:
            c += 1
        result.append(c)
        remaining -= comb(c, i)

    return tuple(reversed(result))


if __name__ == "__main__":
    # Test the algorithms
    n, r = 33, 8
    total = count_combinations_with_replacement(n, r)
    print(f"Total combinations with replacement C({n}+{r}-1, {r}) = {total:,}")

    # Test round-trip for some indices
    test_indices = [0, 1, 100, 1000, 10000, total // 2, total - 1]
    print("\nRound-trip tests:")
    for idx in test_indices:
        combo = unrank_combination(idx, n, r)
        back = rank_combination(combo, n)
        status = "✓" if back == idx else "✗"
        print(f"  {status} index {idx:>10,} -> {combo} -> {back:>10,}")

    # Test a known combination
    print("\nSpecific combo test:")
    combo = (0, 0, 0, 0, 0, 0, 0, 0)  # All first berry
    idx = rank_combination(combo, n)
    back = unrank_combination(idx, n, r)
    print(f"  (0,0,0,0,0,0,0,0) -> index {idx} -> {back}")

    combo = (32, 32, 32, 32, 32, 32, 32, 32)  # All last berry
    idx = rank_combination(combo, n)
    back = unrank_combination(idx, n, r)
    print(f"  (32,32,32,32,32,32,32,32) -> index {idx} -> {back}")
