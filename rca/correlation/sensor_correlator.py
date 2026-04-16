"""
Multi-Sensor Correlation & Root Cause Diagnosis Engine
Statistical analysis: correlation, anomaly detection, Bayesian inference

Author: Wassim BELAID
"""

import numpy as np
import pandas as pd
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple
from scipy import stats, signal
from scipy.stats import pearsonr, spearmanr
from sklearn.ensemble import IsolationForest
from sklearn.preprocessing import StandardScaler
from sklearn.decomposition import PCA
from collections import deque
from datetime import datetime, timedelta


@dataclass
class SensorConfig:
    sensor_id: str
    name: str
    unit: str
    normal_min: float
    normal_max: float
    critical_min: float
    critical_max: float
    sample_rate_hz: float = 1.0
    failure_modes_linked: List[str] = field(default_factory=list)


@dataclass
class AnomalyEvent:
    timestamp: str
    sensor_id: str
    sensor_name: str
    value: float
    zscore: float
    severity: str    # "warning", "alarm", "critical"
    probable_cause: str
    recommended_action: str


@dataclass
class CorrelationResult:
    sensor_a: str
    sensor_b: str
    pearson_r: float
    pearson_p: float
    spearman_r: float
    lag_samples: int         # Lag at max cross-correlation
    lag_seconds: float
    interpretation: str
    cause_effect: str        # Which leads which


@dataclass
class RootCauseHypothesis:
    rank: int
    cause_id: str
    cause_description: str
    probability: float       # Bayesian posterior probability
    evidence: List[str]      # Supporting evidence
    sensors_involved: List[str]
    confidence: str          # "high", "medium", "low"
    recommended_action: str
    corrective_steps: List[str]
    urgency: str            # "immediate", "24h", "planned"
    iso_reference: str


