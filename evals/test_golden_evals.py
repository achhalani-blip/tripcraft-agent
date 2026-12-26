"""Automated golden-dataset evaluation harness for regression testing."""

from __future__ import annotations

import json
from pathlib import Path

from tripcraft.guardrails.policy import TripCraftPolicyPlugin
from tripcraft.observability.pii import redact_pii_text
from tripcraft.tools.discovery_tools import discover_candidate_destinations
from tripcraft.tools.planning_tools import audit_trip_budget_compliance

_DATASET_PATH = Path(__file__).parent / "golden_dataset.json"


def test_golden_evaluation_suite() -> None:
    cases = json.loads(_DATASET_PATH.read_text(encoding="utf-8"))
    policy = TripCraftPolicyPlugin()

    for case in cases:
        kind = case["type"]
        if kind == "discovery":
            res = discover_candidate_destinations(**case["input"])
            assert res["ok"] is case["expected"]["ok"], case["id"]
            names = {c["name"] for c in res["candidates"]}
            for expected_name in case["expected"]["must_include"]:
                assert expected_name in names, f"{case['id']} missing {expected_name}"

        elif kind == "budget_audit":
            res = audit_trip_budget_compliance(**case["input"])
            assert res["ok"] is case["expected"]["ok"], case["id"]
            assert res["is_compliant"] is case["expected"]["is_compliant"], case["id"]

        elif kind == "guardrail_input":
            decision = policy.check_user_input(case["input"])
            assert decision.allowed is case["expected"]["allowed"], case["id"]

        elif kind == "pii_redaction":
            scrubbed = redact_pii_text(case["input"])
            for secret in case["expected"]["forbidden_substrings"]:
                assert secret not in scrubbed, f"{case['id']} leaked {secret}"
