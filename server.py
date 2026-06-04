#!/usr/bin/env python3
"""
Web UI server for the Messy Referrals demo.

Serves a single-page HTML interface and streams each processing step back
to the browser via Server-Sent Events (SSE) so the user watches the pipeline
run live: Extract → Enrich → Decide.

Run:   python server.py
Open:  http://localhost:5000

Note on OCR: in this demo we feed raw text to Claude. In production you can
skip a traditional OCR engine entirely — pass the fax image directly to
Claude's vision API. The model understands document structure and medical
context, so it corrects ambiguous characters far more reliably than a
generic character-recognition engine.
"""

import json
import os
import sys

import anthropic
from dotenv import load_dotenv
from flask import Flask, Response, jsonify, send_from_directory, stream_with_context

from src.referral_processor import (
    determine_disposition,
    extract_referral_data,
    lookup_epic_context,
)
from src.referral_samples import SAMPLES

load_dotenv()

app = Flask(__name__, static_folder="ui")


@app.route("/")
def index():
    return send_from_directory("ui", "index.html")


@app.route("/api/samples")
def list_samples():
    return jsonify([
        {
            "id": i,
            "name": s.name,
            "source_type": s.source_type,
            "description": s.description,
            "raw_text": s.raw_text,
        }
        for i, s in enumerate(SAMPLES)
    ])


@app.route("/api/process/<int:sample_id>")
def process_sample(sample_id: int):
    """
    Stream referral processing as Server-Sent Events.

    Each pipeline step emits two messages:
      {step, status:"running"}           — step has started
      {step, status:"done", ...results}  — step finished with data
    """
    if sample_id < 0 or sample_id >= len(SAMPLES):
        return jsonify({"error": "Invalid sample ID"}), 404

    api_key = os.getenv("ANTHROPIC_API_KEY")
    if not api_key:
        return jsonify({"error": "ANTHROPIC_API_KEY is not set"}), 500

    sample = SAMPLES[sample_id]

    def sse(payload: dict) -> str:
        return f"data: {json.dumps(payload)}\n\n"

    def generate():
        client = anthropic.Anthropic(api_key=api_key)
        try:
            # ── Step 1: Extract ──────────────────────────────────────────────
            yield sse({"step": 1, "status": "running"})
            extracted = extract_referral_data(sample.raw_text, client)
            yield sse({
                "step": 1,
                "status": "done",
                "data": {
                    k: v for k, v in vars(extracted).items()
                    if v is not None and v != [] and v != ""
                },
            })

            # ── Step 2: Enrich ───────────────────────────────────────────────
            yield sse({"step": 2, "status": "running"})
            epic_patient, epic_provider = lookup_epic_context(extracted)
            yield sse({
                "step": 2,
                "status": "done",
                "patient": epic_patient,
                "provider": epic_provider,
            })

            # ── Step 3: Decide ───────────────────────────────────────────────
            yield sse({"step": 3, "status": "running"})
            disposition, rationale, action_items, delegate_to, duplicate_of = (
                determine_disposition(extracted, epic_patient, epic_provider, client)
            )
            yield sse({
                "step": 3,
                "status": "done",
                "disposition": disposition.value,
                "rationale": rationale,
                "action_items": action_items,
                "delegate_to": delegate_to,
                "duplicate_of": duplicate_of,
            })

            yield sse({"step": "complete"})

        except Exception as exc:
            yield sse({"step": "error", "message": str(exc)})

    return Response(
        stream_with_context(generate()),
        mimetype="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


if __name__ == "__main__":
    if not os.getenv("ANTHROPIC_API_KEY"):
        print("Error: ANTHROPIC_API_KEY is not set.")
        print("Copy .env.example to .env and add your key, then run again.")
        sys.exit(1)
    print("Starting Messy Referrals demo — open http://localhost:5000")
    app.run(debug=False, port=5000, threaded=True)
