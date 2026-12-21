import unittest
from collectors.maintenance.policy import classify, DAY
from collectors.maintenance.summary import summarize, METRICS

class Tests(unittest.TestCase):
    def row(self, days, kind=0, window=1):
        return dict(active_since=0, active_till=days*DAY, timeperiods=[dict(timeperiod_type=kind, period=window*DAY)])
    def test_limits(self):
        for days, expected in [(7,'standard'),(8,'exception'),(30,'exception'),(31,'extended')]:
            self.assertEqual(classify(self.row(days))['policy'], expected)
    def test_recurring(self):
        self.assertEqual(classify(self.row(365,3))['policy'],'recurring')
        self.assertFalse(classify(self.row(365,3))['review_required'])
        self.assertTrue(classify(self.row(365,3,8))['review_required'])
    def test_unknown(self):
        self.assertTrue(classify({})['review_required'])
    def test_summary(self):
        s=summarize([], [self.row(7),self.row(30),self.row(365,3)], DAY)
        self.assertEqual(set(s),set(METRICS))
        self.assertEqual(s['standard_configurations'],1)
        self.assertEqual(s['exception_configurations'],1)
        self.assertEqual(s['recurring_configurations'],1)
        self.assertEqual(s['expiring_next_7_days'],1)
    def test_expired(self):
        s=summarize([], [self.row(7),self.row(14)],14*DAY)
        self.assertEqual(s['expired_last_7_days'],1)

if __name__ == '__main__': unittest.main()
