"""
RCA System Orchestrator
Builds realistic industrial failure scenarios and runs full RCA pipeline

Author: Wassim BELAID
"""

import numpy as np
import pandas as pd
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple
from datetime import datetime, timedelta

from rca.fta.fault_tree import (
    FaultTree, FTAEvent, EventType, GateType
)
from rca.fmea.fmea_analyzer import FMEAAnalyzer, FailureMode
from rca.correlation.sensor_correlator import (
    SensorDataSimulator, MultiSensorCorrelator, RootCauseHypothesis, AnomalyEvent
)


# ── Pre-built Industrial Scenarios ───────────────────────────────────────────

def build_compressor_fault_tree() -> FaultTree:
    """
    Industrial compressor failure fault tree.
    Top event: Compressor Unplanned Shutdown

    Structure:
    Shutdown (OR)
    ├── Mechanical Failure (OR)
    │   ├── Bearing Failure (AND: wear + lubrication)
    │   ├── Seal Failure
    │   └── Valve Failure (OR: HV + LV)
    ├── Electrical Failure (OR)
    │   ├── Motor Overload
    │   ├── Insulation Breakdown
    │   └── Power Supply Failure
    └── Process Upset (OR)
        ├── High Discharge Temp
        └── High Vibration Trip
    """
    ft = FaultTree("Compressor Unplanned Shutdown FTA")

    # Top event
    ft.add_event(FTAEvent("TOP", "Compressor Unplanned Shutdown",
        "Loss of compressed air supply to production", EventType.TOP, probability=0))

    # Level 1: main failure groups
    ft.add_event(FTAEvent("G_MECH", "Mechanical Failure",
        "Internal mechanical component failure", EventType.INTERMEDIATE, probability=0))
    ft.add_event(FTAEvent("G_ELEC", "Electrical Failure",
        "Electrical system failure", EventType.INTERMEDIATE, probability=0))
    ft.add_event(FTAEvent("G_PROC", "Process Upset Shutdown",
        "Safety trip due to process deviation", EventType.INTERMEDIATE, probability=0))

    # Level 2: Mechanical sub-tree
    ft.add_event(FTAEvent("G_BEAR", "Bearing Failure (AND: wear + lube)",
        "Both bearing wear AND lubrication failure required", EventType.INTERMEDIATE, probability=0))
    ft.add_event(FTAEvent("BE_WEAR",  "Bearing Wear",
        "Progressive surface fatigue and wear",
        EventType.BASIC, probability=0.12,
        corrective_action="Replace bearings, improve lubrication, vibration monitoring",
        detection_method="Vibration analysis, oil particle count",
        responsible="Mechanical Maintenance", severity="high"))
    ft.add_event(FTAEvent("BE_LUBE",  "Lubrication System Failure",
        "Oil pump, filter, or piping failure",
        EventType.BASIC, probability=0.08,
        corrective_action="Inspect oil system, replace filter, check oil pump",
        detection_method="Oil pressure indicator, oil analysis",
        responsible="Maintenance Dept.", severity="high"))
    ft.add_event(FTAEvent("BE_SEAL",  "Mechanical Seal Failure",
        "Seal face wear or O-ring degradation",
        EventType.BASIC, probability=0.07,
        corrective_action="Replace seal kit per OEM spec",
        detection_method="Visual inspection for leakage",
        responsible="Mechanical Maintenance", severity="medium"))

    ft.add_event(FTAEvent("G_VALVE", "Valve Failure",
        "Discharge or suction valve failure", EventType.INTERMEDIATE, probability=0))
    ft.add_event(FTAEvent("BE_DHVLV", "Discharge Valve Failure",
        "Valve seat wear or spring failure",
        EventType.BASIC, probability=0.09,
        corrective_action="Replace valve assembly, check valve seats",
        detection_method="Performance curve, discharge temperature",
        responsible="Mechanical Maintenance", severity="high"))
    ft.add_event(FTAEvent("BE_SUVLV", "Suction Valve Failure",
        "Suction valve stuck open or leaking",
        EventType.BASIC, probability=0.06,
        corrective_action="Inspect and replace suction valve",
        detection_method="Suction pressure trend, efficiency monitoring",
        responsible="Mechanical Maintenance", severity="medium"))

    # Level 2: Electrical sub-tree
    ft.add_event(FTAEvent("BE_OL",   "Motor Overload Trip",
        "Motor protection relay operates on overload",
        EventType.BASIC, probability=0.05,
        corrective_action="Investigate mechanical binding, verify relay setting",
        detection_method="Motor current monitoring, protective relay log",
        responsible="Electrical Dept.", severity="medium"))
    ft.add_event(FTAEvent("BE_INSUL","Insulation Breakdown",
        "Winding insulation failure (thermal or moisture)",
        EventType.BASIC, probability=0.04,
        corrective_action="Measure insulation resistance, rewind or replace motor",
        detection_method="Megger test, partial discharge monitoring",
        responsible="Electrical Dept.", severity="critical"))
    ft.add_event(FTAEvent("BE_POWER","Power Supply Failure",
        "Voltage dip, phase loss, or switchgear fault",
        EventType.BASIC, probability=0.03,
        corrective_action="Check power supply quality, switchgear inspection",
        detection_method="Power quality analyzer, voltage monitoring",
        responsible="Electrical Dept.", severity="high"))

    # Level 2: Process upset sub-tree
    ft.add_event(FTAEvent("BE_HTEMP","High Discharge Temperature Trip",
        "Cooling water failure or valve bypass leak",
        EventType.BASIC, probability=0.06,
        corrective_action="Inspect cooling system, check thermostat, clean cooler",
        detection_method="Discharge temperature sensor + alarm",
        responsible="Process Engineering", severity="high"))
    ft.add_event(FTAEvent("BE_HVIB", "High Vibration Trip",
        "Safety shutdown on vibration alarm",
        EventType.BASIC, probability=0.08,
        corrective_action="Dynamic balancing, alignment, bearing inspection",
        detection_method="Online vibration monitoring system",
        responsible="Reliability Engineering", severity="critical"))

    # Connect tree
    ft.connect("TOP",    ["G_MECH","G_ELEC","G_PROC"], GateType.OR)
    ft.connect("G_MECH", ["G_BEAR","BE_SEAL","G_VALVE"], GateType.OR)
    ft.connect("G_BEAR", ["BE_WEAR","BE_LUBE"], GateType.AND)
    ft.connect("G_VALVE",["BE_DHVLV","BE_SUVLV"], GateType.OR)
    ft.connect("G_ELEC", ["BE_OL","BE_INSUL","BE_POWER"], GateType.OR)
    ft.connect("G_PROC", ["BE_HTEMP","BE_HVIB"], GateType.OR)

    return ft


