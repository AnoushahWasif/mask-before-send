# mask-before-send

Hide personal details before text goes to an AI, and put them back in the answer. Runs on your own computer, for English, Roman Urdu and Urdu.

**Early days.** Finding, hiding and restoring work from Python. There is no app yet. The design is in [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

## What it finds so far

| Detail | Notes |
|---|---|
| CNIC, NICOP | With or without dashes, ordinary or Urdu digits. One digit off still counts after a word like "CNIC" |
| Pakistani IBAN | Also with a typo or in small letters |
| Mobile and landline numbers | `0300-...`, `+92 300 ...`, `(042) ...` and similar |
| Account numbers, passports, NTN, birth dates | Only after a word such as "A/C", "passport", "NTN" or "born" |
| Addresses | Two or more parts together, such as house, street, sector and city |
| Bank cards | The check digit has to fit, unless a word like "card" is nearby |
| Email addresses | |
| Names of people | Needs the language model, see below |

The API and the web page come next.

## Use it from Python

```
uv sync --extra names
```

This brings PyTorch, and the first use downloads a model of about 1.2 GB. After that everything runs on your computer.

```python
from mask_before_send import mask, restore

masked = mask("CNIC 35202-0000000-0, call 0300-0000000")
masked.text  # 'CNIC [CNIC_1], call [PHONE_1]'

answer = "I'll call [PHONE_1] about [CNIC_1]."  # what the AI sent back
restore(answer, masked.labels)  # "I'll call 0300-0000000 about 35202-0000000-0."
```

`masked.labels` holds the real details, so keep it on your computer.

Without the model, `mask` stops with an error, because names would be left visible. To accept that, use `mask(text, RULES)`.

## How much it misses

On a test set that was locked away while the tool was built, and scored once:

| 408 made-up details in 222 messages | This tool | Presidio as it comes |
|---|---|---|
| **Missed** | **4 (1%)** | 132 (32%) |
| English | 1 of 168 | 29 |
| Roman Urdu | 3 of 120 | 29 |
| Urdu | 0 of 120 | 74 |
| False alarms | 8 | 176 |

**Expect worse on real messages.** These are short and tidy, and the same person wrote them and the rules. Presidio isn't made for Urdu or Pakistani formats, so this shows the gap being filled, not that Presidio is bad. More in [docs/RESULTS.md](docs/RESULTS.md).

It will miss some details. Look at the result before you send it.

## Run the tests

```
uv sync
uv run pytest
```

## License

MIT
