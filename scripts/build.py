import csv, json, os, re, sys
from collections import defaultdict
import shapefile
from PIL import Image

D = sys.argv[2]
OUT = sys.argv[1]
os.makedirs(OUT + '/data', exist_ok=True)

FIPS = {'01':'AL','02':'AK','04':'AZ','05':'AR','06':'CA','08':'CO','09':'CT','10':'DE','11':'DC','12':'FL','13':'GA','15':'HI','16':'ID','17':'IL','18':'IN','19':'IA','20':'KS','21':'KY','22':'LA','23':'ME','24':'MD','25':'MA','26':'MI','27':'MN','28':'MS','29':'MO','30':'MT','31':'NE','32':'NV','33':'NH','34':'NJ','35':'NM','36':'NY','37':'NC','38':'ND','39':'OH','40':'OK','41':'OR','42':'PA','44':'RI','45':'SC','46':'SD','47':'TN','48':'TX','49':'UT','50':'VT','51':'VA','53':'WA','54':'WV','55':'WI','56':'WY','72':'PR'}

# ---------- members ----------
leg = json.load(open(f'{D}/legislators-current.json'))
vv = list(csv.DictReader(open(f'{D}/HS119_members.csv')))
vv_by_bio = defaultdict(list)
icpsr_party = {}
for r in vv:
    if r['chamber'] == 'President': continue
    if r['bioguide_id']: vv_by_bio[r['bioguide_id']].append(r)
    pc = r['party_code']
    icpsr_party[(r['chamber'], r['icpsr'])] = 'D' if pc == '100' else 'R' if pc == '200' else 'I'

members = []
for m in leg:
    t = m['terms'][-1]
    bio = m['id']['bioguide']
    party = {'Democrat':'D','Republican':'R'}.get(t['party'], 'I')
    ch = 'Senate' if t['type'] == 'sen' else 'House'
    first = {}
    for tt in m['terms']:
        first.setdefault(tt['type'], tt['start'][:4])
    rows = [r for r in vv_by_bio.get(bio, []) if r['chamber'] == ch]
    nom = None
    for r in rows:
        if r['nominate_dim1']: nom = float(r['nominate_dim1'])
    members.append({
        'id': bio,
        'name': m['name'].get('official_full') or f"{m['name']['first']} {m['name']['last']}",
        'last': m['name']['last'], 'first': m['name'].get('nickname') or m['name']['first'],
        'party': party, 'caucus': t.get('caucus', '')[:1].upper() if party == 'I' else party,
        'ch': ch, 'st': t['state'], 'dist': t.get('district'),
        'cls': t.get('class'), 'rank': t.get('state_rank'),
        'since': first.get(t['type']), 'rep_since': first.get('rep') if t['type'] == 'sen' else None,
        'born': m['bio'].get('birthday', '')[:4], 'g': m['bio'].get('gender'),
        'url': t.get('url'), 'phone': t.get('phone'), 'office': t.get('office') or t.get('address'),
        'contact': t.get('contact_form'), 'termEnd': t['end'][:4],
        'icpsr': [r['icpsr'] for r in rows], 'nom': nom,
        'fec': m['id'].get('fec', []),
        'delegate': ch == 'House' and t['state'] in ('DC','PR','GU','VI','AS','MP'),
    })
# independents caucus: King & Sanders with D
for m in members:
    if m['party'] == 'I' and not m['caucus']: m['caucus'] = 'D'

# ---------- funding ----------
fec = {}
for cyc in ('22', '24', '26'):
    for row in csv.reader(open(f'{D}/webl{cyc}/webl{cyc}.txt', encoding='latin-1'), delimiter='|'):
        f = lambda i: float(row[i] or 0)
        fec[row[0]] = fec.get(row[0], {})
        fec[row[0]][cyc] = {
            'cycle': 2000 + int(cyc), 'rec': f(5), 'indiv': f(17), 'pac': f(25), 'party': f(26),
            'self': f(11) + f(12), 'spent': f(7), 'cash': f(10), 'debt': f(16), 'thru': row[27]}
