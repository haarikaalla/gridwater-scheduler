import unittest
from gridwater.measurement import integrate_power

class MeasurementTests(unittest.TestCase):
    def test_units_and_scope(self):
        r=integrate_power([{'elapsed_seconds':0,'power_w':100},{'elapsed_seconds':3600,'power_w':100}],3600)
        self.assertAlmostEqual(r['device_energy_kwh'],.1)
        self.assertIsNone(r['direct_water_l']);self.assertIsNone(r['facility_energy_kwh'])
    def test_reject_missing_span_negative_and_reversed(self):
        for samples in [[{'elapsed_seconds':0,'power_w':100}],
          [{'elapsed_seconds':0,'power_w':100},{'elapsed_seconds':10,'power_w':100}],
          [{'elapsed_seconds':1,'power_w':100},{'elapsed_seconds':0,'power_w':100}],
          [{'elapsed_seconds':0,'power_w':-1},{'elapsed_seconds':1,'power_w':100}]]:
            with self.assertRaises(ValueError):integrate_power(samples,2)

if __name__=='__main__':unittest.main()
