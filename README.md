# mask-before-send

Hide personal details before text goes to an AI, and put them back in the answer. Runs on your own computer, for English, Roman Urdu and Urdu.

**Early days.** Finding, hiding and restoring work from Python and through a small local service. There is no web page yet. The design is in [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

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

The web page comes next.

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

## Use it as a service

```
uv sync --extra names --extra api
ollama pull qwen3:4b-instruct
uv run mask-before-send
```

It prints an address and a token that changes at every start, and only answers on this computer. Every request is a `POST` with JSON and `Authorization: Bearer <token>`.

| Path | Send | Get |
|---|---|---|
| `/mask` | `{"text": ...}` | the text with labels, what was found, and a session id |
| `/restore` | `{"session": ..., "text": ...}` | an answer from any AI with the details back in it |
| `/chat` | `{"session": ...}` | a local model's answer, restored while it is written, one JSON object per line |
| `/forget` | `{"session": ...}` | the details are forgotten now, not after 30 minutes |

The model gets the text as `/mask` showed it and nothing else. If hiding fails, nothing is returned or sent.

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
uv sync --extra api
uv run pytest
```

## License

MIT
