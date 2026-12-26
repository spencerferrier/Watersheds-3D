"""USGS stream gages: site records and daily flow."""
from common import *
A = 'https://api.waterdata.usgs.gov/ogcapi/v0/collections'
out = {}
for n in ('04177720', '04177800', '04177810', '04177820'):
    f = get(f'{A}/monitoring-locations/items/USGS-{n}', {'f': 'json'}).json(); p = f['properties']
    ts = get(f'{A}/time-series-metadata/items', {'monitoring_location_id': f'USGS-{n}', 'f': 'json', 'limit': 100}).json()['features']
    out[n] = dict(name=p['monitoring_location_name'], lonlat=f['geometry']['coordinates'], drainage_sqmi=p['drainage_area'], accuracy=p['horizontal_positional_accuracy'], method=p['horizontal_position_method_name'],
                  series=[{k: t['properties'].get(k) for k in ('parameter_code', 'parameter_name', 'computation_identifier', 'begin', 'end')} for t in ts])
    rows, url, q = [], f'{A}/daily/items', {'monitoring_location_id': f'USGS-{n}', 'parameter_code': '00060', 'statistic_id': '00003', 'f': 'json', 'limit': 10000, 'properties': 'time,value', 'skipGeometry': 'true'}
    while url:
        j = get(url, q).json(); rows += [(x['properties']['time'], float(x['properties']['value'])) for x in j['features'] if x['properties']['value'] is not None]
        url = next((l['href'] for l in j.get('links', []) if l['rel'] == 'next'), None); q = None
    rows.sort(); out[n]['daily_n'] = len(rows)
    if rows: out[n].update(first=rows[0][0], last=rows[-1][0]); (RAW / f'flow_{n}.json').write_text(json.dumps(rows))
    print(n, out[n]['name'], out[n]['drainage_sqmi'], len(rows), out[n].get('first'), out[n].get('last'))
(RAW / 'gages.json').write_text(json.dumps(out, indent=1))
record('streamflow', title='USGS stream gages', source=A, date='1970 to present, by site', resolution='daily mean', license='Public domain (U.S. Government)')
