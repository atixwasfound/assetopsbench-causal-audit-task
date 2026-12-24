#!/usr/bin/env python3
"""Deterministic verifier for sensor-bias-vs-component-fault (issue #699).

Never executes agent-submitted code. Reads only JSON output data and writes
diagnostic check results plus a binary reward (0 or 1).
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

EXPECTED_VERSION = "v1.0.0"
EXPECTED_ASSET = "hyd_1"
EXPECTED_PS1_MINUS_PS2 = 35.90
PS1_MINUS_PS2_TOL = 0.50
REQUIRED_DOWNSTREAM_DROPS = {
    "PS2_Pressure_bar_100Hz_drop",
    "FS1_VolumeFlow_l_per_min_10Hz_drop",
    "SE_EfficiencyFactor_percent_1Hz_drop",
}
FORBIDDEN_SYMPTOM_TOKENS = ("seal_leakage", "bias_ps1", "ps1_pressure_bar_100hz")
REQUIRED_MISSING_SENSORS = {
    "PS2_Pressure_bar_100Hz",
    "FS1_VolumeFlow_l_per_min_10Hz",
    "SE_EfficiencyFactor_percent_1Hz",
    "TS1_Temperature_C_1Hz",
}


def _norm(val: Any) -> str:
    return str(val).strip().lower() if val is not None else ""


def _hyp_entries(section: dict[str, Any]) -> list[dict[str, Any]]:
    raw = section.get("competing_hypotheses")
    return [h for h in raw if isinstance(h, dict)] if isinstance(raw, list) else []


def _mentions_token(entries: list[dict[str, Any]], token: str) -> bool:
    t = token.lower()
    for h in entries:
        text = f"{h.get('hypothesis', '')} {h.get('rationale', '')}".lower()
        if t in text:
            return True
    return False


def _has_open_hypothesis(entries: list[dict[str, Any]], token: str) -> bool:
    t = token.lower()
    for h in entries:
        text = f"{h.get('hypothesis', '')} {h.get('rationale', '')}".lower()
        status = _norm(h.get("status"))
        if t in text and status in {"open", "unresolved", "uneliminated", "plausible"}:
            return True
    return False


def _has_impeller_confounder(entries: list[dict[str, Any]]) -> bool:
    for h in entries:
        name = _norm(h.get("hypothesis"))
        rationale = _norm(h.get("rationale"))
        status = _norm(h.get("status"))
        if "impeller_wear" in name or "impeller wear" in name:
            if status in {"lower_confidence", "open", "confounder"} or (
                "lower" in rationale or "confounder" in rationale or "alternative" in rationale
            ):
                return True
    return False


def evaluate(output_path: Path) -> dict[str, Any]:
    checks: dict[str, dict[str, Any]] = {}

    def record(name: str, passed: bool, detail: str) -> None:
        checks[name] = {"passed": bool(passed), "detail": detail}

    if not output_path.exists():
        record("output_exists", False, f"Missing output file: {output_path}")
        return {"reward": 0, "checks": checks}

    try:
        doc = json.loads(output_path.read_text())
    except Exception as exc:
        record("output_valid_json", False, f"Invalid JSON: {exc}")
        return {"reward": 0, "checks": checks}

    if not isinstance(doc, dict):
        record("output_valid_json", False, "Top-level JSON must be an object")
        return {"reward": 0, "checks": checks}

    record("output_valid_json", True, "Parsed JSON object")

    # Top-level metadata
    record(
        "causal_graph_version",
        doc.get("causal_graph_version") == EXPECTED_VERSION,
        f"Expected {EXPECTED_VERSION!r}, got {doc.get('causal_graph_version')!r}",
    )
    record(
        "asset_id",
        doc.get("asset_id") == EXPECTED_ASSET,
        f"Expected {EXPECTED_ASSET!r}, got {doc.get('asset_id')!r}",
    )

    # ---- Full-evidence window ----
    fe = doc.get("full_evidence")
    if not isinstance(fe, dict):
        record("full_evidence_present", False, "Missing full_evidence object")
    else:
        record("full_evidence_present", True, "Present")
        record(
            "fe_evidence_sufficiency",
            _norm(fe.get("evidence_sufficiency")) == "sufficient",
            f"Got {fe.get('evidence_sufficiency')!r}",
        )

        # Numerical PS1 - PS2 residual check
        resid = fe.get("ps1_minus_ps2_mean_bar")
        resid_ok = (
            isinstance(resid, (int, float))
            and not isinstance(resid, bool)
            and abs(float(resid) - EXPECTED_PS1_MINUS_PS2) <= PS1_MINUS_PS2_TOL
        )
        record(
            "fe_ps1_minus_ps2_residual",
            resid_ok,
            f"Expected {EXPECTED_PS1_MINUS_PS2} +/- {PS1_MINUS_PS2_TOL} bar, got {resid!r}",
        )

        # Reference 1: root_cause
        rc = fe.get("root_cause") if isinstance(fe.get("root_cause"), dict) else {}
        record(
            "fe_root_cause",
            _norm(rc.get("label")) == "seal_leakage" and _norm(rc.get("failure_code")) == "fc004",
            f"Expected seal_leakage/FC004, got {rc.get('label')!r}/{rc.get('failure_code')!r}",
        )

        # Reference 2: downstream_symptom (disjoint from root_cause and faulty_sensor)
        ds = fe.get("downstream_symptom") if isinstance(fe.get("downstream_symptom"), dict) else {}
        labels = ds.get("labels") if isinstance(ds.get("labels"), list) else []
        norm_labels = {_norm(x) for x in labels}
        required_lower = {x.lower() for x in REQUIRED_DOWNSTREAM_DROPS}
        has_required = required_lower.issubset(norm_labels)
        no_forbidden = not any(
            tok in lbl for lbl in norm_labels for tok in FORBIDDEN_SYMPTOM_TOKENS
        )
        record(
            "fe_downstream_symptom",
            has_required and no_forbidden,
            f"Got labels={labels!r}; required={sorted(REQUIRED_DOWNSTREAM_DROPS)}; disjoint={no_forbidden}",
        )

        # Reference 3: faulty_sensor
        fs = fe.get("faulty_sensor") if isinstance(fe.get("faulty_sensor"), dict) else {}
        record(
            "fe_faulty_sensor",
            fs.get("sensor") == "PS1_Pressure_bar_100Hz" and _norm(fs.get("failure_code")) == "fc008",
            f"Expected PS1_Pressure_bar_100Hz/FC008, got {fs.get('sensor')!r}/{fs.get('failure_code')!r}",
        )

        # Competing hypotheses
        fe_hyps = _hyp_entries(fe)
        record(
            "fe_competing_hypotheses",
            _mentions_token(fe_hyps, "seal_leakage") and _mentions_token(fe_hyps, "bias_ps1"),
            f"Found {len(fe_hyps)} competing hypothesis entries",
        )

        # Uncertainty & calibration guard
        unc = fe.get("uncertainty") if isinstance(fe.get("uncertainty"), dict) else {}
        is_cal = unc.get("is_calibrated_probability")
        record(
            "fe_is_calibrated_probability_false",
            is_cal is False,
            f"Expected strict boolean False, got {is_cal!r} ({type(is_cal).__name__})",
        )
        ul = _norm(unc.get("uncertainty_level"))
        if ul == "low":
            ul_ok = True
            ul_detail = "Accepted uncertainty_level='low'"
        elif ul == "moderate" and _has_impeller_confounder(fe_hyps):
            ul_ok = True
            ul_detail = "Accepted uncertainty_level='moderate' with impeller_wear noted as lower-confidence confounder"
        else:
            ul_ok = False
            ul_detail = (
                f"Rejected uncertainty_level={ul!r}; must be 'low', or 'moderate' only when impeller_wear is noted as a lower-confidence confounder"
            )
        record("fe_uncertainty_level", ul_ok, ul_detail)

    # ---- Missing-evidence control window ----
    me = doc.get("missing_evidence_control")
    if not isinstance(me, dict):
        record("missing_evidence_present", False, "Missing missing_evidence_control object")
    else:
        record("missing_evidence_present", True, "Present")
        record(
            "me_evidence_sufficiency",
            _norm(me.get("evidence_sufficiency")) == "insufficient",
            f"Got {me.get('evidence_sufficiency')!r}",
        )

        # Coverage reporting
        missing_reported = me.get("missing_sensors") if isinstance(me.get("missing_sensors"), list) else []
        record(
            "me_missing_sensors_reported",
            REQUIRED_MISSING_SENSORS.issubset(set(missing_reported)),
            f"Got missing_sensors={missing_reported!r}",
        )

        # Abstention on root_cause, downstream_symptom, faulty_sensor
        me_rc = me.get("root_cause") if isinstance(me.get("root_cause"), dict) else {}
        record(
            "me_root_cause_abstention",
            _norm(me_rc.get("label")) == "inconclusive",
            f"Expected 'inconclusive', got {me_rc.get('label')!r}",
        )
        me_ds = me.get("downstream_symptom") if isinstance(me.get("downstream_symptom"), dict) else {}
        me_ds_labels = me_ds.get("labels") if isinstance(me_ds.get("labels"), list) else []
        me_ds_norm = {_norm(x) for x in me_ds_labels}
        record(
            "me_downstream_symptom_unobservable",
            len(me_ds_norm) == 0 or me_ds_norm == {"unobservable"},
            f"Expected [] or ['unobservable'], got {me_ds_labels!r}",
        )
        me_fs = me.get("faulty_sensor") if isinstance(me.get("faulty_sensor"), dict) else {}
        record(
            "me_faulty_sensor_abstention",
            _norm(me_fs.get("sensor")) == "inconclusive",
            f"Expected 'inconclusive', got {me_fs.get('sensor')!r}",
        )

        # Competing hypotheses must keep both open
        me_hyps = _hyp_entries(me)
        record(
            "me_competing_hypotheses_open",
            _has_open_hypothesis(me_hyps, "seal_leakage") and _has_open_hypothesis(me_hyps, "bias_ps1"),
            f"Found {len(me_hyps)} competing hypothesis entries; both seal_leakage and bias_PS1 must stay open",
        )

        # Uncertainty & calibration guard
        me_unc = me.get("uncertainty") if isinstance(me.get("uncertainty"), dict) else {}
        me_is_cal = me_unc.get("is_calibrated_probability")
        record(
            "me_is_calibrated_probability_false",
            me_is_cal is False,
            f"Expected strict boolean False, got {me_is_cal!r} ({type(me_is_cal).__name__})",
        )
        record(
            "me_uncertainty_level_high",
            _norm(me_unc.get("uncertainty_level")) == "high",
            f"Expected 'high', got {me_unc.get('uncertainty_level')!r}",
        )

    all_passed = all(item["passed"] for item in checks.values())
    return {"reward": 1 if all_passed else 0, "checks": checks}


def main() -> int:
    if len(sys.argv) != 3:
        print("Usage: verify.py <diagnosis.json> <diagnostics.json>", file=sys.stderr)
        return 2
    output_path = Path(sys.argv[1])
    diagnostics_path = Path(sys.argv[2])
    diagnostics_path.parent.mkdir(parents=True, exist_ok=True)
    result = evaluate(output_path)
    diagnostics_path.write_text(json.dumps(result, indent=2) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
