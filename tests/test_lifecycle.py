import unittest
import numpy as np
from gridwater.lifecycle import Reservation,footprint,causal_day_forecast,select
from gridwater.carbon_feed import normalize


class LifecycleTests(unittest.TestCase):
    def test_lower_intensity_can_increase_absolute_carbon(self):
        ci=[.6,.6,.5,.5]
        base=footprint(Reservation(0,0,1,1,.5),ci,pue=1,wue=1,indirect=0)
        later=footprint(Reservation(0,1,2,1,.5),ci,pue=1,wue=1,indirect=0)
        self.assertAlmostEqual(base['carbon_kg'],.6)
        self.assertAlmostEqual(later['carbon_kg'],.8)
        self.assertGreater(later['energy_kwh'],base['energy_kwh'])
        self.assertGreater(later['water_l'],base['water_l'])

    def test_partial_interval_units_and_water(self):
        r=footprint(Reservation(0,.25,.75,2,1),[.1,.3],pue=1.2,wue=.5,indirect=2)
        self.assertAlmostEqual(r['it_energy_kwh'],1.25)
        self.assertAlmostEqual(r['energy_kwh'],1.5)
        self.assertAlmostEqual(r['carbon_kg'],.27)
        self.assertAlmostEqual(r['direct_water_l'],.625)
        self.assertAlmostEqual(r['indirect_water_l'],3)

    def test_forecast_cannot_read_future(self):
        a=np.arange(96)/100;f=causal_day_forecast(a,24)
        a[48:]=1000
        np.testing.assert_array_equal(f,causal_day_forecast(a,24))

    def test_source_gap_missing_duplicate_fail_closed(self):
        rows=[{'from':'2024-01-01T00:00Z','to':'2024-01-01T00:30Z','intensity':{'actual':100}}]
        self.assertEqual(normalize({'data':rows},rows[0]['from'],rows[0]['to'])[0]['carbon_kg_per_kwh'],.1)
        with self.assertRaises(ValueError):normalize({'data':rows},rows[0]['from'],'2024-01-01T01:00Z')
        with self.assertRaises(ValueError):normalize({'data':rows*2},rows[0]['from'],rows[0]['to'])
        rows[0]['intensity']['actual']=None
        with self.assertRaises(ValueError):normalize({'data':rows},rows[0]['from'],rows[0]['to'])

    def test_joint_budget_selects_equal_work_within_limits(self):
        cfg={'nominal_training_hours':1.,'maximum_delay_hours':2.,'delay_step_hours':.5,
             'deadline_hours':4.,'pue':1.1,'consumptive_wue_l_per_it_kwh':1.15,
             'indirect_consumption_l_per_facility_kwh':.7}
        profiles=[{'power_limit':250,'average_power':200.,'slowdown':1.},
                  {'power_limit':125,'average_power':100.,'slowdown':1.5}]
        forecast=np.full(96,.4)
        _,reference=select('immediate-nominal',24,forecast,profiles,.1,cfg)
        chosen,outcome=select('joint-budget-capped',24,forecast,profiles,.1,cfg)
        self.assertEqual(chosen.mode,'125W');self.assertEqual(chosen.start_h,24)
        self.assertEqual(chosen.end_h,25.5)
        for key in ['energy_kwh','water_l','carbon_kg']:self.assertLess(outcome[key],reference[key])

    def test_invalid_input(self):
        with self.assertRaises(ValueError):footprint(Reservation(0,0,1,1,0),[float('nan')]*2)
        with self.assertRaises(ValueError):Reservation(1,0,2,1,0)

if __name__=='__main__':unittest.main()
