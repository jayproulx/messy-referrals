# Messy Referrals

> A demonstration of AI-assisted healthcare referral processing using the Anthropic API and a mock Epic EHR integration.

Healthcare organizations receive referrals through many channels — web forms, faxes, emails — each arriving in a different format with varying levels of completeness.  Staff spend significant time manually reading each one, looking up the patient record, and routing it to the right place.

This demo shows how generative AI can automate that workflow in three clear steps.

---

## How It Works

```
┌─────────────────────────────────────────────────────────────┐
│                      INCOMING REFERRAL                       │
│          (fax OCR  /  web form  /  email narrative)          │
└──────────────────────────┬──────────────────────────────────┘
                           │  raw, unstructured text
                           ▼
┌─────────────────────────────────────────────────────────────┐
│                  STEP 1 — EXTRACT                            │
│                      Claude (AI)                             │
│                                                              │
│  Reads the messy text and calls a structured tool to return  │
│  typed JSON fields: patient name, date of birth, health card │
│  number, reason for referral, urgency, safety concerns, etc. │
│  Automatically corrects OCR artefacts and abbreviations.     │
└──────────────────────────┬──────────────────────────────────┘
                           │  structured fields
                           ▼
┌─────────────────────────────────────────────────────────────┐
│                  STEP 2 — ENRICH                             │
│                      Epic EHR Lookup                         │
│                                                              │
│  Looks up the patient by health card number.                 │
│  Returns existing records, open referrals, visit history.    │
│  Also verifies that the referring provider is registered.    │
└──────────────────────────┬──────────────────────────────────┘
                           │  patient context
                           ▼
┌─────────────────────────────────────────────────────────────┐
│                  STEP 3 — DECIDE                             │
│                      Claude (AI)                             │
│                                                              │
│  Reviews the structured extraction + Epic context together   │
│  with the team's service catalog (what it accepts, what it   │
│  delegates, urgency criteria).  Returns a disposition with   │
│  plain-language rationale and concrete action items.         │
└────────────────┬─────────────────────┬───────────────────────┘
                 │                     │
    ┌────────────▼──────────┐ ┌────────▼─────────────┐
    │  DO IT (Urgent)       │ │  DELETE               │
    │  DO IT (Routine)      │ │  (duplicate, adult,   │
    │  DELEGATE ──────────► │ │   out-of-scope, etc.) │
    └───────────────────────┘ └──────────────────────┘
```

### The Four Disposition Buckets

| Decision | When to use | Example |
|---|---|---|
| **Do It — Urgent** | Active safety risk present | Self-harm disclosed, suicidal ideation |
| **Do It — Routine** | In-scope, no immediacy | New anxiety and depression assessment |
| **Delegate** | Real concern, but wrong service | Adult patient → adult mental health |
| **Delete** | Cannot / should not be processed | Duplicate, out of age range, incomplete |

---

## Sample Referrals Included

Five realistic scenarios that exercise every decision path:

| # | Source | Patient | Expected Result |
|---|--------|---------|-----------------|
| 1 | Web form | 14-year-old, anxiety + depression | Do It — Routine |
| 2 | Fax (with OCR noise) | 16-year-old, self-harm disclosed | Do It — Urgent |
| 3 | Email narrative | 28-year-old adult, PTSD | Delegate → adult MH services |
| 4 | Web form | Duplicate submission | Delete — Duplicate |
| 5 | Fax | 9-year-old, learning difficulty | Delegate → school board |

Samples 2 and 5 deliberately include OCR artefacts (`'l'` instead of `'1'`, `'O'` instead of `'0'`) to show that the AI handles real-world fax quality gracefully.

---

## Project Structure

```
messy-referrals/
├── demo.py                      ← Run this to see it all in action
├── requirements.txt
├── .env.example                 ← Copy to .env and add your API key
└── src/
    ├── epic_store.py            ← Mock Epic EHR (patients, providers, service catalog)
    ├── referral_samples.py      ← The five sample referral documents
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

### 3. Run the demo

```bash
# Process all five sample referrals
python demo.py

# Process only sample #2 (the urgent fax)
python demo.py --sample 2

# Disable colour if your terminal does not support ANSI codes
python demo.py --no-color
```

---

## The Epic Integration (Mock)

`src/epic_store.py` simulates the Epic EHR.  In a real deployment these two
lookups would call **Epic's FHIR R4 API**:

| What we look up | Real Epic FHIR endpoint |
|---|---|
| Patient by health card | `POST /Patient/$match` |
| Referring provider | `GET /Practitioner?identifier=<cpso>` |
| Existing open referrals | `GET /ServiceRequest?patient=<mrn>&status=active` |

The mock store contains four patients (one with an existing open referral, one
not yet in Epic), four referring providers, and a service catalog that defines
exactly what the team accepts, what it delegates, and how it grades urgency.

---

## How the AI Prompts Work

### Step 1 — Structured Extraction

Claude is given the raw referral text and asked to call a **tool**
(`extract_referral_data`) whose schema defines the exact fields we need.
Using tool use — rather than asking for free-text JSON — means:

- The output is always typed and validated by the schema.
- Claude knows it must populate every required field before returning.
- Calling code can trust the structure without brittle string parsing.

### Step 3 — Disposition Reasoning

Claude receives three inputs at once:

1. The structured extraction from Step 1
2. The Epic patient record (or a "not found" note)
3. The full service catalog (age range, in-scope list, out-of-scope list, urgency criteria, delegation targets)

The service catalog is injected directly into the system prompt so Claude acts
as a knowledgeable triage coordinator rather than a generic assistant.  The
disposition JSON schema (with `null`-able `delegate_to` and `duplicate_of`
fields) keeps the output consistent across all five cases.

---

## Extending This Demo

| Extension | What to change |
|---|---|
| Real Epic | Replace `src/epic_store.py` with actual FHIR API calls |
| Fax ingestion | Add an OCR step (e.g. AWS Textract, Azure Document Intelligence) before `process_referral()` |
| Web form intake | POST a form submission directly to `process_referral()` |
| Execute actions | Instead of printing action items, create the Epic `ServiceRequest`, send a task to the triage queue, or fire a notification |
| Audit trail | Persist each `ReferralDecision` to a database for compliance review |
| Streaming UI | Wrap `process_referral()` in a FastAPI endpoint and stream steps to a dashboard |
