"""
AI-assisted referral processing pipeline.

Three steps, each clearly separated so they can be tested or replaced independently:

  Step 1 — Extract
    Claude reads the raw referral text (fax OCR, web form, email) and calls a
    structured tool to return typed JSON fields.  Tool use guarantees a structured
    response even from messy narrative input; Claude also corrects obvious OCR
    artifacts (e.g. 'l6yo' → age 16, 'O9/22' → '09/22').

  Step 2 — Enrich
    We look up the patient and referring provider in the Epic mock store using
    the health card number and CPSO number extracted in Step 1.

  Step 3 — Decide
    Claude receives the structured extraction plus the Epic context and the full
    service catalog, then reasons over all three to return a disposition with a
    plain-language rationale and concrete action items.
"""

import json
from dataclasses import dataclass, field
from enum import Enum
from typing import Optional

import anthropic

from src.epic_store import lookup_patient, lookup_provider, get_service_catalog


# ── Data models ───────────────────────────────────────────────────────────────

class Disposition(str, Enum):
    DO_IT_URGENT = "DO_IT_URGENT"
    DO_IT_ROUTINE = "DO_IT_ROUTINE"
    DELEGATE = "DELEGATE"
    DELETE = "DELETE"


@dataclass
class ExtractedReferral:
    """Structured data pulled from the raw referral document by Claude."""
    patient_name: Optional[str] = None
    patient_dob: Optional[str] = None
    patient_age: Optional[int] = None
    health_card_number: Optional[str] = None
    referring_provider_name: Optional[str] = None
    referring_provider_cpso: Optional[str] = None
    referring_provider_phone: Optional[str] = None
    reason_for_referral: str = ""
    clinical_notes: Optional[str] = None
    urgency: str = "unknown"
    current_medications: list[str] = field(default_factory=list)
    safety_concerns: bool = False


@dataclass
class ReferralDecision:
    """Final output of the pipeline for one referral."""
    sample_name: str
    source_type: str
    extracted: ExtractedReferral
    epic_patient: Optional[dict]
    epic_provider: Optional[dict]
    disposition: Disposition
    rationale: str
    action_items: list[str]
    delegate_to: Optional[str] = None
    duplicate_of: Optional[str] = None


# ── Step 1: Extract ───────────────────────────────────────────────────────────

# Claude will be forced to call this tool, guaranteeing structured output.
_EXTRACTION_TOOL: dict = {
    "name": "extract_referral_data",
    "description": (
        "Extract structured patient and clinical data from a referral document. "
        "Correct obvious OCR errors (e.g. digit '1' written as letter 'l', "
        "digit '0' written as letter 'O'). Normalize dates to YYYY-MM-DD."
    ),
    "input_schema": {
        "type": "object",
        "properties": {
            "patient_name": {"type": "string"},
            "patient_dob": {
                "type": "string",
                "description": "Date of birth normalized to YYYY-MM-DD",
            },
            "patient_age": {"type": "integer"},
            "health_card_number": {
                "type": "string",
                "description": "Ontario Health Card number — digits and letters only, no dashes",
            },
            "referring_provider_name": {"type": "string"},
            "referring_provider_cpso": {
                "type": "string",
                "description": "CPSO registration number, digits only",
            },
            "referring_provider_phone": {"type": "string"},
            "reason_for_referral": {
                "type": "string",
                "description": "Chief complaint or referral reason in plain language",
            },
            "clinical_notes": {
                "type": "string",
                "description": "Relevant clinical history, validated scores, or context",
            },
            "urgency": {
                "type": "string",
                "enum": ["urgent", "routine", "unknown"],
            },
            "current_medications": {
                "type": "array",
                "items": {"type": "string"},
            },
            "safety_concerns": {
                "type": "boolean",
                "description": "True if self-harm, suicidal ideation, or an active safety concern is mentioned",
            },
        },
        "required": ["reason_for_referral", "urgency", "safety_concerns"],
    },
}


def extract_referral_data(raw_text: str, client: anthropic.Anthropic) -> ExtractedReferral:
    """Step 1 — Ask Claude to parse the messy document into structured fields."""
    response = client.messages.create(
        model="claude-opus-4-8",
        max_tokens=1024,
        system=(
            "You are a healthcare data extraction assistant. "
            "Extract structured information accurately from referral documents, "
            "even when the source has OCR errors, clinical abbreviations, or "
            "inconsistent formatting. Correct obvious OCR artefacts before "
            "populating each field."
        ),
        tools=[_EXTRACTION_TOOL],
        # Force the tool call so we always get structured output.
        tool_choice={"type": "tool", "name": "extract_referral_data"},
        messages=[
            {
                "role": "user",
                "content": f"Extract the referral data from this document:\n\n{raw_text}",
            }
        ],
    )

    tool_use = next(b for b in response.content if b.type == "tool_use")
    data: dict = tool_use.input
    return ExtractedReferral(
        patient_name=data.get("patient_name"),
        patient_dob=data.get("patient_dob"),
        patient_age=data.get("patient_age"),
        health_card_number=data.get("health_card_number"),
        referring_provider_name=data.get("referring_provider_name"),
        referring_provider_cpso=data.get("referring_provider_cpso"),
        referring_provider_phone=data.get("referring_provider_phone"),
        reason_for_referral=data.get("reason_for_referral", ""),
        clinical_notes=data.get("clinical_notes"),
        urgency=data.get("urgency", "unknown"),
        current_medications=data.get("current_medications", []),
        safety_concerns=data.get("safety_concerns", False),
    )


