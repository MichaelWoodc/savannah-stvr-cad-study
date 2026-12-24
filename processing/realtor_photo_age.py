"""Audit saved Realtor photo sets against the dates in each saved listing record."""
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
import json
import os
import re
import sqlite3
import time
import pandas as pd

IMAGE_EXTENSIONS = {'.jpg', '.jpeg', '.png', '.webp', '.avif', '.gif'}

def inspect_folder(root, folder, fallback_sold=''):
    result = dict(folder=folder, status='ok', error='', photo_count=0, files='[]', sale_date='',
                  listing_date='', listing_status='', listing_id='', property_id='', realtor_url='',
                  sale_date_source='', photo_evidence='', scraped_at='')
    try:
        relative = Path(folder.replace('\\', '/'))
        if relative.is_absolute() or '..' in relative.parts or not folder.strip():
            raise ValueError('Empty or unsafe relative folder path')
        path = root / relative
        with os.scandir(path) as entries:
            images = {e.name: e for e in entries if e.is_file() and Path(e.name).suffix.lower() in IMAGE_EXTENSIONS}
        metadata_path = path / 'property.json'
        metadata = json.loads(metadata_path.read_text(encoding='utf-8-sig')) if metadata_path.is_file() else {}
        manifest = path / 'photos.json'
        files = []
        if manifest.is_file():
            entries = json.loads(manifest.read_text(encoding='utf-8-sig'))
            if not isinstance(entries, list): raise ValueError('photos.json is not a list')
            for item in entries:
                if not isinstance(item, dict) or item.get('status') != 'downloaded': continue
                name = item.get('file') or ''
                if Path(name).name != name or name not in images: continue
                if item.get('image_kind') not in (None, '', 'listing_photo'): continue
                if images[name].stat().st_size > 0: files.append(name)
            result['photo_evidence'] = 'downloaded listing-photo manifest entries with existing nonempty files'
        else:
            for name, entry in images.items():
                if re.fullmatch(r'photo_\d+\.(?:jpe?g|png|webp|avif|gif)', name, re.I) and entry.stat().st_size > 0:
                    files.append(name)
            result['photo_evidence'] = 'photo-numbered image files; no manifest'
        files = sorted(set(files))
        result.update(photo_count=len(files), files=json.dumps(files, ensure_ascii=False),
                      sale_date=str(metadata.get('last_sold_date') or fallback_sold or ''),
                      sale_date_source='property.json' if metadata.get('last_sold_date') else ('details index' if fallback_sold else ''),
                      listing_date=str(metadata.get('list_date') or ''), listing_status=str(metadata.get('status') or ''),
                      listing_id=str(metadata.get('listing_id') or ''), property_id=str(metadata.get('property_id') or ''),
                      realtor_url=str(metadata.get('href') or ''))
    except Exception as exc:
        result.update(status='error', error=f'{type(exc).__name__}: {exc}')
    return result

