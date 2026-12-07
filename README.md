# py-time-bucket-histogram

Groups integer-second timestamps into fixed-size, epoch-aligned buckets and
reports the count in each bucket, materialising the empty buckets in between.

```python
from py_time_bucket_histogram import Histogram

h = Histogram(width=60)          # one-minute buckets
h.add(0)                         # an event at t=0
h.add(125)                       # an event at t=125
h.add(130, count=4)              # four events at t=130

for bucket in h.buckets():
    print(bucket.start, bucket.end, bucket.count)
# 0 60 1
# 60 120 0
# 120 180 5

h.total()                        # 6
h.counts()                       # [1, 0, 5]
```

## Why this exists

Counting events per time window sounds trivial until you need the *empty*
windows. A plain `collections.Counter` keyed by bucket start drops them, and a
plot of the result silently compresses gaps. This library keeps the sparse
counts internally but expands them into a contiguous run of buckets from the
first occupied bucket to the last, so a downstream chart sees the zeros.

The trade-off: buckets are aligned to the Unix epoch (`floor(t / width) *
width`) rather than to the first event. That makes two histograms with the same
width always agree on where boundaries fall, which is what you want when
merging or comparing them. The cost is that the first bucket may start before
your first event.

## Edge cases worth knowing

- Timestamps are **integer seconds**. Floats are rejected, because rounding
  drift at bucket boundaries is not worth debugging later.
- Negative timestamps (pre-1970) are supported and use floor division, so
  `-1` with width `60` lands in `[-60, 0)`, not `[0, 60)`.
- Buckets are half-open: `[start, end)`. An event exactly on a boundary belongs
  to the bucket that starts there.
- Leading and trailing empty buckets are not materialised. A single event
  produces exactly one bucket.
- `merge` requires both histograms to have the same width and returns a new
  histogram; it does not mutate either input.

## API

- `Histogram(width)` — `width` is a positive `int` in seconds.
- `Histogram.add(timestamp, count=1)` — record `count` events at `timestamp`.
  `count` must be a non-negative `int`; `0` is a no-op.
- `Histogram.add_many(timestamps)` — one event per timestamp.
- `Histogram.buckets()` — list of `Bucket` from the first occupied bucket to
  the last, empty ones included.
- `Histogram.counts()` — the same as `[b.count for b in h.buckets()]`.
- `Histogram.total()` — sum of all counts.
- `Histogram.merge(other)` — new `Histogram` combining both.
- `len(h)` — number of distinct non-empty buckets.
- `Bucket(start, end, count)` — frozen dataclass with `.width` and `in`
  support for the half-open interval.

## Performance

The window keeps a bounded buffer, so `push` is constant time and memory does not
grow with the length of the stream. `peak` and `trough` are linear in the window
size, which is the trade that keeps `push` cheap.

## Design notes

The window stores values eagerly rather than keeping running aggregates. Running
sums drift with floating point over long streams, and recomputing from a small
buffer is cheap enough that the drift is not worth the speed.

