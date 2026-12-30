# Results

## Tuning set, 31 December 2026, before the name step

222 made-up messages with 444 details. A detail counts as missed if any letter or digit of it stays visible.

| | This tool | Presidio as it comes |
|---|---|---|
| **All details missed** | **246 (55%)** | **137 (31%)** |
| English | 96 of 174 | 35 of 174 |
| Roman Urdu | 78 of 138 | 27 of 138 |
| Urdu | 72 of 132 | 75 of 132 |
| Names | 204 of 204 | 62 of 204 |
| Addresses | 42 of 42 | 42 of 42 |
| CNICs, phones, accounts and other numbers, emails | 0 of 198 | 33 of 198 |
| False alarms in 222 messages | 0 | 226 |

Presidio is ahead overall for now, because it looks for names and this tool doesn't yet.

"Presidio as it comes" means version 2.2.366, English, its default model `en_core_web_lg` and every rule that is on by default. It isn't set up for Urdu. With dates, links and nationalities left out it misses 160 (36%) with 188 false alarms.

## How far to trust this

- The same person wrote the rules and the sentences, so "0 of 198" shows the rules do what was intended. It doesn't show how they do on messages from strangers.
- Each sentence is filled up to six times, so 444 details are fewer independent tries than they look.
- The messages are short and tidy. Real ones have more typos.
- The test set has other sentences and other names. It's hashed in `bench/data/sha256.json` and hasn't been scored. That happens once, after the name step.

Run it with `uv run python bench/score.py ours`. Presidio runs in the Benchmark job in CI.
