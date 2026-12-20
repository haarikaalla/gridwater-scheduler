import unittest
from types import SimpleNamespace
from gridwater.waterwise_approx import apply_objective

class WaterWiseApproxTests(unittest.TestCase):
    def test_normalizes_per_job_and_retains_physical_components(self):
        sites=[SimpleNamespace(scarcity=0),SimpleNamespace(scarcity=1)]
        def c(job,region,co,wa):
            return SimpleNamespace(job=SimpleNamespace(id=job),region=region,cost=0,
                                   components={'carbon_kg':co,'water_l':wa})
        cs=[c('a',0,2,4),c('a',1,4,2),c('b',0,0,0)]
        apply_objective(cs,sites)
        self.assertEqual(cs[0].cost,.75);self.assertEqual(cs[1].cost,1)
        self.assertEqual(cs[2].cost,0);self.assertEqual(cs[1].components['water_l'],2)

if __name__=='__main__':unittest.main()
