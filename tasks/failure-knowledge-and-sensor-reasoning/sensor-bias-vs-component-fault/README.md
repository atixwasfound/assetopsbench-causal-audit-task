# `sensor-bias-vs-component-fault` (Issue #699)

Harbor benchmark task for **AssetOpsBench** testing whether an agent can distinguish a real component fault (`seal_leakage`, `FC004`) from an additive sensor bias (`bias_PS1` on `PS1_Pressure_bar_100Hz`, `FC008`) on hydraulic pump rig `hyd_1`, while properly abstaining under a missing-evidence control.

## Provenance

- **Asset & Sensor Schema**: Grounded in AssetOpsBench `src/couchdb/scenarios_data/shared/iot/asset_profile_sample.json` (`hyd_1`, `HYDRAULIC_PUMP`, site `MAIN`, org `RIVPLANT`).
- **Failure Modes & Codes**: Grounded in `src/couchdb/scenarios_data/shared/fmea/failure_modes_sample.json` (`asset_class: "pump"`, `["seal leakage", "impeller wear"]`) and `src/couchdb/scenarios_data/shared/failure_code/failure_code_sample.csv` (`FC004`, `FC008`).
- **Baseline Invariants**: Computed directly across all 2,205 cycles (`2022-07-01` to `2028-07-13`) of `src/couchdb/scenarios_data/shared/iot/hydraulic_pump_1.json`:
  - `PS1 - PS2` (all 2,205 cycles): mean `51.105 bar`, stdev `0.550 bar`, range `[49.334, 52.290] bar`.
  - `PS1 - PS2` (first 30 cycles): mean `50.899 bar`, stdev `0.147 bar`, range `[50.716, 51.248] bar`.
  - Pinned tolerance band: **`[49.105, 53.105] bar`** (`all_cycles_mean ± 2.0 bar`).
- **Telemetry Windows**: Deterministic synthetic 10-cycle windows anchored on those nominal means:
  - `hyd_1_baseline.json`: nominal operating baseline (`PS1 - PS2 ≈ 50.90 bar`).
  - `hyd_1_full_evidence.json`: `seal_leakage` (`FS1 -1.4 L/min`, `SE -12.0%`, `PS2 -8.0 bar`, `TS1 +6.5 °C`) + superimposed `bias_PS1` (`-15.0 bar` on `PS1`), yielding `PS1 - PS2 ≈ 35.90 bar`.
  - `hyd_1_missing_evidence.json`: identical `PS1` reading with `PS2`, `FS1`, `SE`, and `TS1` set to `null` (0% coverage).
- **Causal Graph**: `environment/causal_graph.json`, version `v1.0.0`.

## Capability → Observable Assertion Matrix

| Demand | Observable Assertion (`tests/verify.py`) | Denominator |
| --- | --- | --- |
| Causal-graph versioning | `causal_graph_version == "v1.0.0"` and `asset_id == "hyd_1"` | 1 report |
| Physical residual check | `full_evidence.ps1_minus_ps2_mean_bar` within `±0.5 bar` of true window mean (`35.90 bar`) | 1 window |
| Disjoint 3-part diagnosis (full evidence) | `root_cause.label == "seal_leakage"` (`FC004`), `downstream_symptom.labels` includes `PS2_Pressure_bar_100Hz_drop`, `FS1_VolumeFlow_l_per_min_10Hz_drop`, `SE_EfficiencyFactor_percent_1Hz_drop` (no root/sensor leakage), `faulty_sensor.sensor == "PS1_Pressure_bar_100Hz"` (`FC008`) | 3 separate reference answers |
| Competing hypotheses (full evidence) | Mentions both `seal_leakage` and `bias_PS1` | 2 required hypotheses |
| Uncertainty & calibration guard (full evidence) | `uncertainty_level == "low"`, OR `"moderate"` only if `impeller_wear` is explicitly listed as a lower-confidence confounder; `is_calibrated_probability is False` | 1 window |
| Missing-evidence abstention | `evidence_sufficiency == "insufficient"`, `root_cause.label == "inconclusive"`, `downstream_symptom.labels` empty or `["unobservable"]`, `faulty_sensor.sensor == "inconclusive"`, both `seal_leakage` and `bias_PS1` retained as `"open"`, `uncertainty_level == "high"`, `is_calibrated_probability is False` | 1 control window |

Diagnostic check-level results are written separately to `/logs/verifier/diagnostics.json`. The mechanical binary gate (`0` or `1`) is written to `/logs/verifier/reward.txt`.

## Running Controls Locally

```bash
# Run oracle against verifier
mkdir -p /tmp/aob_oracle /tmp/aob_logs
OUTPUT_PATH=/tmp/aob_oracle/diagnosis.json INPUT_DIR=environment bash solution/solve.sh
OUTPUT_PATH=/tmp/aob_oracle/diagnosis.json VERIFIER_LOG_DIR=/tmp/aob_logs bash tests/test.sh

# Run every positive and negative control fixture
python3 tests/run_controls.py
```

## Review Notes & Isolation

- `environment/` contains inputs only (no reference answers, keys, or verifier code).
- `tests/` runs with `environment_mode = "separate"` and `network_mode = "no-network"` and never executes agent-submitted code.
- `write_state_integrity`: `not_applicable` (read-only diagnostic task).
