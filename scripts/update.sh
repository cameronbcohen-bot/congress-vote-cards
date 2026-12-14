#!/bin/bash
# Refresh Vote Cards data: download fresh sources, rebuild site/data. Last line: UPDATED <date> or ERROR <why>.
set -u
T="$(cd "$(dirname "$0")" && pwd)"; ROOT="$(dirname "$T")"; D="$ROOT/.cache/dl"; mkdir -p "$D/photos"
fail(){ echo "ERROR $*"; exit 1; }
get(){ curl -sSLf --retry 2 -o "$2.tmp" "$1" && mv "$2.tmp" "$2" || fail "download failed: $1"; }
[ -x "$ROOT/.cache/venv/bin/python3" ] || { python3 -m venv "$ROOT/.cache/venv" && "$ROOT/.cache/venv/bin/pip" -q install pyshp pillow >/dev/null 2>&1; } || fail "python setup"
get https://unitedstates.github.io/congress-legislators/legislators-current.json "$D/legislators-current.json"
for f in members/HS119_members.csv rollcalls/HS119_rollcalls.csv votes/HS119_votes.csv; do get "https://voteview.com/static/data/out/$f" "$D/$(basename $f)"; done
for c in 22 24 26; do get "https://www.fec.gov/files/bulk-downloads/20$c/webl$c.zip" "$D/webl$c.zip"; mkdir -p "$D/webl$c"; unzip -oq "$D/webl$c.zip" -d "$D/webl$c" || fail "unzip webl$c"; done
mkdir -p "$D/billsum"; for t in hr s hres sres hjres sjres hconres sconres; do get "https://www.govinfo.gov/bulkdata/BILLSUM/119/$t/BILLSUM-119-$t.zip" "$D/billsum/$t.zip"; done
# static inputs: only fetch if missing
[ -f "$D/zcta.txt" ] || get https://www2.census.gov/geo/docs/maps-data/data/rel2020/cd-sld/tab20_cd11920_zcta520_natl.txt "$D/zcta.txt"
for n in cd:cd119 st:state; do k=${n%%:*}; v=${n##*:}; [ -d "$D/$k" ] || { get "https://www2.census.gov/geo/tiger/GENZ2024/shp/cb_2024_us_${v}_20m.zip" "$D/$k.zip"; mkdir -p "$D/$k"; unzip -oq "$D/$k.zip" -d "$D/$k"; }; done
# photos for any new members
"$ROOT/.cache/venv/bin/python3" -c "import json;print('\n'.join(m['id']['bioguide'] for m in json.load(open('$D/legislators-current.json'))))" | while read id; do
  [ -f "$D/photos/$id.jpg" ] || curl -sSf -o "$D/photos/$id.jpg" "https://unitedstates.github.io/images/congress/225x275/$id.jpg" 2>/dev/null || rm -f "$D/photos/$id.jpg"; done
"$ROOT/.cache/venv/bin/python3" "$T/build.py" "$ROOT" "$D" || fail "build failed"
"$ROOT/.cache/venv/bin/python3" -c "import json;d=json.load(open('$ROOT/data/members.json'));assert len(d['members'])>500;print('UPDATED',d['updated'])" || fail "sanity check failed"
