"""
Sample messy referrals representing real-world input variety.

Each sample comes from a different source channel with its own quirks:
  - web_form  : structured template but free-text fields and occasional form artifacts
  - fax_ocr   : OCR-processed fax with character substitution errors (e.g. 'l'→'1', 'O'→'0')
  - email     : informal narrative with clinical abbreviations and no fixed structure

These five samples are designed to exercise every disposition path:
  DO_IT_URGENT, DO_IT_ROUTINE, DELEGATE, and DELETE.
"""

from dataclasses import dataclass


@dataclass
class ReferralSample:
    name: str
    source_type: str   # "web_form" | "fax_ocr" | "email"
    description: str   # one-line label for demo output
    raw_text: str


SAMPLES: list[ReferralSample] = [
    # ── 1. Clear web-form referral — expect DO_IT_ROUTINE ─────────────────────
    ReferralSample(
        name="web_form_anxiety_depression",
        source_type="web_form",
        description="Web form — 14-year-old, anxiety + depression (routine accept)",
        raw_text="""\
=== REFERRAL SUBMISSION — MENTAL HEALTH ACCESS TEAM ===
Submitted: 2026-05-28  |  Form ID: WF-2026-4471

PATIENT INFORMATION
Name:             Emma Thornton
Date of Birth:    2011-09-14
Age:              14
Ontario Health Card: 4821-703-481-XX
Address:          44 Maple Grove Drive, Ottawa ON  K2P 1B3
Phone (Home):     613-555-0142
Guardian Name:    Patricia Thornton (Mother)
Guardian Phone:   613-555-0143

REFERRING PROVIDER
Name:    Dr. Amara Osei-Bonsu
Practice: Centretown Community Health Centre
Phone:   613-555-0200
Fax:     613-555-0201
CPSO#:   97823

REASON FOR REFERRAL
Emma has been experiencing persistent low mood and anxiety for approximately
8 months. She has withdrawn from her friend group and stopped attending
volleyball, which she previously loved. GPA dropped from A to C range.
Tearful episodes most days. PHQ-9 score: 16 (moderate depression).
GAD-7 score: 12 (moderate anxiety). No current SI. Supportive family.
Previous trial of CBT through school counselor (limited sessions only —
waitlist for further sessions is 6 months).

CURRENT MEDICATIONS: None
ALLERGIES: NKDA
URGENCY: Routine
CONSENT OBTAINED: Yes — verbal consent from patient and parent on 2026-05-27\
""",
    ),

    # ── 2. Fax OCR — urgent self-harm — expect DO_IT_URGENT ───────────────────
    ReferralSample(
        name="fax_ocr_urgent_self_harm",
        source_type="fax_ocr",
        description="Fax OCR — 16-year-old, self-harm disclosed (urgent, with OCR noise)",
        raw_text="""\
*** FAXED REFERRAL — PLEASE PROCESS URGENTLY ***
From: Dr. M. Kazlowski  |  Barrhaven Medical Ctr  |  Fax 6l3-555-O3lO
To:   ACCESS Team        |  Date: 05/30/2026

RE: Tyler Nguyen     DOB: O9/22/2OO9     HC: 9374-621-337-HN

Tyler is a l6yo male referred urgently. His mother discovered cuts on h1s
forearms last week — Tyler disclosed this has been happening for ~3 months.
He denies suicidal ideation currently but expressed "not wanting to be here
anymore" in session today. Parents are engaged and have secured the home
(all sharp objects and medications locked away). Tyler agreed to come in today
and consented to this referral.

No prior psych hx. Currently taking Ritall n 20mg for ADHD (dx age l2).
Referred initially by school counsellor, then escalated to me.

URGENT PLEASE — family is available to book appt immediately
Dr. M. Kazlowski  |  CPSO 88134  |  613-555-0310\
""",
    ),

    # ── 3. Email narrative — adult patient — expect DELEGATE ──────────────────
    ReferralSample(
        name="email_adult_ptsd_wrong_service",
        source_type="email",
        description="Email — 28-year-old adult, PTSD (wrong service — delegate to adult MH)",
        raw_text="""\
Subject: Referral — Robert Lemieux, PTSD

Good morning,

I'm hoping you can see my patient, Robert Lemieux (DOB: March 3, 1998 —
he's 28 years old). Robert has been struggling with PTSD symptoms following
a motor vehicle accident in 2024. He completed a short course of CBT with
his GP but has not been able to access specialized trauma treatment in the
community. He is a highly motivated patient and would benefit from EMDR or
Prolonged Exposure therapy.

I'm aware your team typically serves children and youth, but I'm reaching out
given your strong reputation in trauma care and because Robert was previously
seen by your service as a minor (circa 2015).

Patient details:
  Health Card: 7723-419-887-YJ
  Phone: 613-555-0877

Please advise whether you can assist, or direct us to the appropriate resource.

Many thanks,
Dr. Priya Sundaram, MD CCFP
Nepean Family Health Team
613-555-0390\
""",
    ),

    # ── 4. Web form — duplicate submission — expect DELETE ────────────────────
    ReferralSample(
        name="web_form_duplicate",
        source_type="web_form",
        description="Web form — duplicate submission for Emma Thornton (already open in Epic)",
        raw_text="""\
ONLINE REFERRAL FORM — MENTAL HEALTH ACCESS TEAM
Submitted: 2026-06-01

PATIENT
Name:          Emma Thornton
Date of Birth: September 14, 2011
Health Card:   4821703481XX

REASON FOR REFERRAL
Teenager struggling with depression and anxiety, affecting school performance
and social functioning. Patient and family are motivated for treatment.
Referral originally submitted by Dr. Osei-Bonsu from Centretown CHC.

REFERRING PHYSICIAN
Dr. A. Osei-Bonsu
Centretown Community Health Centre
613-555-0200

Front desk note: Patient's mother called to flag that this form may have been
submitted a second time due to a website error on May 28th. Please check.\
""",
    ),

    # ── 5. Fax — learning disability, no MH component — expect DELEGATE ───────
    ReferralSample(
        name="fax_learning_disability_no_mh",
        source_type="fax_ocr",
        description="Fax — 9-year-old, learning disability (no mental health component — delegate)",
        raw_text="""\
REFERRAL REQUEST
To:   Mental Health Access Team
From: Dr. James Whitfield, Kanata North Pediatrics
      Tel: 613-555-0450  |  Fax: 613-555-0451  |  CPSO: 76234

Patient:    Sophie Beauchamp
DOB:        March 19, 2016  (age 9)
Hlth Card:  5512-287-993-KL
Parent:     Michel Beauchamp (father)  —  613-555-0388

CLINICAL SUMMARY:
Sophie is significantly behind grade level — reading and writing approximately
2 years delayed. Her teacher and parents are concerned about a possible
learning disability. She shows frustration-based emotional outbursts at
school (1-2 per week), which both the teacher and parents attribute directly
to her academic struggles.

No history of mood disorder, anxiety disorder, trauma, or behavioural
concerns outside of school. Happy, engaged, and sociable child at home
and with peers. Normal affect and mood observed in today's clinic visit.

REQUESTING: Assessment and support for academic and emotional concerns.

Thank you,
Dr. James Whitfield\
""",
    ),
]