def scan(root, output, workers=16, resume=True, refresh=False, area_dir=None):
    """Scan only folders matched to parcels inside the saved 500 m circle."""
    root, output = Path(root), Path(output)
    area_dir = Path(area_dir) if area_dir else Path(__file__).resolve().parents[1] / 'outputs' / 'savannah_parcel_density_500m'
    parcels = pd.read_csv(area_dir / 'parcels_within_500m.csv', dtype=str, keep_default_na=False)
    coverage = pd.read_csv(area_dir / 'realtor_photo_coverage_by_parcel.csv', dtype=str, keep_default_na=False)
    address_folders = pd.read_csv(area_dir / 'realtor_exact_address_folder_evidence.csv', dtype=str, keep_default_na=False)
    normalize = lambda x: x.str.upper().str.replace(r'[^A-Z0-9]', '', regex=True)
    parcels['parcel_key'] = normalize(parcels.pin)
    coverage['parcel_key'] = normalize(coverage.pin)
    area_pins = set(parcels.parcel_key)
    index = root / 'realtor_property_details.csv'
    if not index.is_file(): raise FileNotFoundError(index)
    output.mkdir(parents=True, exist_ok=True)
    columns = ['pin','address','realtor_url','last_sold_date','folder','scraped_at','indexed_at']
    df = pd.read_csv(index, usecols=columns, dtype=str, keep_default_na=False)
    df = df[normalize(df.pin).isin(area_pins) & df.folder.str.strip().ne('')].copy()
    df['match_method'] = 'PIN index'
    # Include photo folders matched by a unique exact parcel address as well as PIN matches.
    area_addresses = coverage[coverage.parcel_key.isin(area_pins)][['parcel_key','pin','address','normalized_address']]
    address_folders['global_parcel_count'] = pd.to_numeric(address_folders.global_parcel_count, errors='coerce')
    unique_addresses = address_folders[address_folders.global_parcel_count.eq(1)]
    address_matches = unique_addresses.merge(area_addresses, left_on='norm_address', right_on='normalized_address', how='inner')
    additions = []
    for row in address_matches.itertuples(index=False):
        try:
            rel = str(Path(row.folder).relative_to(root))
        except ValueError:
            continue
        additions.append({'pin':row.pin, 'address':row.address, 'realtor_url':'', 'last_sold_date':'',
                          'folder':rel, 'scraped_at':'', 'indexed_at':'', 'match_method':'unique exact address'})
    if additions: df = pd.concat([df, pd.DataFrame(additions)], ignore_index=True)
    df['norm_folder'] = df.folder.str.replace('\\', '/', regex=False).str.casefold()
    df = df.sort_values(['norm_folder', 'indexed_at'], ascending=[True, False]).drop_duplicates('norm_folder')
    df['sold_sort'] = pd.to_datetime(df.last_sold_date, errors='coerce')
    df = df.sort_values('sold_sort', na_position='last')
    db = sqlite3.connect(output / 'scan_cache.sqlite3')
    db.execute('CREATE TABLE IF NOT EXISTS scans (folder TEXT PRIMARY KEY, payload TEXT NOT NULL, scan_time REAL NOT NULL)')
    if refresh or not resume: db.execute('DELETE FROM scans'); db.commit()
    cached = {folder for folder, payload in db.execute('SELECT folder,payload FROM scans')
              if json.loads(payload).get('status') == 'ok'} if resume else set()
    jobs = [r for r in df.itertuples(index=False) if r.norm_folder not in cached]
    print(f'{len(parcels):,} parcels in the 500 m circle; {len(df):,} matched folders; {len(cached):,} cached; {len(jobs):,} to scan.', flush=True)
    start=time.perf_counter()
    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures={pool.submit(inspect_folder, root, r.folder, r.last_sold_date):r for r in jobs}
        for n, future in enumerate(as_completed(futures), 1):
            row=futures[future]; result=future.result()
            result.update(index_pin=row.pin, index_address=row.address, index_url=row.realtor_url, match_method=row.match_method,
                          indexed_sale_date=row.last_sold_date, scraped_at=row.scraped_at, index_updated_at=row.indexed_at)
            db.execute('INSERT OR REPLACE INTO scans VALUES (?,?,?)', (row.norm_folder,json.dumps(result),time.time()))
            if n%100==0: db.commit()
            if n%1000==0: print(f'{n:,}/{len(jobs):,} folders scanned in {time.perf_counter()-start:.0f}s',flush=True)
    db.commit()
    lookup={r[0]:json.loads(r[1]) for r in db.execute('SELECT folder,payload FROM scans')}
    db.close()
    results=pd.DataFrame([lookup[k] for k in df.norm_folder if k in lookup])
    results.to_csv(output/'listing_photo_date_audit.csv',index=False)
    return results

if __name__ == '__main__':
    import argparse
    parser=argparse.ArgumentParser()
    parser.add_argument('--root',default=r'S:\realtor_scraper_output')
    parser.add_argument('--output',default='outputs/realtor_photo_age')
    parser.add_argument('--workers',type=int,default=16)
    parser.add_argument('--refresh',action='store_true')
    args=parser.parse_args()
    results=scan(args.root,args.output,args.workers,refresh=args.refresh)
    print(f"Complete: {len(results):,} folder records; {(results.status=='error').sum():,} errors.",flush=True)
