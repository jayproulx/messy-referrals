#!/usr/bin/env python3
"""
Messy Referrals Demo
====================
Run AI-assisted processing on sample healthcare referrals and print the results.

Usage:
    python demo.py               # Process all 5 sample referrals
    python demo.py --sample 2    # Process only sample #2 (1-indexed)
    python demo.py --no-color    # Disable terminal colour output
"""

import argparse
import os
import sys
import textwrap

import anthropic
from dotenv import load_dotenv

from src.referral_processor import process_referral, ReferralDecision, Disposition
from src.referral_samples import SAMPLES

load_dotenv()

# ── Terminal formatting ───────────────────────────────────────────────────────

_C = {
    Disposition.DO_IT_URGENT:  "\033[91m",   # bright red
    Disposition.DO_IT_ROUTINE: "\033[92m",   # bright green
    Disposition.DELEGATE:      "\033[93m",   # yellow
    Disposition.DELETE:        "\033[90m",   # grey
    "reset":                   "\033[0m",
    "bold":                    "\033[1m",
    "dim":                     "\033[2m",
}

_LABELS = {
    Disposition.DO_IT_URGENT:  "DO IT — URGENT",
    Disposition.DO_IT_ROUTINE: "DO IT — ROUTINE",
    Disposition.DELEGATE:      "DELEGATE",
    Disposition.DELETE:        "DELETE",
}


def _c(key: str, text: str, use_color: bool) -> str:
    if not use_color:
        return text
    return f"{_C[key]}{text}{_C['reset']}"


def _wrap(text: str, indent: int = 2, width: int = 63) -> str:
    prefix = " " * indent
    return textwrap.fill(text, width=width, initial_indent=prefix, subsequent_indent=prefix)


# ── Output helpers ────────────────────────────────────────────────────────────

def print_banner(use_color: bool) -> None:
    line = "=" * 65
    title = "MESSY REFERRALS — AI-Assisted Referral Processing Demo"
    print()
    print(_c("bold", line, use_color))
    print(_c("bold", f"  {title}", use_color))
    print(_c("bold", line, use_color))
    print()
    print(textwrap.dedent("""\
    Incoming referrals arrive as faxes, web forms, and emails — each in
    a different format.  This demo shows a three-step AI pipeline that
    reads the messy raw text, looks up the patient in Epic, and decides
    what to do: accept it, delegate it, or discard it.
    """))


def print_result(index: int, total: int, result: ReferralDecision, use_color: bool) -> None:
    disp = result.disposition
    e = result.extracted

    print(_c("dim", "─" * 65, use_color))
    header = f"  REFERRAL #{index}/{total}  [{result.source_type.upper()}]"
    print(_c("bold", header, use_color))
    print(_c("dim", "─" * 65, use_color))

    # ── Extracted fields ──────────────────────────────────────────────────────
    print("\n  STEP 1 — EXTRACTED FROM DOCUMENT")
    if e.patient_name:
        age_str = f", age {e.patient_age}" if e.patient_age else ""
        print(f"    Patient    : {e.patient_name}{age_str}")
    if e.health_card_number:
        print(f"    Health Card: {e.health_card_number}")
    if e.referring_provider_name:
        print(f"    Referred by: {e.referring_provider_name}")
    print(f"    Urgency    : {e.urgency}")
    if e.safety_concerns:
        print(_c("DO_IT_URGENT", "    ⚠  SAFETY CONCERN FLAGGED", use_color))
    print(f"    Reason     :")
    print(_wrap(e.reason_for_referral, indent=6))
    if e.current_medications:
        print(f"    Medications: {', '.join(e.current_medications)}")

    # ── Epic lookup ───────────────────────────────────────────────────────────
    print("\n  STEP 2 — EPIC LOOKUP")
    if result.epic_patient:
        p = result.epic_patient
        print(f"    Patient    : Found — MRN {p['mrn']}  ({p.get('name', '?')})")
        for ref in p.get("open_referrals", []):
            print(f"    Open ref   : {ref['referral_id']} — {ref['reason']} [{ref['status']}]")
    else:
        print("    Patient    : Not found in Epic")

    if result.epic_provider:
        pv = result.epic_provider
        print(f"    Provider   : Found — {pv['name']} ({pv['practice']}) [{pv['status']}]")
    else:
        print("    Provider   : Not found in Epic")

    # ── Decision ──────────────────────────────────────────────────────────────
    label = _LABELS[disp]
    print(f"\n  STEP 3 — DECISION: {_c(disp, label, use_color)}")
    if result.delegate_to:
        print(f"    Forward to : {result.delegate_to}")
    if result.duplicate_of:
        print(f"    Duplicate  : {result.duplicate_of}")
    print(f"\n    Rationale  :")
    print(_wrap(result.rationale, indent=6))
    if result.action_items:
        print(f"\n    Next steps :")
        for item in result.action_items:
            print(_wrap(f"• {item}", indent=6))

    print()


# ── Entry point ───────────────────────────────────────────────────────────────

def main() -> None:
    parser = argparse.ArgumentParser(
        description="Process sample healthcare referrals through the AI pipeline."
    )
    parser.add_argument(
        "--sample",
        type=int,
        metavar="N",
        help="Process only sample N (1-indexed). Omit to process all.",
    )
    parser.add_argument(
        "--no-color",
        action="store_true",
        help="Disable ANSI colour output.",
    )
    args = parser.parse_args()
    use_color = not args.no_color and sys.stdout.isatty()

    api_key = os.getenv("ANTHROPIC_API_KEY")
    if not api_key:
        print("Error: ANTHROPIC_API_KEY is not set.")
        print("Copy .env.example to .env and add your key, or export it in your shell.")
        sys.exit(1)

    client = anthropic.Anthropic(api_key=api_key)

    if args.sample is not None:
        idx = args.sample - 1
        if idx < 0 or idx >= len(SAMPLES):
            print(f"Error: --sample must be between 1 and {len(SAMPLES)}.")
            sys.exit(1)
        samples_to_run = [SAMPLES[idx]]
        start_index = args.sample
    else:
        samples_to_run = SAMPLES
        start_index = 1

    print_banner(use_color)
    print(f"  Processing {len(samples_to_run)} referral(s)...\n")

    for offset, sample in enumerate(samples_to_run):
        index = start_index + offset
        total = len(SAMPLES) if args.sample is None else args.sample
        label = f"[{index}/{len(SAMPLES)}] {sample.description}"
        print(_c("dim", label, use_color))

        try:
            result = process_referral(
                sample_name=sample.name,
                source_type=sample.source_type,
                raw_text=sample.raw_text,
                client=client,
            )
            print_result(index, len(SAMPLES), result, use_color)
        except Exception as exc:
            print(f"  ERROR: {exc}\n")

    print(_c("dim", "=" * 65, use_color))
    print("  Demo complete.")
    print(_c("dim", "=" * 65, use_color))
    print()


if __name__ == "__main__":
    main()
