"""Core implementation for grouping timestamped events into fixed-size
chronological buckets.

Design decisions
----------------
Timestamps are handled as integer seconds since the Unix epoch. Floating point
seconds invite rounding drift and make bucket boundaries ambiguous; integer
seconds keep the arithmetic exact and reproducible. Callers that hold a
``datetime`` can call ``.timestamp()`` and round it themselves.

Buckets are aligned to the epoch: a bucket of width ``w`` starts at
``floor(t / w) * w``. This means buckets never depend on the first event seen,
so two histograms with the same width always agree on where boundaries fall.
Empty buckets between the first and last occupied bucket are materialised as
zero-count rows; that is the whole point of a histogram over time. Leading and
trailing empty buckets are not materialised, so a single event yields exactly
one bucket.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Iterable, Iterator, List, Sequence, Tuple

__all__ = ["Bucket", "Histogram"]


@dataclass(frozen=True)
class Bucket:
    """A half-open time interval ``[start, start + width)`` and its event count.

    ``start`` is inclusive and ``end`` is exclusive, which is what makes
    ``floor(t / width) * width`` a total function: every integer second lands in
exactly one bucket.
    """

    start: int
    end: int
    count: int

    @property
    def width(self) -> int:
        """Width of the bucket in seconds."""
        return self.end - self.start

    def __contains__(self, timestamp: int) -> bool:
        return self.start <= timestamp < self.end


class Histogram:
    """Accumulates integer-second timestamps into fixed-width buckets.

    Parameters
    ----------
    width:
        Bucket width in seconds. Must be a positive integer.
    """

    __slots__ = ("_width", "_counts")

    def __init__(self, width: int) -> None:
        if isinstance(width, bool) or not isinstance(width, int):
            raise TypeError("width must be an int")
        if width <= 0:
            raise ValueError("width must be positive")
        self._width = width
        # Sparse storage keyed by bucket start. Dense storage would need a
        # lower bound up front, which we do not have until the first event.
        self._counts: dict[int, int] = {}

    @property
    def width(self) -> int:
        """Bucket width in seconds."""
        return self._width

    def _bucket_start(self, timestamp: int) -> int:
        """Epoch-aligned bucket start for ``timestamp``.

        ``//`` is floor division, so negative timestamps (pre-1970) map to the
        bucket that contains them rather than the one after.
        """
        return (timestamp // self._width) * self._width

    def add(self, timestamp: int, count: int = 1) -> None:
        """Record ``count`` occurrences of ``timestamp``.

        ``count`` must be a non-negative integer. Zero is accepted and is a
        no-op, which lets callers pass a computed weight without a branch.
        """
        if isinstance(timestamp, bool) or not isinstance(timestamp, int):
            raise TypeError("timestamp must be an int")
        if isinstance(count, bool) or not isinstance(count, int):
            raise TypeError("count must be an int")
        if count < 0:
            raise ValueError("count must be non-negative")
        if count == 0:
            return
        start = self._bucket_start(timestamp)
        self._counts[start] = self._counts.get(start, 0) + count

    def add_many(self, timestamps: Iterable[int]) -> None:
        """Record one occurrence for each timestamp in ``timestamps``."""
        for ts in timestamps:
            self.add(ts)

    def total(self) -> int:
        """Sum of all counts recorded so far."""
        return sum(self._counts.values())

    def __len__(self) -> int:
        """Number of distinct non-empty buckets."""
        return len(self._counts)

    def buckets(self) -> List[Bucket]:
        """Return buckets from the first occupied bucket to the last.

        Empty buckets in between are included with ``count == 0``. The list is
        sorted by ``start`` and is empty when no events were added.
        """
        if not self._counts:
            return []
        first = min(self._counts)
        last = max(self._counts)
        width = self._width
        result: List[Bucket] = []
        start = first
        while start <= last:
            result.append(Bucket(start, start + width, self._counts.get(start, 0)))
            start += width
        return result

    def __iter__(self) -> Iterator[Bucket]:
        return iter(self.buckets())

    def counts(self) -> List[int]:
        """Counts in bucket order, including zeros for empty buckets."""
        return [b.count for b in self.buckets()]

    def merge(self, other: "Histogram") -> "Histogram":
        """Return a new histogram combining ``self`` and ``other``.

        Both histograms must have the same width; otherwise the bucket grids
        are incompatible and merging would silently produce the wrong answer.
        """
        if not isinstance(other, Histogram):
            raise TypeError("other must be a Histogram")
        if other.width != self.width:
            raise ValueError("cannot merge histograms with different widths")
        merged = Histogram(self.width)
        for start, count in self._counts.items():
            merged._counts[start] = merged._counts.get(start, 0) + count
        for start, count in other._counts.items():
            merged._counts[start] = merged._counts.get(start, 0) + count
        return merged

    def __repr__(self) -> str:
        return f"Histogram(width={self._width}, buckets={len(self._counts)})"

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, Histogram):
            return NotImplemented
        return self._width == other._width and self._counts == other._counts

    def __hash__(self) -> int:
        return hash((self._width, tuple(sorted(self._counts.items()))))
