"""Watershed boundary (WBD), streams and water bodies (3DHP, with NHD area polygons)."""
from concurrent.futures import ThreadPoolExecutor
from common import *
H = 'https://hydro.nationalmap.gov/arcgis/rest/services'
jobs = {
 'wbd_huc10.geojson': lambda: arcgis_features(f'{H}/wbd/MapServer/5', f"huc10='{AREA['huc10']}'"),
 'wbd_huc12.geojson': lambda: arcgis_features(f'{H}/wbd/MapServer/6', f"huc12 LIKE '{AREA['huc10']}%'"),
 'hydro_flowlines_stretch.geojson': lambda: arcgis_features(f'{H}/3DHP_all/MapServer/50', bounds=STRETCH),
 'hydro_waterbodies_stretch.geojson': lambda: arcgis_features(f'{H}/3DHP_all/MapServer/60', bounds=STRETCH),
 'nhd_area_stretch.geojson': lambda: arcgis_features(f'{H}/nhd/MapServer/9', bounds=STRETCH),
 'nhd_flowlines_stretch.geojson': lambda: arcgis_features(f'{H}/nhd/MapServer/6', bounds=STRETCH),
}
with ThreadPoolExecutor(6) as ex:
    fut = {k: ex.submit(f) for k, f in jobs.items()}
    for k, f in fut.items(): save_geojson(k, f.result())
record('watershed_boundary', title='Watershed Boundary Dataset', source=f'{H}/wbd/MapServer', date='current service', resolution='1:24,000', license='Public domain (U.S. Government)')
record('streams', title='3D Hydrography Program and National Hydrography Dataset', source=f'{H}/3DHP_all/MapServer', date='current service', resolution='1:24,000 or better', license='Public domain (U.S. Government)')
