"""Validation and numerical integration for device-power observations.

Integration produces a device-only energy estimate. It never labels cooling,
water or whole-facility energy as measured from GPU samples.
"""
import math


def integrate_power(samples,max_gap_seconds):
    if len(samples)<2 or not math.isfinite(max_gap_seconds) or max_gap_seconds<=0:
        raise ValueError('Need two samples and a positive maximum gap')
    joules=0.
    for i,row in enumerate(samples):
        if not all(math.isfinite(float(row[k])) for k in ['elapsed_seconds','power_w']) or row['power_w']<0:
            raise ValueError('Invalid power sample')
        if i:
            prev=samples[i-1];dt=row['elapsed_seconds']-prev['elapsed_seconds']
            if not 0<dt<=max_gap_seconds:raise ValueError('Nonmonotonic timestamps or excessive measurement gap')
            joules+=dt*(prev['power_w']+row['power_w'])/2
    return {'device_energy_kwh':joules/3_600_000,'observed_seconds':samples[-1]['elapsed_seconds']-samples[0]['elapsed_seconds'],
            'quantity_status':'derived by trapezoidal integration of measured device power',
            'scope':'selected device only; excludes host, cooling and network',
            'facility_energy_kwh':None,'direct_water_l':None,'indirect_water_l':None}