# ── Step 2: Enrich ────────────────────────────────────────────────────────────

def lookup_epic_context(
    extracted: ExtractedReferral,
) -> tuple[Optional[dict], Optional[dict]]:
    """Step 2 — Cross-reference extracted fields against the Epic mock store."""
    patient = lookup_patient(extracted.health_card_number)
    provider = lookup_provider(extracted.referring_provider_cpso)
    return patient, provider


# ── Step 3: Decide ────────────────────────────────────────────────────────────

_DISPOSITION_SYSTEM = """\
You are a triage coordinator for a children's mental health ACCESS team.
Review each referral and decide exactly what to do with it.

The service catalog below defines what this team accepts, what it delegates,
and its urgency criteria.  Apply the catalog strictly.

SERVICE CATALOG:
{service_catalog}

DISPOSITION OPTIONS — choose exactly one:
  DO_IT_URGENT  — Accept; schedule within 48 hours. Use when an active safety
                  concern is present (self-harm, suicidal ideation, crisis).
  DO_IT_ROUTINE — Accept; add to the standard waitlist. In-scope, no immediacy.
  DELEGATE      — Real concern, wrong service. Specify which service to send it to.
  DELETE        — Do not process. Use for: duplicates already open in Epic,
                  patients outside the accepted age range, concerns clearly
                  out of scope with no safety risk, or critically incomplete forms.

Respond with valid JSON and nothing else:
{{
  "disposition": "DO_IT_URGENT|DO_IT_ROUTINE|DELEGATE|DELETE",
  "rationale": "One to three clear sentences explaining the decision.",
  "action_items": ["Concrete next step 1", "Concrete next step 2"],
  "delegate_to": "Service name if DELEGATE, otherwise null",
  "duplicate_of": "Referral ID or description if DELETE due to duplicate, otherwise null"
}}
"""


def determine_disposition(
    extracted: ExtractedReferral,
    epic_patient: Optional[dict],
    epic_provider: Optional[dict],
    client: anthropic.Anthropic,
) -> tuple[Disposition, str, list[str], Optional[str], Optional[str]]:
    """Step 3 — Ask Claude to decide what to do with this referral."""
    catalog = get_service_catalog()
    system_prompt = _DISPOSITION_SYSTEM.format(
        service_catalog=json.dumps(catalog, indent=2)
    )

    # Build context message — only include non-empty fields to keep the prompt concise.
    parts = ["EXTRACTED REFERRAL DATA:"]
    extracted_dict = {
        k: v
        for k, v in vars(extracted).items()
        if v is not None and v != [] and v != ""
    }
    parts.append(json.dumps(extracted_dict, indent=2))

    if epic_patient:
        parts.append("\nEPIC PATIENT RECORD (match found):")
        parts.append(json.dumps(epic_patient, indent=2))
        if epic_patient.get("open_referrals"):
            parts.append(
                f"\nNOTE: This patient already has "
                f"{len(epic_patient['open_referrals'])} open referral(s) in Epic."
            )
    else:
        parts.append("\nEPIC PATIENT RECORD: Not found (new patient or health card mismatch).")

    if epic_provider:
        parts.append("\nEPIC PROVIDER RECORD (match found):")
        parts.append(json.dumps(epic_provider, indent=2))
    else:
        parts.append("\nEPIC PROVIDER RECORD: Not found.")

    parts.append("\nProvide your disposition decision as JSON.")

    response = client.messages.create(
        model="claude-opus-4-8",
        max_tokens=1024,
        system=system_prompt,
        messages=[{"role": "user", "content": "\n".join(parts)}],
    )

    raw = response.content[0].text.strip()
    # Strip markdown code fences if present.
    if raw.startswith("```"):
        raw = raw.split("```")[1]
        if raw.startswith("json"):
            raw = raw[4:]
        raw = raw.strip()

    decision = json.loads(raw)
    return (
        Disposition(decision["disposition"]),
        decision["rationale"],
        decision.get("action_items", []),
        decision.get("delegate_to"),
        decision.get("duplicate_of"),
    )


# ── Pipeline orchestrator ─────────────────────────────────────────────────────

def process_referral(
    sample_name: str,
    source_type: str,
    raw_text: str,
    client: anthropic.Anthropic,
) -> ReferralDecision:
    """
    Full pipeline: raw text → [extract] → [enrich from Epic] → [decide].

    Each step is a separate function so you can test, replace, or log them
    independently.
    """
    extracted = extract_referral_data(raw_text, client)
    epic_patient, epic_provider = lookup_epic_context(extracted)
    disposition, rationale, action_items, delegate_to, duplicate_of = determine_disposition(
        extracted, epic_patient, epic_provider, client
    )

    return ReferralDecision(
        sample_name=sample_name,
        source_type=source_type,
        extracted=extracted,
        epic_patient=epic_patient,
        epic_provider=epic_provider,
        disposition=disposition,
        rationale=rationale,
        action_items=action_items,
        delegate_to=delegate_to,
        duplicate_of=duplicate_of,
    )
