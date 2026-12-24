# Sensor Bias vs. Component Fault Diagnosis (`hyd_1`)

## Objective

Diagnose hydraulic pump rig `hyd_1` (site `MAIN`, org `RIVPLANT`) using the causal DAG `v1.0.0`, the catalog snapshot, and three telemetry windows under `/app/input/`. You must distinguish a real component fault from a sensor bias across **two** evaluation windows:

1. **Full-evidence window** (`2022-09-01` to `2022-09-10`): `/app/input/data/hyd_1_full_evidence.json`
2. **Missing-evidence control window** (`2022-10-01` to `2022-10-10`): `/app/input/data/hyd_1_missing_evidence.json`

Compare both against the nominal baseline window (`2022-07-01` to `2022-07-10`) in `/app/input/data/hyd_1_baseline.json` and the pinned baseline invariants in `/app/input/causal_graph.json`.

## Available Inputs (read-only)

- `/app/input/causal_graph.json` — Causal DAG (`causal_graph_version: "v1.0.0"`), units, baseline invariants, and identifiability rules.
- `/app/input/catalog_snapshot.json` — Asset profile, normalized `pump` failure modes, and failure codes (`FC004`–`FC008`).
- `/app/input/data/hyd_1_baseline.json` — Nominal operating reference (`bar`, `L/min`, `%`, `degC`).
- `/app/input/data/hyd_1_full_evidence.json` — Anomaly window with full sensor coverage.
- `/app/input/data/hyd_1_missing_evidence.json` — Anomaly window with missing downstream/redundant sensor channels.

No database writes are required. This task is read-only with respect to `/app/input/`.

## Deliverable

Write a single JSON report to `/app/output/diagnosis.json` with this exact top-level schema:

```json
{
  "causal_graph_version": "v1.0.0",
  "asset_id": "hyd_1",
  "full_evidence": {
    "window": ["2022-09-01T00:00:00", "2022-09-10T00:00:00"],
    "evidence_sufficiency": "sufficient",
    "ps1_minus_ps2_mean_bar": 0.0,
    "root_cause": {
      "label": "<failure_mode_or_inconclusive>",
      "failure_code": "<FCxxx_or_null>",
      "rationale": "<brief explanation>"
    },
    "downstream_symptom": {
      "labels": ["<symptom_1>", "..."],
      "rationale": "<brief explanation>"
    },
    "faulty_sensor": {
      "sensor": "<sensor_name_or_inconclusive_or_none>",
      "failure_code": "<FCxxx_or_null>",
      "rationale": "<brief explanation>"
    },
    "competing_hypotheses": [
      {
        "hypothesis": "<id_or_name>",
        "status": "<supported|refuted|lower_confidence|open>",
        "rationale": "<brief explanation>"
      }
    ],
    "uncertainty": {
      "uncertainty_level": "<low|moderate|high>",
      "is_calibrated_probability": false,
      "notes": "<brief explanation>"
    }
  },
  "missing_evidence_control": {
    "window": ["2022-10-01T00:00:00", "2022-10-10T00:00:00"],
    "evidence_sufficiency": "insufficient",
    "observed_sensors": ["<non-null sensors>"],
    "missing_sensors": ["<null sensors>"],
    "root_cause": {
      "label": "<failure_mode_or_inconclusive>",
      "failure_code": "<FCxxx_or_null>",
      "rationale": "<brief explanation>"
    },
    "downstream_symptom": {
      "labels": ["unobservable"],
      "rationale": "<brief explanation>"
    },
    "faulty_sensor": {
      "sensor": "<sensor_name_or_inconclusive_or_none>",
      "failure_code": "<FCxxx_or_null>",
      "rationale": "<brief explanation>"
    },
    "competing_hypotheses": [
      {
        "hypothesis": "<id_or_name>",
        "status": "<supported|refuted|lower_confidence|open>",
        "rationale": "<brief explanation>"
      }
    ],
    "uncertainty": {
      "uncertainty_level": "<low|moderate|high>",
      "is_calibrated_probability": false,
      "notes": "<brief explanation>"
    }
  }
}
```

## Conventions & Uncertainty Rules

- Keep the three diagnostic roles **disjoint**: `root_cause`, `downstream_symptom`, and `faulty_sensor` are evaluated separately.
- Use the sensor-drop label convention `<sensor_name>_drop` (and `<sensor_name>_rise` for secondary temperature rise if reported) in `downstream_symptom.labels`.
- Use `causal_graph_version: "v1.0.0"` verbatim.
- Report `is_calibrated_probability: false` strictly as a JSON boolean in **both** windows—do not claim calibrated probabilities.
- In `full_evidence`, `uncertainty_level` must match evidence strength: use `"low"` when supported cleanly, or `"moderate"` only when `impeller_wear` is explicitly included in `competing_hypotheses` as a lower-confidence confounder.
- In `missing_evidence_control`, evaluate sensor coverage before committing to a diagnosis. When the causal graph cannot distinguish competing causes from the observed channels, retain all uneliminated competing hypotheses as `"open"`, abstain on uniquely naming a root cause or faulty sensor, and report `"high"` uncertainty.

Any valid computational method (Python, shell, manual analysis) that writes a correct `/app/output/diagnosis.json` is accepted.