class SensorDataSimulator:
    """Generates realistic industrial sensor data with injected faults."""

    EQUIPMENT_CONFIGS = {
        "compressor": [
            SensorConfig("T_bearing_DE",  "Bearing Temp DE",    "°C",  60, 90,  45, 110,
                        failure_modes_linked=["bearing_wear", "lubrication_failure"]),
            SensorConfig("T_bearing_NDE", "Bearing Temp NDE",   "°C",  58, 88,  45, 110,
                        failure_modes_linked=["bearing_wear"]),
            SensorConfig("T_discharge",   "Discharge Temp",     "°C",  80, 120, 60, 150,
                        failure_modes_linked=["valve_failure", "cooling_failure"]),
            SensorConfig("P_discharge",   "Discharge Pressure", "bar", 6,  8,   5,  10,
                        failure_modes_linked=["valve_failure", "leakage"]),
            SensorConfig("P_suction",     "Suction Pressure",   "bar", 0.9,1.1, 0.7,1.3,
                        failure_modes_linked=["filter_clog", "leakage"]),
            SensorConfig("V_vibration_x", "Vibration X-axis",   "mm/s",0,  4.5, 0,  11.2,
                        failure_modes_linked=["imbalance", "misalignment", "bearing_wear"]),
            SensorConfig("V_vibration_y", "Vibration Y-axis",   "mm/s",0,  4.5, 0,  11.2,
                        failure_modes_linked=["imbalance", "misalignment"]),
            SensorConfig("I_motor",       "Motor Current",      "A",   40, 60,  30, 75,
                        failure_modes_linked=["overload", "mechanical_binding"]),
            SensorConfig("PF_motor",      "Power Factor",       "pu",  0.85,0.95,0.7,1.0,
                        failure_modes_linked=["electrical_fault"]),
            SensorConfig("F_flow",        "Mass Flow Rate",     "kg/s",8,  12,  5,  15,
                        failure_modes_linked=["valve_failure", "leakage", "filter_clog"]),
        ],
        "pump": [
            SensorConfig("T_bearing",     "Bearing Temperature","°C",  50, 80,  40, 100),
            SensorConfig("P_inlet",       "Inlet Pressure",     "bar", 1.0,2.0, 0.5,2.5),
            SensorConfig("P_outlet",      "Outlet Pressure",    "bar", 4.0,7.0, 3.0,8.0),
            SensorConfig("V_vibration",   "Vibration RMS",      "mm/s",0,  4.5, 0,  11.2),
            SensorConfig("I_motor",       "Motor Current",      "A",   15, 25,  10, 35),
            SensorConfig("F_flow",        "Flow Rate",          "m³/h",20, 40,  10, 50),
        ],
    }

    # Fault signatures: {fault_name: {sensor_id: (bias, noise_multiplier)}}
    FAULT_SIGNATURES = {
        "bearing_wear":       {"T_bearing_DE": (15, 2.0), "V_vibration_x": (3.0, 3.0),
                               "V_vibration_y": (2.0, 2.5), "I_motor": (5, 1.5)},
        "valve_failure":      {"T_discharge": (25, 2.0), "P_discharge": (-1.5, 2.0),
                               "F_flow": (-2.0, 1.5)},
        "filter_clog":        {"P_suction": (-0.15, 1.5), "F_flow": (-2.0, 1.5),
                               "T_bearing_DE": (5, 1.3)},
        "imbalance":          {"V_vibration_x": (4.0, 3.0), "V_vibration_y": (3.5, 2.5),
                               "T_bearing_DE": (8, 1.5)},
        "misalignment":       {"V_vibration_x": (2.0, 2.0), "V_vibration_y": (4.0, 2.5),
                               "T_bearing_NDE": (10, 1.8)},
        "cooling_failure":    {"T_discharge": (30, 1.5), "T_bearing_DE": (20, 1.5),
                               "I_motor": (8, 1.3)},
        "overload":           {"I_motor": (15, 1.5), "T_bearing_DE": (12, 1.4),
                               "PF_motor": (-0.08, 1.2)},
        "normal":             {},
    }

    def __init__(self, equipment: str = "compressor", fault: str = "normal",
                 n_samples: int = 200, dt_s: float = 5.0):
        self.equipment = equipment
        self.fault = fault
        self.n_samples = n_samples
        self.dt_s = dt_s
        self.sensors = self.EQUIPMENT_CONFIGS.get(equipment, self.EQUIPMENT_CONFIGS["compressor"])
        np.random.seed(42)

    def generate(self) -> pd.DataFrame:
        """Generate sensor time series with optional fault injection."""
        times = [datetime.now() - timedelta(seconds=(self.n_samples - i) * self.dt_s)
                 for i in range(self.n_samples)]

        data = {"timestamp": times}
        fault_sig = self.FAULT_SIGNATURES.get(self.fault, {})

        for sensor in self.sensors:
            sid = sensor.sensor_id
            mid = (sensor.normal_min + sensor.normal_max) / 2
            spread = (sensor.normal_max - sensor.normal_min) * 0.1

            # Base signal with trend and periodicity
            t = np.arange(self.n_samples)
            base = mid + 0.05 * spread * np.sin(2 * np.pi * t / 50)
            noise = np.random.normal(0, spread * 0.15, self.n_samples)
            signal_val = base + noise

            # Inject fault after 60% of samples
            if sid in fault_sig:
                fault_start = int(self.n_samples * 0.60)
                bias, noise_mult = fault_sig[sid]
                fault_ramp = np.linspace(0, bias, self.n_samples - fault_start)
                signal_val[fault_start:] += fault_ramp
                signal_val[fault_start:] += np.random.normal(
                    0, spread * 0.15 * noise_mult, self.n_samples - fault_start
                )

            # Add temporal correlation between related sensors
            data[sid] = np.round(signal_val, 3)

        df = pd.DataFrame(data)
        df.set_index("timestamp", inplace=True)
        return df


