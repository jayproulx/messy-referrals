# Messy Referrals

> A demonstration of AI-assisted healthcare referral processing using the Anthropic API and a mock Epic EHR integration.

Healthcare organizations receive referrals through many channels — web forms, faxes, emails — each arriving in a different format with varying completeness.  Staff spend significant time manually reading each one, looking up the patient record, and routing it to the right place.

This demo shows how generative AI can automate that workflow in three clear steps, and presents the result as an actionable web UI with direct links for phone calls, email, and Epic workflow actions.

---

## How It Works

```mermaid
flowchart TD
    A["📄 Incoming Referral\nfax · web form · email"]

    A --> B["🤖 Step 1 — Extract\nClaude calls a typed tool to pull structured\nfields from the raw document.\nOCR artefacts and shorthand corrected automatically."]

    B --> C["🏥 Step 2 — Enrich\nHealth card → Epic patient record + open referrals\nCPSO number → registered provider verification"]

    C --> D["🤖 Step 3 — Decide\nClaude reviews extraction + Epic context\nagainst the team service catalog.\nReturns disposition · rationale · action items."]

    D --> E{Disposition}

    E -->|"Active safety risk"| F["🔴 DO IT — URGENT\nSchedule within 48 h"]
    E -->|"In scope, no immediacy"| G["🟢 DO IT — ROUTINE\nAdd to waitlist"]
    E -->|"Right concern, wrong team"| H["🟡 DELEGATE\nForward to correct service"]
    E -->|"Duplicate / OOS / incomplete"| I["⚫ DELETE\nReturn to sender"]
```

### The Four Disposition Buckets

| Decision | When | Example |
|---|---|---|
| **Do It — Urgent** | Active safety risk | Self-harm disclosed, suicidal ideation |
| **Do It — Routine** | In-scope, no immediacy | New anxiety and depression assessment |
| **Delegate** | Real concern, wrong service | Adult patient → adult mental health |
| **Delete** | Cannot/should not process | Duplicate, out of age range, incomplete |

---

## A Better Approach to OCR

Traditional pipelines process fax referrals in two steps: an OCR engine converts the image to text, then an LLM reads that text.

**This demo skips the OCR engine entirely** — and in a production system you should too.

Pass the fax image directly to Claude's vision API.  Because the model understands *what* it is reading (a medical referral form), it interprets ambiguous characters from context and produces cleaner structured output than any standalone OCR pipeline.  The current samples simulate this with deliberately noisy text; the AI corrects `l6yo → 16 y/o`, `O9/22/2OO9 → 2009-09-22`, and similar artefacts automatically.

---

## Sample Referrals

Five realistic scenarios that exercise every decision path:

| # | Source | Scenario | Expected |
|---|--------|----------|---------|
| 1 | Web form | 14-year-old, anxiety + depression | Do It — Routine |
| 2 | Fax (OCR noise) | 16-year-old, self-harm disclosed | Do It — **Urgent** |
| 3 | Email narrative | 28-year-old adult, PTSD | Delegate → adult MH services |
| 4 | Web form | Duplicate submission | Delete — Duplicate |
| 5 | Fax (OCR noise) | 9-year-old, learning difficulty | Delegate → school board |

---

## Project Structure

```
messy-referrals/
├── server.py                    ← Flask web server (SSE streaming)
├── demo.py                      ← CLI version (terminal output)
├── requirements.txt
├── .env.example                 ← Copy to .env, add API key
├── ui/
│   └── index.html               ← Single-page web UI (Tailwind + vanilla JS)
└── src/
    ├── epic_store.py            ← Mock Epic EHR: patients, providers, service catalog
    ├── referral_samples.py      ← Five sample referral documents
    └── referral_processor.py   ← AI pipeline: extract → enrich → decide
```

---

## Getting Started

### 1. Install dependencies

```bash
pip install -r requirements.txt
```

### 2. Set your Anthropic API key

```bash
cp .env.example .env
# Edit .env and paste in your key
```

Get a key at <https://console.anthropic.com>.

### 3. Run the web UI

```bash
python server.py
# Open http://localhost:5000
```

Select a referral from the sidebar and watch each step complete live.  The action panel shows clickable `tel:` links for phone numbers and mock Epic workflow buttons appropriate to the disposition.

### 4. Or run the CLI version

```bash
python demo.py               # All five samples
python demo.py --sample 2    # Just the urgent fax
```

---

## The Web UI

The single-page interface at `ui/index.html` is served by Flask and uses:

- **Tailwind CSS** (CDN) — styling with no build step
- **Vanilla JS + EventSource** — streams pipeline steps as Server-Sent Events

Each step transitions from *Waiting* → spinning *Running…* → ✓ *Done* as the server processes it.  The action panel that appears after Step 3 provides:

- **`tel:` links** — call the patient or referring physician directly (populated from Epic or extracted data)
- **Epic action buttons** — disposition-appropriate actions (Schedule Urgent, Add to Waitlist, Forward Referral, Archive) shown as they would appear in a real integration; marked *not connected* in the demo

---

## The Epic Integration (Mock)

`src/epic_store.py` simulates Epic.  In a real deployment these lookups would call **Epic's FHIR R4 API**:

| Lookup | FHIR endpoint |
|---|---|
| Patient by health card | `POST /Patient/$match` |
| Provider verification | `GET /Practitioner?identifier=<cpso>` |
| Open referrals | `GET /ServiceRequest?patient=<mrn>&status=active` |

The mock contains four patients (one with an existing open referral, one new to the system), four registered providers, and a service catalog that defines what the team accepts, what it delegates, and how urgency is graded.

---

## How the AI Prompts Work

### Step 1 — Structured Extraction

Claude is forced via `tool_choice` to call a typed `extract_referral_data` tool whose schema defines every field needed.  Tool use guarantees typed, structured output — no fragile regex parsing — and Claude knows it must populate required fields before returning.

### Step 3 — Disposition Reasoning

Claude receives three inputs simultaneously:

1. Structured fields from Step 1
2. Epic patient and provider records (or *not found* notes) from Step 2
3. The full service catalog injected into the system prompt

This gives Claude the same information a triage coordinator would have, so it reasons as a domain expert rather than a generic assistant.

---

## Extending This Demo

| Extension | What to change |
|---|---|
| Real fax images | Pass image bytes directly to Claude's vision API in `extract_referral_data()` — no OCR step needed |
| Real Epic | Replace `src/epic_store.py` with actual FHIR API calls |
| Live action buttons | Hook the Epic button `onclick` handlers to your Epic SMART-on-FHIR app |
| Web form intake | POST submissions directly to the `/api/process/` endpoint |
| Audit trail | Persist each SSE result payload to a database for compliance review |