for m in members:
    best = None
    for cid in m['fec']:
        for cyc in ('26', '24', '22'):
            r = fec.get(cid, {}).get(cyc)
            want = 'S' if m['ch'] == 'Senate' else 'H'
            if r and cid[0] == want and r['rec'] > 0:
                if not best or r['cycle'] > best['cycle']: best = r
                break
    if best:
        best = {k: (round(v) if isinstance(v, float) else v) for k, v in best.items()}
        best['other'] = max(0, best['rec'] - best['indiv'] - best['pac'] - best['party'] - best['self'])
    m['money'] = best
    del m['fec']

# ---------- votes ----------
TOPICS = [
    ('Health care', r'health|medicare|medicaid|drug|hospital|insurance|affordable care|vaccin|abortion|pregnan'),
    ('Immigration', r'immigra|border|alien|asylum|visa|deport|laken riley'),
    ('Taxes & spending', r'tax|budget|appropriat|spending|debt limit|fiscal|reconciliation|continuing|rescission|funding'),
    ('Defense & world', r'defense|military|armed forces|veteran|ukrain|israel|iran|venezuela|foreign|war powers|nato|china|russia|arms|national security'),
    ('Energy & environment', r'energy|oil|gas|climate|environment|emission|epa|water|land|wildlife|mining|forest|electric|public lands'),
    ('Crime & justice', r'firearm|gun|crime|police|law enforcement|criminal|justice|court|judge|prison|fentanyl'),
    ('Economy & jobs', r'bank|financ|labor|worker|wage|trade|tariff|business|crypto|stablecoin|digital asset|consumer|housing|job'),
]
PROC = re.compile(r'previous question|adjourn|journal|table the motion|quorum|motion to table', re.I)

rolls = [r for r in csv.DictReader(open(f'{D}/HS119_rollcalls.csv'))]
casts = defaultdict(dict)  # (chamber, roll) -> icpsr -> code
for r in csv.DictReader(open(f'{D}/HS119_votes.csv')):
    if r['chamber'] == 'President': continue
    casts[(r['chamber'], r['rollnumber'])][r['icpsr']] = int(r['cast_code'])

def cc(c):
    return 'Y' if 1 <= c <= 3 else 'N' if 4 <= c <= 6 else 'P' if c == 7 else '-' if c in (8, 9) else ' '

chm = {ch: [m for m in members if m['ch'] == ch] for ch in ('House', 'Senate')}
for ch in chm:
    for i, m in enumerate(chm[ch]): m['ix'] = i

stats = {m['id']: {'elig': 0, 'miss': 0, 'part': 0, 'withR': 0, 'loyal': 0, 'loyalN': 0, 'topic': defaultdict(lambda: [0, 0]), 'cross': []} for m in members}
votes_out = {'House': [], 'Senate': []}
for r in rolls:
    ch = r['chamber']
    if ch not in chm: continue
    cs = casts[(ch, r['rollnumber'])]
    pc = {p: [0, 0, 0] for p in 'DRI'}
    for ic, c in cs.items():
        p = icpsr_party.get((ch, ic), 'I')
        k = cc(c)
        if k == 'Y': pc[p][0] += 1
        elif k == 'N': pc[p][1] += 1
        elif k in 'P-': pc[p][2] += 1
    desc = r['vote_desc'] or r['dtl_desc'] or ''
    q = r['vote_question'] or ''
    text = f"{desc} {r['bill_number']}"
    topic = None
    if r['bill_number'].startswith('PN') or 'Nomination' in q: topic = 'Nominations'
    elif not PROC.search(q):
        for name, pat in TOPICS:
            if re.search(pat, text, re.I): topic = name; break
    dpos = 'Y' if pc['D'][0] > pc['D'][1] else 'N'
    rpos = 'Y' if pc['R'][0] > pc['R'][1] else 'N'
    partisan = dpos != rpos and pc['D'][0] + pc['D'][1] > 0
    s = []
    for m in chm[ch]:
        c = ' '
        for ic in m['icpsr']:
            if ic in cs: c = cc(cs[ic])
        s.append(c)
        if c == ' ': continue
        st = stats[m['id']]
        st['elig'] += 1
        if c in 'P-': st['miss'] += 1; continue
        own = dpos if m['caucus'] == 'D' else rpos
        if partisan:
            st['part'] += 1
            if c == rpos: st['withR'] += 1
            st['loyalN'] += 1
            if c == own: st['loyal'] += 1
            else: st['cross'].append(int(r['rollnumber']))
            if topic: st['topic'][topic][0] += 1; st['topic'][topic][1] += (c == rpos)
    votes_out[ch].append({
        'n': int(r['rollnumber']), 'd': r['date'], 'b': r['bill_number'], 'q': q, 'res': r['vote_result'],
        'desc': desc, 'req': r['majority_requirement'], 't': topic, 'pc': pc, 'p': partisan, 's': ''.join(s)})

