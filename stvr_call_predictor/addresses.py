"""Optional helpers for a new area: clean addresses and find neighbors. Needs usaddress-scourgify, shapely, pyproj."""
import json
import re
import pandas as pd


def address_key(address):
    """'102 e liberty street #604' -> '102 E LIBERTY ST'. Returns '' for intersections, blocks and unreadable text."""
    from scourgify import normalize_address_record
    from scourgify.exceptions import UnParseableAddressError
    text = ' '.join(str(address or '').upper().split())
    if not re.match(r'\d', text) or re.search(r'\s[/&@]\s|\sAND\s|\sAT\s|\b(?:BLK|BLOCK)\b', text): return ''
    try: return normalize_address_record(text).get('address_line_1') or ''
    except UnParseableAddressError: return ''


def neighbor_links(geojson, pins, pin_field='PIN', epsg=32617, min_edge_m=.1):
    """Homes sharing a property edge longer than min_edge_m. epsg: a meter-based projection for the area
    (32617 fits Savannah). Pass only home pins: leave out commercial parcels and hotels."""
    from pyproj import Transformer
    from shapely import make_valid
    from shapely.geometry import shape
    from shapely.ops import transform, unary_union
    from shapely.strtree import STRtree
    clean = lambda v: str(v).replace(' ', '').upper()
    pins, parts = {clean(p) for p in pins}, {}
    to_m = Transformer.from_crs(4326, epsg, always_xy=True).transform
    with open(geojson, encoding='utf-8-sig') as f: features = json.load(f)['features']
    for f in features:
        p = clean(f['properties'].get(pin_field))
        if p in pins and f['geometry']: parts.setdefault(p, []).append(make_valid(transform(to_m, shape(f['geometry']))))
    ids = sorted(parts); shapes = [unary_union(parts[p]) for p in ids]; out = []
    for a, b in zip(*STRtree(shapes).query(shapes, predicate='intersects')):
        if a < b and shapes[a].boundary.intersection(shapes[b].boundary).length > min_edge_m: out += [(ids[a], ids[b]), (ids[b], ids[a])]
    return pd.DataFrame(sorted(out), columns=['pin', 'neighbor_pin'])
