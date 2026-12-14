# Congress vote cards

A friendly guide to the U.S. Congress: recent roll-call votes with a party-by-party breakdown, a district map, search by name, state or ZIP code, and a baseball-card profile for every member with voting tendencies and campaign funding.

It's a static site (`index.html` + `data/`), served by GitHub Pages. A GitHub Actions workflow (`.github/workflows/update.yml`) runs every morning: it downloads fresh public data, rebuilds `data/`, commits it, and redeploys. Run it by hand from the Actions tab with "Run workflow".

## Data sources
- Members: [congress-legislators](https://github.com/unitedstates/congress-legislators)
- Roll-call votes and DW-NOMINATE scores: [Voteview, UCLA](https://voteview.com)
- Campaign money: [FEC candidate summary files](https://www.fec.gov/data/browse-data/?tab=bulk-data)
- Bill summaries: Congressional Research Service via [GovInfo BILLSUM](https://www.govinfo.gov/bulkdata/BILLSUM)
- District shapes and ZIP-to-district matches: U.S. Census Bureau
- Photos: official congressional portraits via [unitedstates/images](https://github.com/unitedstates/images)

## Rebuild locally
```bash
bash scripts/update.sh
python3 -m http.server 8000
```
