# study.json

Copy `examples/bottle.json` (product, with a comparison) or `examples/company.json` and change it. All numbers in the
examples are made up.

```jsonc
{
  "title": "Reusable bottle", "kind": "product",          // or "company"
  "prepared_by": "Name", "company": "Name", "date": "2026-12-29",
  "goal": {"reason": "...", "audience": "...", "public": false},
  "functional_unit": "Water carried by one person for 3 years",
  "boundary": "Raw materials to disposal",
  "warming_values": "GWP100, IPCC AR6",
  "guess": {"value": 5, "by": "Name"},                     // before any result, in kg CO2e
  "brand": {"name": "Acme", "logo": "logo.png", "color": "#1a6b6b"},

  "evidence": [{"id": "E1", "title": "...", "publisher": "...", "year": 2025, "region": "EU",
                "url": "https://...",                      // or "document": "invoice March 2026"
                "finding": "...", "round": 1,              // 1 or 2
                "stance": "data",                          // data, supports or challenges
                "opened": true}],                          // you read the page itself

  "decisions": [{"id": "boundary", "question": "...", "options": ["...", "..."], "choice": "...",
                 "why": "...", "against": "...", "flip": "yes",
                 "decided_by": "person"}],                 // or "suggested"

  "processes": [{"id": "form", "name": "Bottle forming", "stage": "A3 Manufacturing",
                 "makes": {"name": "Bottle", "amount": 1, "unit": "unit"},
                 "share": 1,                               // part of the burden this product carries
                 "uses": [
                   {"name": "Cap", "amount": 1, "unit": "unit", "from": "cap"},     // from another process
                   {"name": "Aluminium", "amount": 180, "unit": "g",                // bought in
                    "factor": 8.0, "per": "kg", "range": [6, 14], "source": "E1", "primary": false}]}],

  "products": [{"name": "Reusable bottle", "process": "form", "amount": 1}],  // first = the study, rest = compared
  "what_if": [{"name": "Other choice", "decision": "boundary",
               "set": [{"path": ["processes", "form", "uses", "Aluminium", "factor"], "to": 12}]}],
  "review": null                                          // {"by": "...", "date": "...", "scope": "..."} once done
}
```

- **factor** is kg CO2e per `per`. Direct emissions use the same form, with the gas as the name and its warming value
  as the factor. `null` means missing.
- **also** adds other impacts per `per`, for example `"also": {"Acidification (mol H+ eq)": 0.04}`. Give each one for
  all inputs, or the report will call that total incomplete.
- **range** is the range that holds the value 9 times out of 10. **similar** is a list of values from at least three
  similar products; then `factor` can be left out. **amount_range** does the same for an amount.
- **primary** is true only for numbers measured by, or received from, the actual maker.
- **Credits** (such as recycling) are uses with a negative factor or amount. The report shows them apart.
- **path** items are keys, ids, names or positions, starting from 0.

**Company studies** use `activities` in place of `processes` and `products`, plus `"year"`:

```jsonc
"scope2_method": "location",                              // or "market": which one counts in the total
"activities": [
  {"name": "Gas boiler", "scope": 1, "category": "Heating", "amount": 52000, "unit": "kWh",
   "factor": 0.18, "per": "kWh", "source": "E1", "primary": true},
  {"name": "Electricity", "scope": 2, "method": "location", ...},
  {"name": "Electricity", "scope": 2, "method": "market", ...},
  {"name": "Steel", "scope": 3, "category": "1 Purchased goods and services", ...}],
"left_out": [{"category": "14 Franchises", "why": "The company has none"}]
```
