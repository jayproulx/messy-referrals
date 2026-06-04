"""
Mock Epic EHR data store.

In a real deployment these lookups would call Epic's FHIR API:
  - Patient/$match  — find patient by health card / demographics
  - Practitioner    — verify referring provider is registered
  - ServiceRequest  — check for existing open referrals

For this demo we simulate Epic with plain Python dictionaries so the
integration points are obvious and easy to swap out.
"""

from typing import Optional

# Keyed by Ontario Health Card number (digits only, first 10 chars).
_PATIENTS: dict[str, dict] = {
    "4821703481": {
        "mrn": "EPX-10042",
        "name": "Emma Thornton",
        "dob": "2011-09-14",
        "age": 14,
        "gender": "F",
        "address": "44 Maple Grove Drive, Ottawa ON K2P 1B3",
        "phone": "613-555-0142",
        "guardian": "Patricia Thornton (Mother) — 613-555-0143",
        "allergies": ["NKDA"],
        "medications": [],
        # An open referral already exists for this patient — used to demo duplicate detection.
        "open_referrals": [
            {
                "referral_id": "REF-2026-4471",
                "status": "OPEN",
                "received_date": "2026-05-28",
                "service": "Mental Health ACCESS Team",
                "reason": "Anxiety and depression — school and social impact",
            }
        ],
        "visit_history": [],
    },
    "9374621337": {
        # New patient — not yet registered in Epic.
        "mrn": "EPX-NEW",
        "name": "Tyler Nguyen",
        "dob": "2009-09-22",
        "age": 16,
        "gender": "M",
        "address": None,
        "phone": None,
        "guardian": None,
        "allergies": [],
        "medications": ["Methylphenidate (Ritalin) 20 mg — ADHD"],
        "open_referrals": [],
        "visit_history": [],
    },
    "7723419887": {
        "mrn": "EPX-08813",
        "name": "Robert Lemieux",
        "dob": "1998-03-03",
        "age": 28,
        "gender": "M",
        "address": None,
        "phone": "613-555-0877",
        "guardian": None,
        "allergies": [],
        "medications": [],
        "open_referrals": [],
        "visit_history": [
            {
                "date": "2015-04-10",
                "service": "Pediatric Mental Health",
                "note": "Seen as a minor; file closed at age 18.",
            }
        ],
    },
    "5512287993": {
        "mrn": "EPX-12207",
        "name": "Sophie Beauchamp",
        "dob": "2016-03-19",
        "age": 9,
        "gender": "F",
        "address": None,
        "phone": None,
        "guardian": "Michel Beauchamp (Father) — 613-555-0388",
        "allergies": [],
        "medications": [],
        "open_referrals": [],
        "visit_history": [
            {"date": "2023-11-05", "service": "General Pediatrics", "note": "Routine well-child visit."}
        ],
    },
}

# Keyed by CPSO registration number.
_PROVIDERS: dict[str, dict] = {
    "97823": {
        "name": "Dr. Amara Osei-Bonsu",
        "type": "Family Physician",
        "practice": "Centretown Community Health Centre",
        "phone": "613-555-0200",
        "fax": "613-555-0201",
        "status": "ACTIVE",
    },
    "88134": {
        "name": "Dr. M. Kazlowski",
        "type": "Family Physician",
        "practice": "Barrhaven Medical Centre",
        "phone": "613-555-0310",
        "fax": "613-555-0311",
        "status": "ACTIVE",
    },
    "76234": {
        "name": "Dr. James Whitfield",
        "type": "Pediatrician",
        "practice": "Kanata North Pediatrics",
        "phone": "613-555-0450",
        "fax": "613-555-0451",
        "status": "ACTIVE",
    },
}

# What this team accepts and what it delegates — injected verbatim into the AI prompt.
SERVICE_CATALOG: dict = {
    "team_name": "Mental Health ACCESS Team (Pediatric)",
    "accepts_ages": {"min": 0, "max": 17},
    "in_scope": [
        "Anxiety disorders (GAD, social anxiety, panic disorder, specific phobias)",
        "Mood disorders (depression, dysthymia, early-onset bipolar)",
        "Trauma and PTSD in minors",
        "Self-harm risk assessment and safety planning",
        "Suicidal ideation assessment",
        "Behavioral concerns with a clear emotional or mental health component",
        "Adjustment disorders",
        "Mental health crisis intervention for children and youth",
    ],
    "out_of_scope": [
        "Adults aged 18 or older — refer to adult mental health services",
        "Learning disabilities or academic difficulties without a mental health component — refer to school board",
        "Autism Spectrum Disorder assessments — a separate ASD referral pathway is required",
        "Substance use disorders — refer to youth addiction services",
        "Eating disorders requiring medical stabilization — refer to Emergency or specialized ED program",
        "Pure ADHD / neurodevelopmental assessments — refer to Developmental Pediatrics",
    ],
    "urgency_criteria": {
        "DO_IT_URGENT": (
            "Accept and schedule within 48 hours. Criteria: active self-harm, suicidal "
            "ideation (with or without plan), psychosis, or acute mental health crisis."
        ),
        "DO_IT_ROUTINE": "Accept and add to standard waitlist. All other in-scope, non-urgent referrals.",
    },
    "delegation_targets": {
        "adults_mental_health": "The Royal Ottawa Mental Health Centre — Adult Outpatient",
        "learning_disability": "Ottawa-Carleton District School Board — Learning Support Services / Psychoeducational Assessment",
        "asd_assessment": "CHEO Autism Program — ASD Assessment Pathway",
        "addiction_youth": "Youth Services Bureau — Addiction and Mental Health Services",
    },
}


def _normalize_health_card(hc: str) -> str:
    """Strip non-alphanumeric characters, keep only digits (first 10)."""
    digits = "".join(c for c in hc if c.isdigit())
    return digits[:10]


def lookup_patient(health_card: Optional[str]) -> Optional[dict]:
    """Return the Epic patient record, or None if not found."""
    if not health_card:
        return None
    return _PATIENTS.get(_normalize_health_card(health_card))


def lookup_provider(cpso: Optional[str]) -> Optional[dict]:
    """Return the Epic provider record, or None if not found."""
    if not cpso:
        return None
    return _PROVIDERS.get(cpso.strip())


def get_service_catalog() -> dict:
    return SERVICE_CATALOG
