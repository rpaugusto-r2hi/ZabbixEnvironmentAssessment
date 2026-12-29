import unittest
from collectors.maintenance.policy import classify, DAY

class PolicyTest(unittest.TestCase):
    def test_boundaries(self):
        for seconds, expected in [(7*DAY,'standard'),(7*DAY+1,'exception'),(31*DAY,'exception'),(31*DAY+1,'permanent')]:
            for kind in (0,2,3,4):
                row=dict(active_since=1,active_till=1+seconds,timeperiods=[dict(timeperiod_type=kind,period=60)])
                result=classify(row)
                self.assertEqual(result['policy'],expected)
                self.assertEqual(result['is_recurring'],kind!=0)