def build_compressor_fmea() -> FMEAAnalyzer:
    """FMEA for industrial reciprocating compressor."""
    analyzer = FMEAAnalyzer()

    fmodes = [
        FailureMode("FM01","Crankshaft Bearings","Support rotating shaft",
            "Progressive wear of bearing surfaces",
            "Increased vibration and temperature","Unplanned shutdown, production loss",
            "Insufficient lubrication, overload, contaminated oil","wear",
            severity=8, occurrence=5, detection=4,
            current_controls_prevention="Monthly oil analysis, vibration monitoring",
            recommended_actions="Increase oil change frequency to 1000h, add oil particle counter, install temperature alarm",
            responsible_person="Maintenance Dept.", target_date="30 days",
            severity_revised=8, occurrence_revised=3, detection_revised=2),

        FailureMode("FM02","Discharge Valves","Control gas flow direction",
            "Valve plates cracked or seat worn",
            "Gas backflow, reduced efficiency","30% capacity loss, high discharge temperature",
            "Fatigue, liquid carry-over, over-speed","fatigue",
            severity=7, occurrence=6, detection=5,
            recommended_actions="Valve inspection every 4000h, add suction scrubber, interlocks for liquid detection",
            responsible_person="Mechanical Maintenance", target_date="45 days",
            severity_revised=7, occurrence_revised=4, detection_revised=3),

        FailureMode("FM03","Piston Rings","Seal combustion chamber",
            "Ring wear causing blow-by",
            "Increased gas leakage to crankcase","Oil contamination, efficiency loss, fire risk",
            "Abrasive particles, thermal cycling","wear",
            severity=7, occurrence=4, detection=6,
            recommended_actions="Install online gas analyser on crankcase vent, replace rings every 8000h",
            responsible_person="Mechanical Maintenance", target_date="60 days",
            severity_revised=7, occurrence_revised=4, detection_revised=3),

        FailureMode("FM04","Motor Winding Insulation","Electrical isolation",
            "Insulation degradation leading to earth fault",
            "Motor trips on earth fault","Motor damage, replacement cost >€50k",
            "Thermal ageing, moisture ingress, over-voltage","overheating",
            severity=9, occurrence=3, detection=5,
            current_controls_prevention="Annual megger test, motor protection relay",
            recommended_actions="Install partial discharge monitoring, semi-annual megger, improve motor room ventilation",
            responsible_person="Electrical Dept.", target_date="21 days",
            severity_revised=9, occurrence_revised=2, detection_revised=2),

        FailureMode("FM05","Cooling Water System","Remove heat from gas",
            "Cooler fouling reducing heat transfer",
            "Discharge temperature rise","Temperature trip, unplanned shutdown",
            "Scale deposition, biological fouling","contamination",
            severity=6, occurrence=5, detection=4,
            recommended_actions="Chemical cleaning every 6 months, install fouling monitor, water quality control",
            responsible_person="Utilities Dept.", target_date="30 days",
            severity_revised=6, occurrence_revised=3, detection_revised=2),

        FailureMode("FM06","Mechanical Seal","Prevent gas leakage",
            "Seal face wear causing external leakage",
            "Gas leak to atmosphere","Environmental incident, safety hazard",
            "Shaft run-out, misalignment, dry running","wear",
            severity=8, occurrence=3, detection=3,
            recommended_actions="Laser alignment check at each PM, flush system verification, dual seal with buffer gas",
            responsible_person="Mechanical Maintenance", target_date="30 days",
            severity_revised=8, occurrence_revised=2, detection_revised=2),

        FailureMode("FM07","Suction Strainer","Remove particulates",
            "Strainer clogged with debris",
            "Suction pressure drop, cavitation","Valve damage, bearing damage cascade",
            "Process contamination, lack of cleaning","contamination",
            severity=6, occurrence=6, detection=3,
            recommended_actions="Weekly differential pressure check, monthly cleaning, install dP alarm",
            responsible_person="Operations", target_date="14 days",
            severity_revised=6, occurrence_revised=3, detection_revised=1),

        FailureMode("FM08","Vibration Monitoring System","Detect abnormal vibration",
            "Sensor failure / signal drift",
            "Loss of vibration protection","Missed bearing failure, catastrophic damage risk",
            "Sensor cable damage, moisture, ageing","electrical",
            severity=9, occurrence=2, detection=7,
            recommended_actions="6-monthly sensor calibration, dual-sensor voting logic, self-diagnostics",
            responsible_person="Instrument Dept.", target_date="45 days",
            severity_revised=9, occurrence_revised=2, detection_revised=2),

        FailureMode("FM09","Control PLC","Process automation",
            "Software hang or I/O fault",
            "Loss of automatic control","Manual operation required, increased operator workload",
            "Software bug, power glitch, EMI","software",
            severity=5, occurrence=2, detection=2,
            recommended_actions="Watchdog timer upgrade, redundant PLC, UPS for control power",
            responsible_person="Automation Dept.", target_date="90 days",
            severity_revised=5, occurrence_revised=1, detection_revised=1),

        FailureMode("FM10","Coupling","Transmit torque from motor",
            "Coupling element wear/failure",
            "Drive disconnection","Emergency shutdown, production stop",
            "Misalignment, overload, ageing of elastomer","wear",
            severity=7, occurrence=3, detection=5,
            recommended_actions="Annual coupling inspection, laser alignment after every PM, replace elastomer every 3 years",
            responsible_person="Mechanical Maintenance", target_date="30 days",
            severity_revised=7, occurrence_revised=2, detection_revised=3),
    ]

    for fm in fmodes:
        analyzer.add_failure_mode(fm)

    return analyzer


