import unittest

from sunbar import rounds as R


class Rounds(unittest.TestCase):
    def test_close_and_reveal_order(self):
        r = R.Round(1800 * 1000000)
        self.assertLess(r.close, r.reveal)
        self.assertEqual(r.reveal - r.close, 300)

    def test_boundary_must_be_a_half_hour(self):
        with self.assertRaises(ValueError):
            R.Round(1800 * 1000000 + 1)

    def test_next_open_skips_a_closed_round(self):
        b = 1800 * 1000000
        self.assertEqual(R.next_open(b - 901).boundary, b)
        self.assertEqual(R.next_open(b - 900).boundary, b + 1800)

    def test_reveal_round_opens_at_or_after_reveal_time(self):
        r = R.Round(1800 * 1000000)
        self.assertGreaterEqual(R.drand_time(r.reveal_round), r.reveal)
        self.assertLess(R.drand_time(r.reveal_round) - r.reveal, R.DRAND_SECONDS)


if __name__ == "__main__":
    unittest.main()
