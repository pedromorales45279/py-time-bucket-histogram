import unittest

from py_time_bucket_histogram import Bucket, Histogram


class BucketTests(unittest.TestCase):
    def test_width_is_end_minus_start(self):
        self.assertEqual(Bucket(10, 20, 3).width, 10)

    def test_membership_is_half_open(self):
        b = Bucket(0, 10, 0)
        self.assertIn(0, b)
        self.assertIn(9, b)
        self.assertNotIn(10, b)
        self.assertNotIn(-1, b)


class HistogramConstructionTests(unittest.TestCase):
    def test_rejects_non_int_width(self):
        with self.assertRaises(TypeError):
            Histogram(1.5)  # type: ignore[arg-type]

    def test_rejects_bool_width(self):
        with self.assertRaises(TypeError):
            Histogram(True)

    def test_rejects_zero_and_negative_width(self):
        with self.assertRaises(ValueError):
            Histogram(0)
        with self.assertRaises(ValueError):
            Histogram(-5)

    def test_empty_histogram_has_no_buckets(self):
        h = Histogram(60)
        self.assertEqual(h.buckets(), [])
        self.assertEqual(h.counts(), [])
        self.assertEqual(h.total(), 0)
        self.assertEqual(len(h), 0)


class AddTests(unittest.TestCase):
    def test_single_event_yields_one_bucket(self):
        h = Histogram(60)
        h.add(125)  # bucket [120, 180)
        self.assertEqual(h.buckets(), [Bucket(120, 180, 1)])
        self.assertEqual(h.total(), 1)

    def test_events_in_same_bucket_accumulate(self):
        h = Histogram(60)
        h.add(120)
        h.add(179)
        h.add(120)
        self.assertEqual(h.buckets(), [Bucket(120, 180, 3)])
        self.assertEqual(len(h), 1)

    def test_boundary_belongs_to_next_bucket(self):
        h = Histogram(60)
        h.add(119)
        h.add(120)
        self.assertEqual(
            h.buckets(),
            [Bucket(60, 120, 1), Bucket(120, 180, 1)],
        )

    def test_count_argument_weights_the_event(self):
        h = Histogram(60)
        h.add(125, count=7)
        self.assertEqual(h.buckets(), [Bucket(120, 180, 7)])

    def test_zero_count_is_a_noop(self):
        h = Histogram(60)
        h.add(125, count=0)
        self.assertEqual(h.buckets(), [])
        self.assertEqual(h.total(), 0)

    def test_negative_count_rejected(self):
        h = Histogram(60)
        with self.assertRaises(ValueError):
            h.add(125, count=-1)

    def test_bool_timestamp_rejected(self):
        h = Histogram(60)
        with self.assertRaises(TypeError):
            h.add(True)  # type: ignore[arg-type]

    def test_non_int_timestamp_rejected(self):
        h = Histogram(60)
        with self.assertRaises(TypeError):
            h.add(1.5)  # type: ignore[arg-type]

    def test_negative_timestamps_use_floor_division(self):
        h = Histogram(60)
        h.add(-1)
        # -1 // 60 == -1, so the bucket is [-60, 0).
        self.assertEqual(h.buckets(), [Bucket(-60, 0, 1)])

    def test_add_many(self):
        h = Histogram(10)
        h.add_many([0, 5, 10, 15, 15])
        self.assertEqual(h.counts(), [2, 3])
        self.assertEqual(h.total(), 5)


class GapTests(unittest.TestCase):
    def test_empty_buckets_between_events_are_materialised(self):
        h = Histogram(10)
        h.add(0)
        h.add(35)
        self.assertEqual(
            h.buckets(),
            [
                Bucket(0, 10, 1),
                Bucket(10, 20, 0),
                Bucket(20, 30, 0),
                Bucket(30, 40, 1),
            ],
        )
        self.assertEqual(h.counts(), [1, 0, 0, 1])

    def test_leading_and_trailing_buckets_are_not_materialised(self):
        h = Histogram(10)
        h.add(25)
        h.add(26)
        self.assertEqual(h.buckets(), [Bucket(20, 30, 2)])


class MergeTests(unittest.TestCase):
    def test_merge_combines_counts(self):
        a = Histogram(10)
        a.add(5)
        b = Histogram(10)
        b.add(5)
        b.add(15)
        merged = a.merge(b)
        self.assertEqual(merged.counts(), [2, 1])
        self.assertEqual(merged.total(), 3)
        # Originals are untouched.
        self.assertEqual(a.total(), 1)
        self.assertEqual(b.total(), 2)

    def test_merge_rejects_different_widths(self):
        a = Histogram(10)
        b = Histogram(20)
        with self.assertRaises(ValueError):
            a.merge(b)

    def test_merge_rejects_non_histogram(self):
        a = Histogram(10)
        with self.assertRaises(TypeError):
            a.merge(object())  # type: ignore[arg-type]


class EqualityTests(unittest.TestCase):
    def test_equal_histograms(self):
        a = Histogram(10)
        a.add(1)
        a.add(11)
        b = Histogram(10)
        b.add(1)
        b.add(11)
        self.assertEqual(a, b)
        self.assertEqual(hash(a), hash(b))

    def test_different_widths_are_not_equal(self):
        self.assertNotEqual(Histogram(10), Histogram(20))

    def test_histogram_not_equal_to_other_type(self):
        self.assertNotEqual(Histogram(10), "10")


class IterationTests(unittest.TestCase):
    def test_iteration_matches_buckets(self):
        h = Histogram(10)
        h.add(0)
        h.add(35)
        self.assertEqual(list(h), h.buckets())


if __name__ == "__main__":
    unittest.main()