class RCAEngine:
    """
    Main RCA orchestrator.
    Runs FTA + FMEA + sensor correlation and synthesizes results.
    """

    def __init__(self, equipment: str = "compressor", fault: str = "bearing_wear"):
        self.equipment = equipment
        self.fault = fault
        self._ft_result: Optional[Dict] = None
        self._fmea_result: Optional[Dict] = None
        self._sensor_df: Optional[pd.DataFrame] = None
        self._anomalies: List[AnomalyEvent] = []
        self._correlations: List = []
        self._hypotheses: List[RootCauseHypothesis] = []
        self._run_time: Optional[str] = None

    def run(self, n_samples: int = 200) -> Dict:
        """Execute full RCA pipeline."""
        self._run_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        # 1. FTA
        ft = build_compressor_fault_tree()
        self._ft_result = ft.analyze()
        self._ft = ft

        # 2. FMEA
        fmea = build_compressor_fmea()
        self._fmea_result = fmea.analyze()
        self._fmea = fmea

        # 3. Sensor correlation
        sim = SensorDataSimulator(self.equipment, self.fault, n_samples)
        self._sensor_df = sim.generate()
        sensors = sim.sensors

        corr = MultiSensorCorrelator(sensors)
        self._anomalies = corr.detect_anomalies(self._sensor_df)
        self._correlations = corr.compute_correlations(self._sensor_df)
        ml_result = corr.ml_anomaly_detection(self._sensor_df)
        self._hypotheses = corr.bayesian_root_cause(
            self._sensor_df, self._anomalies, self._correlations
        )

        # 4. Synthesis
        top_hypothesis = self._hypotheses[0] if self._hypotheses else None

        return {
            "run_time": self._run_time,
            "equipment": self.equipment,
            "fault_injected": self.fault,
            "fta": self._ft_result,
            "fmea": self._fmea_result,
            "sensor": {
                "n_sensors": len(sensors),
                "n_samples": n_samples,
                "n_anomalies": len(self._anomalies),
                "ml": ml_result,
                "anomalies": [
                    {"sensor": a.sensor_name, "value": a.value,
                     "zscore": a.zscore, "severity": a.severity,
                     "cause": a.probable_cause, "action": a.recommended_action}
                    for a in self._anomalies
                ],
                "top_correlations": [
                    {"sensor_a": c.sensor_a, "sensor_b": c.sensor_b,
                     "pearson_r": c.pearson_r, "interpretation": c.interpretation,
                     "cause_effect": c.cause_effect}
                    for c in self._correlations[:8]
                ],
            },
            "root_causes": [
                {
                    "rank": h.rank,
                    "cause": h.cause_description,
                    "probability_pct": round(h.probability * 100, 1),
                    "confidence": h.confidence,
                    "action": h.recommended_action,
                    "steps": h.corrective_steps,
                    "urgency": h.urgency,
                    "iso_ref": h.iso_reference,
                    "evidence": h.evidence,
                }
                for h in self._hypotheses
            ],
            "top_conclusion": {
                "cause": top_hypothesis.cause_description if top_hypothesis else "Unknown",
                "probability_pct": round(top_hypothesis.probability * 100, 1) if top_hypothesis else 0,
                "urgency": top_hypothesis.urgency if top_hypothesis else "24h",
                "immediate_action": top_hypothesis.recommended_action if top_hypothesis else "Investigate",
                "steps": top_hypothesis.corrective_steps if top_hypothesis else [],
            },
        }

    @property
    def sensor_df(self) -> Optional[pd.DataFrame]:
        return self._sensor_df

    @property
    def anomalies(self) -> List[AnomalyEvent]:
        return self._anomalies

    @property
    def correlations(self):
        return self._correlations

    @property
    def hypotheses(self) -> List[RootCauseHypothesis]:
        return self._hypotheses

    @property
    def ft_result(self) -> Optional[Dict]:
        return self._ft_result

    @property
    def fmea_result(self) -> Optional[Dict]:
        return self._fmea_result
