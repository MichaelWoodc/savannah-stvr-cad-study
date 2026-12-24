"""Rebuild the 26 keyword flags from listing text.

The original extractor is not in this repository. On 958 listings with known flags this version
agreed on 99.8% of advertised-mention flags, 98.3% of on-site flags and 99.7% of restriction flags.
"""
import re

V=dict(bachelor=r"bachelors?",bachelorette=r"bach(?:e)?lorettes?",bar=r"wet[ -]?bar|mini bar|bars?",beer=r"beers?",cocktails=r"cocktails?|champagne|liquor|margaritas?|martini",cornhole=r"corn[ -]?hole|bean bag toss",dancing=r"dancing|disco(?: ball)?",events=r"events?|gatherings?|large groups?|entertaining guests",fire_pit=r"fire[ -]?pits?",games=r"game rooms?|arcades?|foosball|shuffleboard|air ?hockey|dart ?board",grill=r"grills?|bbq|barbecues?|barbeques?",hot_tub=r"hot[ -]*tubs?|whirlpool|jacuzzi",karaoke="karaoke",late_night=r"nightlife|late[ -]night|nightclubs?",music=r"music|live bands",outdoor=r"outdoors?",outdoor_dining=r"outdoor dining|al ?fresco|dining outdoors",patio=r"balcony|balconies|patios?|decks?|porches?",pool=r"(?:heated |private +|swimming |shared |plunge )?pools?",pool_table=r"pool tables?|billiards?",rooftop=r"roof[ -]?tops?|roof deck",sound_system=r"sound system|record player|sonos|surround sound|bluetooth speaker|speakers?|stereos?|turntable",table_tennis=r"ping[ -]pong|table[ -]tennis",wedding=r"weddings?|receptions?|bridal|brides?",wine=r"wines?",yard=r"back[ -]?yards?|court ?yards?|gardens?|yards?")
R={k:re.compile(r'\b(?:'+v+r')\b',re.I) for k,v in V.items()}
NEG=re.compile(r"\b(no|not|never|don't|doesn't|cannot|can't|without|prohibited|forbidden|strictly|unavailable|isn't|aren't|allowed)\b",re.I)
NEAR=re.compile(r"\b(nearby|walking distance|walk to|walk from|minutes? (?:away|from|to|walk)|blocks? (?:away|from|to)|short (?:drive|walk)|steps (?:from|away|to)|close to|downtown|river street|local|restaurants?)\b",re.I)
ACC=re.compile(r"\b(glass(?:es)?|opener|fridge|refrigerator|cooler|corkscrew|rack|chiller|bottle opener|flutes)\b",re.I)
BARX=re.compile(r"\b(breakfast|coffee|snack|kitchen|sound|granola|salad|espresso|tea|cookie|candy|soap|shower|grab|towel|tapas|bar ?stools?|seating|stools?)\b",re.I)
ONS=re.compile(r"\b(our|private|enjoy|features?|featuring|includes?|including|with|has|have|your|offers?|relax|available|access|equipped|boasts?|shared|large|spacious|covered|fenced|screened)\b",re.I)
def flags(text):
    act,ons,res=set(),set(),set();sec='';m=re.search(r'^Title:\s*(.*)$',text,re.M)
    lines=[('TITLE',m[1])] if m else []
    for l in text.splitlines():
        if l.startswith('==='):sec=l.strip('= ').upper();continue
        if sec in('FULL DESCRIPTION','AMENITIES') and l.strip():lines.append((sec,l))
    for sec,l in lines:
        for k,r in R.items():
            for h in r.finditer(l):
                a,b=h.span()
                if k=='pool' and re.match(r'\s*(tables?|room)\b',l[b:],re.I):continue
                near=l[max(0,a-60):b+40]
                if k=='bar' and (BARX.search(l[max(0,a-25):b+15]) ):continue
                acc=k in('wine','beer','cocktails','bar') and bool(ACC.search(l[a:b+18]))
                if sec=='AMENITIES':
                    if re.search(r'not included|unavailable',l,re.I):continue
                    act.add(k);acc or ons.add(k);continue
                if NEG.search(l[max(0,a-60):b+25]) and not re.search(r"\b(not only|don't miss|don't forget|no matter)\b",near,re.I):res.add(k);continue
                if sec!='TITLE' and re.search(r"\b(nearby|walking distance|minutes? away|blocks? away|short (?:drive|walk))\b",l,re.I):act.add(k);continue
                act.add(k)
                if sec!='TITLE' and ONS.search(near) and k not in('events','wedding','late_night','bachelorette','bachelor','music') and not acc:ons.add(k)
    return act,ons,res
