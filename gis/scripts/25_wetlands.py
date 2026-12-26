"""USFWS National Wetlands Inventory polygons in the stretch."""
from common import *
SVC = 'https://fwspublicservices.wim.usgs.gov/wetlandsmapservice/rest/services/Wetlands/MapServer/0'
f = arcgis_features(SVC, bounds=STRETCH, page=500)
save_geojson('nwi_stretch.geojson', f)
import collections; print('  by type', collections.Counter(next((v for k, v in q['properties'].items() if k.split('.')[-1].upper() == 'WETLAND_TYPE'), '?') for q in f).most_common())
record('wetlands', title='National Wetlands Inventory', source=SVC, date='current service', resolution='1:24,000 or better', license='Public domain (U.S. Fish and Wildlife Service)')
