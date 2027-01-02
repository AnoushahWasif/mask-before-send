# Results

## Test set, 31 December 2026, scored once

222 made-up messages with 408 details, in sentences and with names that weren't used for tuning. The file was hashed before the name step. It ran on commit `dd680a4` in [this CI run](https://github.com/AnoushahWasif/mask-before-send/actions/runs/52956517567), and nothing was changed afterwards to improve it.

| | This tool | Without the name model | Presidio as it comes |
|---|---|---|---|
| **All details missed** | **4 of 408 (1%)** | 204 (50%) | **132 (32%)** |
| Messages with at least one miss | 4 of 216 | 174 | 103 |
| English | 1 of 168 | 78 | 29 |
| Roman Urdu | 3 of 120 | 60 | 29 |
| Urdu | 0 of 120 | 66 | 74 |
| Names | 4 of 204 | 204 | 72 |
| Addresses | 0 of 24 | 0 | 24 |
| Numbers, dates and emails | 0 of 180 | 0 | 36 |
| False alarms in 222 messages | 8 | 0 | 176 |

Missed: "Hina" twice, "noman abbasi" and one "Mehwish Sheikh". Six of the eight false alarms are the word "bhai" (brother).

Expect worse on real messages. These are short and tidy, and the same person wrote them and the rules. The 408 details come from 42 sentences, so they aren't 408 independent tries. The test set is used up now; the next one should be written by other people.

## Tuning set, 31 December 2026, with names and addresses

| | This tool | Without the name model | Presidio as it comes |
|---|---|---|---|
| **All details missed** | **3 of 444 (1%)** | 204 (46%) | 137 (31%) |
| False alarms in 222 messages | 4 | 0 | 226 |

These are the messages the tool was tuned on, so 1% is too good to believe. The test set above is the better guide.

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
- The test set has other sentences and other names. It was hashed in `bench/data/sha256.json` before the name step.

Run it with `uv run python bench/score.py ours`. Presidio runs in the Benchmark job in CI.

## Choosing a model for names, 31 December 2026

Six free models on the tuning set, each with a least score of 0.5. They run on a normal processor, at 100 to 155 ms per message on a GitHub machine.

| Model | Licence | Names missed: English | Roman Urdu | Urdu | False alarms |
|---|---|---|---|---|---|
| **E3-JSI/gliner-multi-pii-domains-v1** | Apache-2.0 | **0 of 78** | **4 of 66** | **0 of 60** | 17 |
| urchade/gliner_multi_pii-v1 | Apache-2.0 | 0 of 78 | 5 of 66 | 0 of 60 | 22 |
| urchade/gliner_multi-v2.1 | Apache-2.0 | 1 of 78 | 8 of 66 | 0 of 60 | 46 |
| Sankalp-Bahad/Monolingual-Urdu-NER-Model | CC BY 4.0 | 3 of 78 | 19 of 66 | 8 of 60 | 12 |
| julian-schelb/roberta-ner-multilingual | MIT | 14 of 78 | 24 of 66 | 6 of 60 | 2 |
| openai/privacy-filter | Apache-2.0 | 0 of 78 | 53 of 66 | 52 of 60 | 57 |

The first one is used. False alarms include addresses the GLiNER models and the privacy filter report, which this tool finds with rules instead. Four of the six miss at most one name in tidy English; Roman Urdu in small letters ("sana awan", "bilal baji") is what separates them.

Then 30 settings of that model, still on the tuning set. Asking for "person name" with a least score of 0.3 missed 3 names with 4 false alarms, and 0.4 gave the same. That is what the tool uses.

`bench/try_names.py` repeats this. The Name models job in CI runs it by hand.

## With a real model, 2 Jan 2027

Ten questions in three languages, hidden, answered by a small model in Ollama, and restored, on a GitHub machine without a graphics card. Each useful answer needs certain details, 24 in all.

| Model | Details back in the answer | What went wrong |
|---|---|---|
| gemma3:4b | 23 of 24 | Left out a name once. Two answers in Urdu missed the point |
| qwen3:4b-instruct | 22 of 24 | Left out the name in two messages, in Roman Urdu and in Urdu |

- No label was changed in a way that couldn't be restored.
- With my first instructions to the model, 24 of 24 came back, and that was worthless: most answers only repeated the question. The instructions now ask for an answer, and the script points out repeats.
- Plain `qwen3:4b` thinks out loud first and was still not done after ten minutes.
- Ten questions say whether the labels survive, not which model is better. One run each, and answers change between runs.

`bench/try_chat.py` runs it.
