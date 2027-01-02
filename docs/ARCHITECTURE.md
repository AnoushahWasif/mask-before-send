# Architecture

## Context

People paste letters, bank messages and customer lists into AI chats, with real names, CNICs and account numbers in them. This tool swaps those for labels like `[PERSON_1]` and `[CNIC_1]` on the user's own laptop, lets the AI work on the labelled text, then puts the real details back.

**The question it answers with numbers:** how many personal details still get through, by type and by language (English, Roman Urdu, Urdu), and how much harmless text gets hidden by mistake?

## What exists already (READMEs read 30 Dec 2026, code not run)

| Tool | Does well | What's missing |
|---|---|---|
| [Presidio](https://github.com/data-privacy-stack/presidio) (MIT, about 12,900 stars) | The standard engine, with ID formats for many countries | No CNIC rule. It already finds correct Pakistani IBANs and phone numbers, but misses an IBAN with a typo or in small letters |
| [umbryn-mcp](https://github.com/Rinava/umbryn-mcp) (MIT) | Connector with hide and restore; blocks when detection fails | Built for US health data |
| [sentinel-pii](https://github.com/Py-saqlain/sentinel-pii) (no licence) | Presidio plus CNIC and Pakistani phones | README gives no miss rate and doesn't mention Urdu |
| [Prompt_Lense](https://github.com/skymahnoor/Prompt_Lense) (MIT), [AI-Prompt-Privacy-Guard](https://github.com/ashmalzubair/-AI-Prompt-Privacy-Guard) (no licence) | Hide CNICs before a prompt is sent | Same: no miss rate, no Urdu |

Hiding a CNIC is not new. What's new here is **Urdu and Roman Urdu, published miss rates, and restoring the answer while it is still streaming**. Presidio is used as a library; nothing is copied from the others.

## Components

```mermaid
flowchart LR
    W[Web page<br/>paste, check, fix] <--> A[FastAPI service<br/>on this laptop]
    A --> D[Library: find details<br/>Presidio + Pakistani rules + name model]
    D --> M[Library: swap for labels]
    M --> V[(Label list<br/>in memory, expires)]
    M -->|labelled text only| L[AI model<br/>Ollama on this laptop by default]
    L -->|answer with labels, streamed| R[Library: put details back]
    V --> R
    R --> W
```

| Part | What it does |
|---|---|
| Library (`mask_before_send`) | `mask(text)` and `restore(text, labels)`, usable in any Python program |
| `POST /mask` | Labelled text, what was found and where, and a session id |
| `POST /restore` | Puts the details back into an answer pasted from any AI chat |
| `POST /chat` | Takes a session id, sends the model exactly the labelled text that `/mask` returned, and streams the restored answer |
| `POST /forget` | Forgets a session's details now. They are also forgotten after 30 minutes, or when 50 newer texts came in |
| Web page (React, TypeScript) | Highlights what was found; add a missed name or undo a wrong one, and see exactly what would be sent. Served by the service itself |

Restoring a stream is the tricky part: a label can arrive in pieces (`[PER`, then `SON_1]`), so the end of the text is held back until it can't be a label.

## What it looks for

CNIC (with or without dashes, Urdu digits), Pakistani IBAN (checksum tested), mobile and landline numbers, email, bank cards (Luhn tested), names, addresses. CNICs have no published checksum that I know of, so a bare 13-digit number gets a low score unless a word such as "CNIC" or "شناختی" is nearby.

## Measuring it

| Set | Source |
|---|---|
| Tuning | Made-up letters, bank messages and chats in three languages |
| Test | Different templates and different names, frozen and hashed before scoring, scored once |
| Real Urdu names | A public Urdu name dataset, only if its licence allows it (day 1 check) |

- The headline is **missed details**, because one miss is a leak. False alarms come next to it.
- Compared with plain Presidio on the same text.
- Made-up text is easier than real text. The README says so beside the number.
- No real person's details anywhere, and no CNIC card datasets from the internet.

## Decisions

| Decision | Choice | Why |
|---|---|---|
| Stack | Python 3.12, uv, Presidio, FastAPI; React, TypeScript, Vite | Backend, AI and frontend in one project |
| AI model | Ollama on the laptop first | Free. |
| Name finding | Small local model, chosen by the tuning set | Text never leaves the laptop, and it's free |
| When detection fails | Nothing is returned | Unhidden text is the worst result |
| Cost | Free, no keys | Anyone can run it |

## Threat model (STRIDE)

| Threat | Example | Answer |
|---|---|---|
| Spoofing | Another website calls the service on localhost | Random token per start, Host and Origin checked, no CORS headers, only listens on 127.0.0.1 |
| Tampering | The text already contains `[PERSON_1]` | Labels already in the text are escaped, so they can't pull out a real name |
| Repudiation | "Was this hidden?" | Local log of counts and times, never the details |
| Information disclosure | Details end up in logs, errors or on disk | Label list only in memory and expires; tests search logs and errors for planted details. Error answers never repeat what was sent |
| Information disclosure | The model isn't really local | Only loopback addresses, no proxies or redirects, and Ollama's cloud models are refused by name |
| Denial of service | A huge text | Size and time limits, at most 4 texts waiting. A text that hangs can't be stopped, it holds its place until it ends |
| Tampering | A correction makes a fake `[CNIC_1]` in the text real | Text that looks like a label can't be left visible; hiding wins over leaving |
| Elevation | The model's answer contains HTML or a link that carries a restored detail out | Answer shown as plain text: no HTML, images or clickable links. A content security policy blocks every other address |

## Limits to say out loud

- It will miss some details. It lowers the risk; it doesn't make a text anonymous. "The only pharmacist in our street" still points to one person.
- With Ollama nothing leaves the laptop anyway. The hiding matters when the labelled text goes to an online AI, and v1 does that by copy and paste.
- Pasted text only at first. Files, scans and photos are out.

## Plan

1. Repo, CI, Pakistani rules with tests, dataset licence check
2. Swap and restore, including streamed answers, failure tests
3. Test sets, plain Presidio baseline
4. Names in three languages, tuned, then the one-time test score
5. FastAPI service, tried with a real Ollama model
6. Web page
7. README with results and a demo

## Licence check, 30 Dec 2026 (search listings only, nothing downloaded)

- **Usable leads for Urdu names:** [mirfan899/Urdu](https://github.com/mirfan899/Urdu) is marked MIT, but it's a collection, so each dataset's original source still has to be checked.
- **Not usable as listed:** WikiANN (has Urdu, licence "unknown"), and the Urdu-Legal and MK-PUCIT-style sets found so far show no licence.
- **Roman Urdu:** several small GitHub repos, none with a licence. The Roman Urdu test set will be written for this project.
- **Name models to try:** `julian-schelb/roberta-ner-multilingual` (MIT), `Sankalp-Bahad/Monolingual-Urdu-NER-Model` (CC BY 4.0, needs credit). Neither tried yet; the training data licence matters too.
