"""Where do the USGS gages sit along Fish Creek? Two measures: distance along the mapped channel, and the published river mile table."""
from common import *
import numpy as np
from pyproj import Transformer
T = Transformer.from_crs(4269, CRS, always_xy=True); X, Y, S, RM = np.load(WORK / 'mainstem.npy').T; out = {}
for k, v in json.loads((RAW / 'gages.json').read_text()).items():
    e, n = T.transform(*v['lonlat']); d = np.hypot(X - e, Y - n); i = int(d.argmin()); off = float(d[i])
    out[k] = dict(name=v['name'], channel_miles_from_mouth=round(float(S[-1] - S[i]) / 1609.344, 2), published_river_mile=round(float(RM[i]), 2), metres_from_creek=round(off), on_main_creek=off < 200, drainage_sqmi=v['drainage_sqmi'], daily_flow=[v.get('first'), v.get('last')]); print(k, out[k])
(WORK / 'gage_miles.json').write_text(json.dumps(out, indent=1))
