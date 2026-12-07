import unittest
from datetime import datetime

from promo_period_config import is_active


class PromoPeriodTest(unittest.TestCase):
    def test_active_at_start(self):
        self.assertTrue(is_active(datetime(2026, 2, 1, 0, 0)))

    def test_inactive_before_start(self):
        self.assertFalse(is_active(datetime(2026, 1, 31, 23, 59)))

    def test_active_at_end(self):
        self.assertTrue(is_active(datetime(2026, 2, 14, 23, 59)))

    def test_inactive_after_end(self):
        self.assertFalse(is_active(datetime(2026, 2, 15, 0, 0)))


if __name__ == "__main__":
    unittest.main()
