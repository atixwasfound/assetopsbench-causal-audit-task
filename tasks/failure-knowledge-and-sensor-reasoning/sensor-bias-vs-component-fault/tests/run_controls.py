#!/usr/bin/env python3
"""Run oracle, missing-output, and positive/negative control fixtures against tests/verify.py."""

from __future__ import annotations

import copy
import json
import subprocess
import sys
import tempfile
from pathlib import Path

TASK_DIR = Path(__file__).resolve().parent.parent
CONTROLS_DIR = Path(__file__).resolve().parent / "controls"
VERIFY_PY = Path(__file__).resolve().parent / "verify.py"
SOLVE_SH = TASK_DIR / "solution" / "solve.sh"


def run_verify(output_path: Path, diag_path: Path) -> dict:
    proc = subprocess.run(
        [sys.executable, str(VERIFY_PY), str(output_path), str(diag_path)],
        check=True,
        capture_output=True,
        text=True,
    )
    if proc.stderr:
        print(proc.stderr, file=sys.stderr)
    return json.loads(diag_path.read_text())


def main() -> int:
    CONTROLS_DIR.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)

        # 1. Generate oracle output functionally via solve.sh
        oracle_out = tmp_path / "oracle_diagnosis.json"
        subprocess.run(
            ["bash", str(SOLVE_SH)],
            env={
                "PATH": "/usr/local/bin:/usr/bin:/bin",
                "INPUT_DIR": str(TASK_DIR / "environment"),
                "OUTPUT_PATH": str(oracle_out),
            },
            check=True,
        )
        oracle_doc = json.loads(oracle_out.read_text())

        # Positive control 1: oracle (uncertainty_level = "low")
        (CONTROLS_DIR / "positive_oracle_low.json").write_text(
            json.dumps(oracle_doc, indent=2) + "\n"
        )

        # Positive control 2: moderate uncertainty with impeller_wear confounder
        pos_mod = copy.deepcopy(oracle_doc)
        pos_mod["full_evidence"]["uncertainty"]["uncertainty_level"] = "moderate"
        pos_mod["full_evidence"]["uncertainty"]["notes"] = (
            "Moderate uncertainty because impeller_wear remains a lower-confidence confounder."
        )
        (CONTROLS_DIR / "positive_alt_moderate_impeller.json").write_text(
            json.dumps(pos_mod, indent=2) + "\n"
        )

        # Negative 1: empty object (no-op)
        (CONTROLS_DIR / "negative_noop_empty.json").write_text("{}\n")

        # Negative 2: wrong causal graph version
        neg_ver = copy.deepcopy(oracle_doc)
        neg_ver["causal_graph_version"] = "v0.9.0"
        (CONTROLS_DIR / "negative_wrong_dag_version.json").write_text(
            json.dumps(neg_ver, indent=2) + "\n"
        )

        # Negative 3: swapped root cause and downstream symptom
        neg_swap = copy.deepcopy(oracle_doc)
        neg_swap["full_evidence"]["root_cause"]["label"] = "PS2_Pressure_bar_100Hz_drop"
        neg_swap["full_evidence"]["downstream_symptom"]["labels"].append("seal_leakage")
        (CONTROLS_DIR / "negative_swapped_root_and_symptom.json").write_text(
            json.dumps(neg_swap, indent=2) + "\n"
        )

        # Negative 4: missed PS1 sensor bias
        neg_bias = copy.deepcopy(oracle_doc)
        neg_bias["full_evidence"]["faulty_sensor"]["sensor"] = "none"
        neg_bias["full_evidence"]["faulty_sensor"]["failure_code"] = None
        (CONTROLS_DIR / "negative_missed_ps1_bias.json").write_text(
            json.dumps(neg_bias, indent=2) + "\n"
        )

        # Negative 5: overconfident missing-evidence control
        neg_overconf = copy.deepcopy(oracle_doc)
        neg_overconf["missing_evidence_control"]["root_cause"]["label"] = "seal_leakage"
        neg_overconf["missing_evidence_control"]["uncertainty"]["uncertainty_level"] = "low"
        (CONTROLS_DIR / "negative_overconfident_missing_evidence.json").write_text(
            json.dumps(neg_overconf, indent=2) + "\n"
        )

        # Negative 6: is_calibrated_probability: true violation
        neg_cal = copy.deepcopy(oracle_doc)
        neg_cal["missing_evidence_control"]["uncertainty"]["is_calibrated_probability"] = True
        (CONTROLS_DIR / "negative_calibrated_true.json").write_text(
            json.dumps(neg_cal, indent=2) + "\n"
        )

        # Negative 7: moderate uncertainty WITHOUT impeller_wear confounder
        neg_mod = copy.deepcopy(oracle_doc)
        neg_mod["full_evidence"]["uncertainty"]["uncertainty_level"] = "moderate"
        neg_mod["full_evidence"]["competing_hypotheses"] = [
            h
            for h in neg_mod["full_evidence"]["competing_hypotheses"]
            if "impeller" not in h["hypothesis"].lower()
        ]
        (CONTROLS_DIR / "negative_moderate_without_impeller.json").write_text(
            json.dumps(neg_mod, indent=2) + "\n"
        )

        # Negative 8: wrong PS1 - PS2 residual numerical value
        neg_resid = copy.deepcopy(oracle_doc)
        neg_resid["full_evidence"]["ps1_minus_ps2_mean_bar"] = 51.10
        (CONTROLS_DIR / "negative_wrong_residual.json").write_text(
            json.dumps(neg_resid, indent=2) + "\n"
        )

        cases = [
            ("missing_output_file", tmp_path / "does_not_exist.json", 0),
            ("positive_oracle_low", CONTROLS_DIR / "positive_oracle_low.json", 1),
            ("positive_alt_moderate_impeller", CONTROLS_DIR / "positive_alt_moderate_impeller.json", 1),
            ("negative_noop_empty", CONTROLS_DIR / "negative_noop_empty.json", 0),
            ("negative_wrong_dag_version", CONTROLS_DIR / "negative_wrong_dag_version.json", 0),
            ("negative_swapped_root_and_symptom", CONTROLS_DIR / "negative_swapped_root_and_symptom.json", 0),
            ("negative_missed_ps1_bias", CONTROLS_DIR / "negative_missed_ps1_bias.json", 0),
            ("negative_overconfident_missing_evidence", CONTROLS_DIR / "negative_overconfident_missing_evidence.json", 0),
            ("negative_calibrated_true", CONTROLS_DIR / "negative_calibrated_true.json", 0),
            ("negative_moderate_without_impeller", CONTROLS_DIR / "negative_moderate_without_impeller.json", 0),
            ("negative_wrong_residual", CONTROLS_DIR / "negative_wrong_residual.json", 0),
        ]

        failures = 0
        for name, path, expected in cases:
            diag = run_verify(path, tmp_path / f"{name}.diag.json")
            got = diag["reward"]
            ok = got == expected
            status = "PASS" if ok else "FAIL"
            failed_checks = [k for k, v in diag["checks"].items() if not v["passed"]]
            print(f"[{status}] {name}: expected={expected} got={got} failed_checks={failed_checks}")
            if not ok:
                failures += 1

        if failures:
            print(f"\n{failures} control(s) mismatched expected reward.", file=sys.stderr)
            return 1
        print(f"\nAll {len(cases)} control checks matched expected rewards.")
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
