"""Address normalization backed by usaddress-scourgify."""
import re

import usaddress
from scourgify import normalize_address_record
from scourgify.exceptions import UnParseableAddressError

VERSION = '2.0.0'


def clean(value):
    if value is None or str(value).strip().lower() in ('', 'nan', '<na>', 'none'):
        return ''
    return ' '.join(str(value).upper().split())


def normalize_address(address, unit=''):
    address_text = '' if address is None else str(address).strip()
    unit_text = '' if unit is None else str(unit).strip()
    review_reasons = []
    input_address = address_text

    if unit_text:
        if re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9/-]*', unit_text):
            input_address = f'{address_text}, UNIT {unit_text}'
        elif re.match(r'^(?:APT|APARTMENT|UNIT|STE|SUITE|BLDG|BUILDING|#)\b', unit_text, re.I):
            input_address = f'{address_text}, {unit_text}'
        else:
            review_reasons.append('unit_note_or_alternate_address_requires_review')

    try:
        normalized = normalize_address_record(input_address)
    except UnParseableAddressError:
        normalized = {}
        review_reasons.append('unparsed_address')

    address_line_1 = normalized.get('address_line_1') or ''
    address_line_2 = normalized.get('address_line_2') or ''
    city = normalized.get('city') or ''
    state = normalized.get('state') or ''
    zipcode = normalized.get('postal_code') or ''
    try:
        components, _ = usaddress.tag(input_address)
    except usaddress.RepeatedLabelError:
        components = {}

    building = address_line_1
    delivery = ' '.join(part for part in (address_line_1, address_line_2) if part)
    locality = ' '.join(part for part in (city, state, zipcode) if part)
    full = ' '.join(part for part in (delivery, locality) if part)
    if not address_line_1 and 'unparsed_address' not in review_reasons:
        review_reasons.append('unparsed_address')
    has_locality = bool(city and state and zipcode)

    return dict(
        address_original=address,
        unit_original=unit,
        house_number=components.get('AddressNumber', ''),
        predirectional=components.get('StreetNamePreDirectional', ''),
        street_name=components.get('StreetName', ''),
        street_suffix=components.get('StreetNamePostType', ''),
        postdirectional=components.get('StreetNamePostDirectional', ''),
        embedded_unit_original=address_line_2 if not unit_text else '',
        unit_designator=components.get('OccupancyType', ''),
        unit_identifier=components.get('OccupancyIdentifier', ''),
        city=city,
        state=state,
        zip_code=zipcode,
        normalized_building_address=building,
        normalized_delivery_address=delivery,
        normalized_full_address=full,
        building_match_key='|'.join((building, city, state, zipcode)) if building and has_locality else '',
        unit_match_key='|'.join((delivery, city, state, zipcode)) if delivery and has_locality and not review_reasons else '',
        review_required=bool(review_reasons),
        review_reasons='; '.join(review_reasons),
        normalization_version=VERSION,
        usps_delivery_validated=False,
    )
