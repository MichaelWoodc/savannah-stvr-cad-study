"""Add City of Savannah listings matched by December license text or confirmed photo match.

Reads processed_data/listing_matches/added_matches.csv (built once from the capture drives, read only)
and the cached listing text. Safe to run again: earlier additions are replaced, never duplicated.
Finishes by running apply_listing_match_audit, which refreshes data.js.
"""
from pathlib import Path
from datetime import datetime,timezone
import hashlib,json,re
import pandas as pd
from processing.listing_features import flags
from processing.apply_listing_match_audit import run as apply_audit

ROOT=Path(__file__).resolve().parents[1]
BASIS={'license':'december_text_license_validated','photo':'confirmed_photo_match'}

def header(text,label):
    m=re.search(r'^'+re.escape(label)+r':[ \t]*(.*)$',text,re.M);return m[1].strip() if m else ''

def run():
    d=ROOT/'processed_data/listing_matches'
    add=pd.read_csv(d/'added_matches.csv',dtype=str).fillna('')
    assert add.listing_id.is_unique and set(add.basis)<=set(BASIS)
    lic=pd.read_csv(ROOT/'processed_data/licenses/licenses_normalized.csv',dtype=str).fillna('')
    by_pin=dict(tuple(lic.groupby('source_apn_key')));by_permit=dict(tuple(lic.groupby('Permit Number')))
    audit=pd.read_csv(d/'source_match_audit.csv',dtype=str).fillna('')
    screen=pd.read_csv(ROOT/'listing_screen_all.csv',dtype=str).fillna('')
    inv_path=ROOT/'processed_data/listing_details/current_detail_inventory.csv'
    inv=pd.read_csv(inv_path,dtype=str).fillna('')
    if 'match_basis' not in audit:audit['match_basis']=audit.source_verified.str.lower().map({'true':'source_text_validated'}).fillna('')
    original=set(audit[audit.match_basis.eq('source_text_validated')].listing_id)
    assert not original&set(add.listing_id),'An added listing is already matched by its own text.'
    known=screen.drop_duplicates('listing_id').set_index('listing_id')
    rows=[];srows=[];irows=[]
    for r in add.itertuples():
        raw=(ROOT/'amenity_word_bank/source_cache'/(r.listing_id+'.txt')).read_bytes();sha=hashlib.sha256(raw).hexdigest()
        assert sha==r.details_sha256,r.listing_id
        assert float(r.distance_m)<=float(r.tolerance_m)
        text=raw.decode('utf-8-sig',errors='replace')
        # Permits newer than the repo's license list keep the parcel match but get no approved capacity.
        permits=[p for p in r.permits.split(' | ') if p in by_permit and set(by_permit[p].source_apn_key)=={r.pin}]
        # A photo match identifies the property. Use its permit only when there is exactly one.
        if r.basis=='photo':
            found=sorted(set(by_pin[r.pin]['Permit Number']));permits=found if len(found)==1 else []
        ls=pd.concat([by_permit[p] for p in permits]) if permits else None
        if ls is not None:assert set(ls.source_apn_key)=={r.pin}
        cap='' if ls is None else str(float(pd.to_numeric(ls['Max. occupancy']).sum()))
        beds='' if ls is None else str(float(pd.to_numeric(ls.Bedrooms).sum()))
        folder='added-'+r.listing_id
        rows.append(dict(listing_id=r.listing_id,original_folder=folder,current_folder=folder,proposed_folder=folder,source_path=f'amenity_word_bank/source_cache/{r.listing_id}.txt',
            status='source_supported_in_study',source_text_permits=' | '.join(permits),matched_permits=' | '.join(permits),matched_pin=r.pin,candidate_pin=r.pin,
            approved_capacity=cap,licensed_bedrooms=beds,latitude=r.latitude,longitude=r.longitude,privacy_radius_m=r.privacy_radius_m,distance_to_parcel_m=r.distance_m,
            rejection_tolerance_m=r.tolerance_m,source_verified='True',rename_status='not_needed',location_check='within_display_radius_plus_250m',
            details_sha256=sha,title=r.title,current_bedrooms=r.bedrooms,current_guests=r.guests,match_basis=BASIS[r.basis]))
        irows.append(dict(folder=folder,listing_id=r.listing_id,details_path=rows[-1]['source_path'],read_status='read',details_sha256=sha,current_title=r.title,
            current_bedrooms=r.bedrooms,current_guests=r.guests,text_permit_candidates=' | '.join(permits),error=''))
        s=known.loc[r.listing_id].to_dict() if r.listing_id in known.index else {}
        if s.get('details_sha256')!=sha:
            a,o,n=flags(text)
            s.update(active_mention_features=' | '.join(sorted(a)),on_site_feature_candidates=' | '.join(sorted(o)),restriction_mentions=' | '.join(sorted(n)),all_mentioned_features=' | '.join(sorted(a|n)))
        s.update(listing_id=r.listing_id,folder_name=folder,source_file=folder,listing_url='https://www.airbnb.com/rooms/'+r.listing_id,title=r.title or s.get('title',''),
            advertised_capacity=r.guests,advertised_bedrooms=r.bedrooms,details_sha256=sha,permit_match_source=BASIS[r.basis],scope_status='eligible_residential',parcel_PIN='')
        srows.append(s)
    ids=set(add.listing_id);rest=lambda f,k:f[~f.listing_id.isin(ids)]
    def join(f,new):return pd.concat([rest(f,ids),pd.DataFrame(new)],ignore_index=True).fillna('')
    audit=join(audit,rows);audit.to_csv(d/'source_match_audit.csv',index=False)
    ok=audit[audit.source_verified.str.lower().eq('true')&audit.status.eq('source_supported_in_study')];ok.to_csv(d/'verified_listing_matches.csv',index=False)
    audit[~audit.source_verified.str.lower().eq('true')].to_csv(d/'quarantined_listing_matches.csv',index=False)
    join(screen,srows)[screen.columns].to_csv(ROOT/'listing_screen_all.csv',index=False)
    join(inv,irows)[inv.columns].to_csv(inv_path,index=False)
    path=d/'summary.json';summary=json.loads(path.read_text())
    summary['added_matches']=dict(added_utc=datetime.now(timezone.utc).isoformat(),listings=len(add),by_basis=add.basis.value_counts().to_dict(),
        policy='City of Savannah study parcels only. December page text shows a registered permit, or the photo review marked the property the same. Same location limit as the original matches.')
    summary['source_supported_in_study']=len(ok);path.write_text(json.dumps(summary,indent=2))
    permits=lambda v:[p for p in str(v).split(' | ') if p]
    val=dict(validated_listing_ids=ok.listing_id.tolist(),matches={r.listing_id:dict(pin=r.matched_pin,permits=permits(r.matched_permits)) for r in ok.itertuples()},
        audit_sha256=hashlib.sha256((d/'source_match_audit.csv').read_bytes()).hexdigest(),summary=summary)
    (ROOT/'listing_match_validation.js').write_text('window.LISTING_MATCH_VALIDATION='+json.dumps(val)+';',encoding='utf-8')
    print(f'{len(ok)} matched listings ({len(add)} added) on {ok.matched_pin.nunique()} parcels')
    apply_audit(ROOT)

if __name__=='__main__':run()
