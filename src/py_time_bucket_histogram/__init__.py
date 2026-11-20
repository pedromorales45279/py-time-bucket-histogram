"""Time Bucket Histogram: group timestamped events into fixed-size chronological buckets.

Public API:
    Histogram
    Bucket
"""

from .core import Bucket, Histogram

__all__ = ["Bucket", "Histogram"]
