"""Read-only NESO carbon feed; historical actuals are estimates, not our meters."""
from datetime import datetime,timezone
import math


def utc(value):
    t=datetime.fromisoformat(value.replace('Z','+00:00'))
    if t.tzinfo is None:raise ValueError('Timezone is required')
    return t.astimezone(timezone.utc)


def normalize(payload,start,end):
    begin,finish=utc(start),utc(end)
    if finish<=begin:raise ValueError('Invalid requested interval')
    records=[];seen=set()
    for row in payload.get('data',[]):
        a,b=utc(row['from']),utc(row['to'])
        # The official range endpoint can include the settlement period ending at start.
        if b<=begin or a>=finish:continue
        if a<begin or b>finish or (b-a).total_seconds()!=1800:raise ValueError('Unaligned interval')
        value=row['intensity']['actual']
        if isinstance(value,bool) or not isinstance(value,(int,float)) or not math.isfinite(value) or value<0:
            raise ValueError('Missing/invalid actual carbon estimate; no forecast substitution')
        if a in seen:raise ValueError('Duplicate settlement interval')
        seen.add(a);records.append({'from':a.isoformat(),'to':b.isoformat(),'carbon_kg_per_kwh':value/1000,
                                  'quantity_status':'published estimate from metered generation'})
    records.sort(key=lambda r:r['from']);cursor=begin
    for row in records:
        if utc(row['from'])!=cursor:raise ValueError('Gap in source data')
        cursor=utc(row['to'])
    if cursor!=finish:raise ValueError('Incomplete source interval')
    return records