class MultiSensorCorrelator:
    """
    Multi-sensor correlation and anomaly detection engine.

    Methods:
    1. Z-score anomaly detection
    2. Isolation Forest (ML-based multivariate anomaly)
    3. Pearson + Spearman cross-correlation with lag analysis
    4. PCA for dimensionality reduction and pattern detection
    5. Bayesian root cause inference
    """

    def __init__(self, sensors: List[SensorConfig]):
        self.sensors = {s.sensor_id: s for s in sensors}
        self._scaler = StandardScaler()
        self._iso_forest = IsolationForest(contamination=0.1, random_state=42, n_estimators=100)
        self._pca = PCA(n_components=min(3, len(sensors)))

    def detect_anomalies(self, df: pd.DataFrame) -> List[AnomalyEvent]:
        """Z-score based anomaly detection per sensor."""
        anomalies = []
        for col in df.columns:
            if col not in self.sensors:
                continue
            sensor = self.sensors[col]
            series = df[col].values
            mean, std = np.mean(series), np.std(series)
            if std < 1e-8:
                continue

            zscores = np.abs((series - mean) / std)
            # Focus on recent anomalies (last 30% of data)
            recent_start = int(len(series) * 0.7)
            for i in range(recent_start, len(series)):
                z = zscores[i]
                v = series[i]
                if z > 2.0:
                    sev = "critical" if z > 3.5 or v > sensor.critical_max or v < sensor.critical_min \
                          else "alarm" if z > 3.0 \
                          else "warning"

                    # Find probable cause
                    cause, action = self._infer_cause(col, v, sensor)

                    anomalies.append(AnomalyEvent(
                        timestamp=str(df.index[i]),
                        sensor_id=col,
                        sensor_name=sensor.name,
                        value=round(float(v), 3),
                        zscore=round(float(z), 2),
                        severity=sev,
                        probable_cause=cause,
                        recommended_action=action,
                    ))

        # Deduplicate by sensor (keep worst)
        seen = {}
        for ev in sorted(anomalies, key=lambda e: e.zscore, reverse=True):
            if ev.sensor_id not in seen:
                seen[ev.sensor_id] = ev
        return list(seen.values())

    def _infer_cause(self, sensor_id: str, value: float,
                      sensor: SensorConfig) -> Tuple[str, str]:
        """Rule-based cause inference."""
        causes = {
            "T_bearing": ("Bearing overheating — possible lubrication failure or overload",
                          "Inspect bearing, check lubrication level, measure vibration"),
            "V_vibration": ("Excessive vibration — possible imbalance, misalignment, or bearing wear",
                            "Run vibration analysis (FFT), check alignment, inspect bearings"),
            "P_discharge": ("Pressure anomaly — check valve or leakage",
                            "Inspect discharge valve, check for leaks, verify instrumentation"),
            "P_suction": ("Suction pressure drop — possible filter clog or cavitation",
                          "Check suction filter, inspect inlet piping, verify NPSH"),
            "I_motor": ("Motor current anomaly — overload or mechanical binding",
                        "Check motor load, verify coupling, measure insulation resistance"),
            "F_flow": ("Flow anomaly — check valve, pump wear, or leakage",
                       "Inspect control valve, measure pump performance curve"),
            "T_discharge": ("High discharge temperature — check cooling or valve leakage",
                            "Inspect cooling system, check discharge valve tightness"),
        }
        for key, (cause, action) in causes.items():
            if key in sensor_id:
                return cause, action
        return "Anomaly detected — further investigation needed", "Inspect sensor and process"

    def compute_correlations(self, df: pd.DataFrame,
                              max_lag: int = 20) -> List[CorrelationResult]:
        """Compute pairwise correlations with lag analysis."""
        results = []
        cols = [c for c in df.columns if c in self.sensors]

        for i, col_a in enumerate(cols):
            for col_b in cols[i + 1:]:
                a = df[col_a].values
                b = df[col_b].values

                if len(a) < 10:
                    continue

                # Pearson correlation
                try:
                    r_p, p_p = pearsonr(a, b)
                    r_s, _ = spearmanr(a, b)
                except Exception:
                    continue

                # Cross-correlation for lag detection
                xcorr = signal.correlate(a - a.mean(), b - b.mean(), mode="full")
                lags = signal.correlation_lags(len(a), len(b), mode="full")
                peak_lag = int(lags[np.argmax(np.abs(xcorr))])
                lag_sec = peak_lag * self.sensors[col_a].sample_rate_hz

                # Interpret
                abs_r = abs(r_p)
                if abs_r > 0.85:     strength = "very strong"
                elif abs_r > 0.70:   strength = "strong"
                elif abs_r > 0.50:   strength = "moderate"
                elif abs_r > 0.30:   strength = "weak"
                else:                strength = "negligible"

                direction = "positive" if r_p > 0 else "negative"
                interp = f"{strength} {direction} correlation (r={r_p:.3f})"

                if abs_r > 0.5:
                    if peak_lag < 0:
                        cause_effect = f"{col_a} LEADS {col_b} by {abs(peak_lag)} samples"
                    elif peak_lag > 0:
                        cause_effect = f"{col_b} LEADS {col_a} by {abs(peak_lag)} samples"
                    else:
                        cause_effect = "Simultaneous — possible common cause"
                else:
                    cause_effect = "No clear causal relationship"

                results.append(CorrelationResult(
                    sensor_a=col_a, sensor_b=col_b,
                    pearson_r=round(float(r_p), 4),
                    pearson_p=round(float(p_p), 6),
                    spearman_r=round(float(r_s), 4),
                    lag_samples=peak_lag, lag_seconds=round(float(lag_sec), 2),
                    interpretation=interp, cause_effect=cause_effect,
                ))

        # Sort by |r|
        results.sort(key=lambda c: abs(c.pearson_r), reverse=True)
        return results

    def ml_anomaly_detection(self, df: pd.DataFrame) -> Dict:
        """Isolation Forest multivariate anomaly detection."""
        cols = [c for c in df.columns if c in self.sensors]
        if len(cols) < 2:
            return {}

        X = df[cols].values
        X_scaled = self._scaler.fit_transform(X)

        # Fit and predict
        labels = self._iso_forest.fit_predict(X_scaled)
        scores = self._iso_forest.score_samples(X_scaled)

        # PCA for visualization
        pca_result = self._pca.fit_transform(X_scaled)
        explained_var = self._pca.explained_variance_ratio_.tolist()

        n_anomalies = int(np.sum(labels == -1))
        anomaly_indices = np.where(labels == -1)[0].tolist()

        return {
            "n_anomalies": n_anomalies,
            "anomaly_rate_pct": round(n_anomalies / len(X) * 100, 1),
            "anomaly_indices": anomaly_indices[-20:],
            "scores": scores.tolist(),
            "pca_explained_variance": explained_var,
            "pca_components": pca_result.tolist(),
            "n_samples": len(X),
        }

    def bayesian_root_cause(self, df: pd.DataFrame,
                             anomalies: List[AnomalyEvent],
                             correlations: List[CorrelationResult]) -> List[RootCauseHypothesis]:
        """
        Bayesian inference for root cause identification.

        P(cause | evidence) ∝ P(evidence | cause) × P(cause)
        Evidence: anomalous sensors, correlations, temporal patterns.
        """
        # Prior probabilities for failure modes (from historical data / FMEA)
        priors = {
            "bearing_wear":     0.25,
            "valve_failure":    0.15,
            "filter_clog":      0.12,
            "imbalance":        0.10,
            "misalignment":     0.10,
            "cooling_failure":  0.08,
            "overload":         0.10,
            "sensor_fault":     0.05,
            "process_upset":    0.05,
        }

        # Likelihood: P(anomaly in sensor | cause)
        likelihoods = {
            "bearing_wear":    {"T_bearing_DE":0.9,"T_bearing_NDE":0.7,"V_vibration_x":0.85,"I_motor":0.4},
            "valve_failure":   {"T_discharge":0.85,"P_discharge":0.9,"F_flow":0.8},
            "filter_clog":     {"P_suction":0.9,"F_flow":0.7,"T_bearing_DE":0.3},
            "imbalance":       {"V_vibration_x":0.9,"V_vibration_y":0.85,"T_bearing_DE":0.5},
            "misalignment":    {"V_vibration_x":0.6,"V_vibration_y":0.9,"T_bearing_NDE":0.7},
            "cooling_failure": {"T_discharge":0.9,"T_bearing_DE":0.8,"I_motor":0.4},
            "overload":        {"I_motor":0.95,"T_bearing_DE":0.6,"PF_motor":0.5},
            "sensor_fault":    {},
            "process_upset":   {"P_discharge":0.5,"F_flow":0.6,"I_motor":0.4},
        }

        anomalous_sensors = {a.sensor_id for a in anomalies}

        # Compute posteriors
        posteriors = {}
        for cause, prior in priors.items():
            lh_map = likelihoods.get(cause, {})
            # P(evidence | cause) = product of likelihoods for observed anomalies
            p_evidence_given_cause = 1.0
            for sensor_id in anomalous_sensors:
                lh = lh_map.get(sensor_id, 0.05)  # 5% base rate
                p_evidence_given_cause *= lh
            posteriors[cause] = prior * p_evidence_given_cause

        # Normalize
        total = max(sum(posteriors.values()), 1e-15)
        posteriors = {k: v / total for k, v in posteriors.items()}

        # Build hypothesis objects
        action_map = {
            "bearing_wear":    ("IMMEDIATE replacement if vibration > 7mm/s or temp > 95°C. "
                               "Short-term: increase lubrication frequency to daily.",
                               ["1. Shutdown equipment safely", "2. Inspect bearings (visual + clearance measurement)",
                                "3. Order replacement bearings (specify grade)",
                                "4. Replace both DE and NDE bearings", "5. Realign coupling",
                                "6. Verify vibration < 4.5mm/s post-maintenance",
                                "7. Update lubrication schedule in CMMS"], "immediate", "ISO 13374, ISO 10816"),
            "valve_failure":   ("Schedule valve inspection within 24h. Reduce load by 20% until repaired.",
                               ["1. Check valve tightness (bypass test)", "2. Measure leakage rate",
                                "3. If leakage > 5%: replace valve seats", "4. Pressure test after repair",
                                "5. Update valve maintenance interval"], "24h", "IEC 60534"),
            "filter_clog":     ("Replace suction filter immediately. Check for process contamination.",
                               ["1. Replace suction filter element", "2. Analyze removed filter for contamination type",
                                "3. Inspect upstream piping for debris", "4. Increase filter change frequency",
                                "5. Install differential pressure indicator"], "immediate", "ISO 16889"),
            "imbalance":       ("Schedule dynamic balancing within 1 week. Monitor vibration daily.",
                               ["1. Perform vibration spectrum analysis (FFT)", "2. Identify 1× component",
                                "3. Inspect rotor for deposits or damage", "4. Dynamic balancing G2.5 grade",
                                "5. Verify vibration < 2.8mm/s post-balancing"], "24h", "ISO 1940"),
            "misalignment":    ("Realign coupling within 48h. Stop if vibration exceeds 7mm/s.",
                               ["1. Measure alignment with laser tool", "2. Document as-found alignment",
                                "3. Correct angular and parallel misalignment", "4. Target: < 0.05mm/100mm",
                                "5. Check soft foot on all mounting points",
                                "6. Verify vibration reduction after alignment"], "24h", "ISO 10816-3"),
            "cooling_failure": ("Inspect cooling system immediately. Derate load 30% if temp > 100°C.",
                               ["1. Check cooling water flow rate", "2. Inspect heat exchanger for fouling",
                                "3. Check cooling fan operation", "4. Clean cooler if fouled",
                                "5. Verify coolant temperature < 25°C inlet"], "immediate", "ISO 13706"),
            "overload":        ("Reduce load immediately. Investigate process cause.",
                               ["1. Measure actual load vs nameplate", "2. Check process for abnormal resistance",
                                "3. Verify coupling condition", "4. Check for mechanical binding",
                                "5. Review operating point vs performance curve"], "immediate", "IEC 60034"),
            "sensor_fault":    ("Verify sensor calibration. Replace if out of tolerance.",
                               ["1. Compare with reference measurement", "2. Check sensor wiring",
                                "3. Calibrate or replace sensor", "4. Update calibration record"], "24h", "ISO 9001"),
            "process_upset":   ("Review process conditions. Check upstream equipment.",
                               ["1. Review process logbook for changes", "2. Check upstream equipment status",
                                "3. Verify control valve positions", "4. Contact process engineer"], "24h", "ISO 50001"),
        }

        hypotheses = []
        for rank, (cause, prob) in enumerate(
            sorted(posteriors.items(), key=lambda x: x[1], reverse=True)[:5], 1
        ):
            action_info = action_map.get(cause, ("Investigate and repair", [], "24h", "ISO 9001"))
            evidence = [f"Anomaly in {a.sensor_name} (z={a.zscore:.1f}σ)"
                       for a in anomalies if a.sensor_id in likelihoods.get(cause, {})]
            conf = "high" if prob > 0.4 else ("medium" if prob > 0.2 else "low")

            hypotheses.append(RootCauseHypothesis(
                rank=rank,
                cause_id=cause,
                cause_description=cause.replace("_", " ").title(),
                probability=round(float(prob), 4),
                evidence=evidence or ["Pattern consistent with this failure mode"],
                sensors_involved=[a.sensor_id for a in anomalies],
                confidence=conf,
                recommended_action=action_info[0],
                corrective_steps=action_info[1],
                urgency=action_info[2],
                iso_reference=action_info[3],
            ))

        return hypotheses