for m in members:
    st = stats[m['id']]
    m['elig'] = st['elig']; m['miss'] = st['miss']
    m['withR'] = round(100 * st['withR'] / st['part'], 1) if st['part'] else None
    m['loyal'] = round(100 * st['loyal'] / st['loyalN'], 1) if st['loyalN'] else None
    m['part'] = st['part']
    m['topics'] = {k: [v[0], round(100 * v[1] / v[0])] for k, v in st['topic'].items() if v[0] >= 3}
    m['cross'] = st['cross'][-12:]
    del m['icpsr']
# ideology rank within chamber (1 = most liberal)
for ch in chm:
    ranked = sorted([m for m in chm[ch] if m['nom'] is not None], key=lambda m: m['nom'])
    for i, m in enumerate(ranked): m['nrank'] = [i + 1, len(ranked)]

# ---------- photos ----------
TW, TH, COLS = 120, 147, 24
have = [m for m in members if os.path.exists(f"{D}/photos/{m['id']}.jpg")]
rows_n = (len(have) + COLS - 1) // COLS
sheet = Image.new('RGB', (TW * COLS, TH * rows_n), (230, 230, 230))
for i, m in enumerate(have):
    im = Image.open(f"{D}/photos/{m['id']}.jpg").convert('RGB').resize((TW, TH), Image.LANCZOS)
    sheet.paste(im, ((i % COLS) * TW, (i // COLS) * TH))
    m['ph'] = i
sheet.save(f'{OUT}/data/faces.jpg', quality=70, optimize=True, progressive=True)

json.dump({'members': members, 'faces': {'w': TW, 'h': TH, 'cols': COLS, 'rows': rows_n}, 'updated': rolls[-1]['date']},
          open(f'{OUT}/data/members.json', 'w'), separators=(',', ':'))
json.dump(votes_out, open(f'{OUT}/data/votes.json', 'w'), separators=(',', ':'))

# ---------- geo ----------
def geo(path, idf):
    sf = shapefile.Reader(path)
    feats = []
    for sr in sf.iterShapeRecords():
        rec = sr.record.as_dict()
        fid = idf(rec)
        if not fid: continue
        shp = sr.shape
        parts = list(shp.parts) + [len(shp.points)]
        rings = [[[round(x, 3), round(y, 3)] for x, y in shp.points[parts[i]:parts[i + 1]]] for i in range(len(parts) - 1)]
        # shapefile outer rings are clockwise (d3's convention too); counter-clockwise rings are holes of the previous outer ring
        polys = []
        for r in rings:
            a = sum(r[i][0] * r[i + 1][1] - r[i + 1][0] * r[i][1] for i in range(len(r) - 1))
            if a > 0 and polys: polys[-1].append(r)
            else: polys.append([r])
        feats.append({'type': 'Feature', 'id': fid, 'properties': {}, 'geometry': {'type': 'MultiPolygon', 'coordinates': polys}})
    return {'type': 'FeatureCollection', 'features': feats}

def cdid(rec):
    st = FIPS.get(rec['STATEFP'])
    if not st or rec['CD119FP'] == 'ZZ': return None
    d = int(rec['CD119FP']) if rec['CD119FP'] not in ('98',) else 0
    return f"{st}{d}"
json.dump(geo(f'{D}/cd/cb_2024_us_cd119_20m', cdid), open(f'{OUT}/data/districts.json', 'w'), separators=(',', ':'))
json.dump(geo(f'{D}/st/cb_2024_us_state_20m', lambda r: FIPS.get(r['STATEFP'])), open(f'{OUT}/data/states.json', 'w'), separators=(',', ':'))

# ---------- zips ----------
z = defaultdict(set)
with open(f'{D}/zcta.txt', encoding='utf-8-sig') as fh:
    for row in csv.DictReader(fh, delimiter='|'):
        zc = row['GEOID_ZCTA5_20']
        if not zc or int(row['AREALAND_PART'] or 0) == 0: continue
        g = row['GEOID_CD119_20']
        st = FIPS.get(g[:2])
        if not st or g[2:] == 'ZZ': continue
        d = int(g[2:]) if g[2:] != '98' else 0
        z[zc].add(f'{st}{d}')
json.dump({k: ','.join(sorted(v)) for k, v in sorted(z.items())}, open(f'{OUT}/data/zips.json', 'w'), separators=(',', ':'))
print(len(members), len(have), {k: len(v) for k, v in votes_out.items()}, len(z))

# ---------- bill summaries (Congressional Research Service, via GovInfo BILLSUM) ----------
import zipfile, html as H
import xml.etree.ElementTree as ET
wanted = set(v['b'] for c in votes_out.values() for v in c if v['b'] and not v['b'].startswith('PN'))
def shorten(t, limit=420):
    if len(t) <= limit: return t
    sents = re.split(r'(?<=[.;])\s+(?=[A-Z(])', t)
    out = ''
    for s in sents:
        if out and len(out) + len(s) + 1 > limit: break
        out = (out + ' ' + s).strip()
    return out if len(out) <= limit + 200 else out[:limit].rsplit(' ', 1)[0] + '…'
sums = {}
for t in ('hr', 's', 'hres', 'sres', 'hjres', 'sjres', 'hconres', 'sconres'):
    zp = f'{D}/billsum/{t}.zip'
    if not os.path.exists(zp): continue
    with zipfile.ZipFile(zp) as z:
        for name in z.namelist():
            m = re.match(r'BILLSUM-119([a-z]+)(\d+)\.xml$', name)
            if not m: continue
            key = m.group(1).upper() + m.group(2)
            if key not in wanted: continue
            root = ET.fromstring(z.read(name))
            best = None
            for s in root.iter('summary'):
                ad = s.findtext('action-date') or ''
                if not best or ad >= best[0]: best = (ad, s)
            if not best: continue
            raw = best[1].findtext('summary-text') or ''
            nm = re.match(r'\s*<p>\s*<(strong|b)>(.*?)</\1>', raw, re.S)
            name = H.unescape(re.sub(r'<[^>]+>', '', nm.group(2))).strip() if nm else ''
            if nm: raw = raw[:nm.start(2) - len(nm.group(1)) - 2] + raw[nm.end():]
            raw = re.sub(r'<br\s*/?>(\s|&nbsp;)*<br\s*/?>', '</p><p>', raw)
            paras = [H.unescape(re.sub(r'<[^>]+>', ' ', p)).replace('\xa0', ' ') for p in re.findall(r'<p>(.*?)</p>', raw, re.S)] or [H.unescape(re.sub(r'<[^>]+>', ' ', raw))]
            paras = [re.sub(r'\s+([,.;:)])', r'\1', re.sub(r'\s+', ' ', p)).strip() for p in paras if p.strip()]
            full = [p for p in paras if p.endswith('.') and len(p) > 40]
            if not full: continue
            sums[key] = {'s': shorten(full[0]), 'n': name, 'v': best[1].findtext('action-desc') or '', 'd': best[0]}
json.dump(sums, open(f'{OUT}/data/summaries.json', 'w'), separators=(',', ':'))
print('summaries', len(sums), 'of', len(wanted))
