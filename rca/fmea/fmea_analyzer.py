"""
FMEA — Failure Mode and Effects Analysis
Automated FMEA with RPN calculation, detection methods, and corrective actions

Standards: IEC 60812, MIL-STD-1629A, AIAG FMEA-4
Author: Wassim BELAID
"""

import numpy as np
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple
from datetime import datetime
from enum import Enum


class FMEASeverity(Enum):
    """AIAG severity scale 1-10."""
    NO_EFFECT         = 1
    VERY_MINOR        = 2
    MINOR             = 3
    VERY_LOW          = 4
    LOW               = 5
    MODERATE          = 6
    HIGH              = 7
    VERY_HIGH         = 8
    HAZARDOUS_WARNING = 9
    HAZARDOUS_NO_WARN = 10


class FMEAOccurrence(Enum):
    """AIAG occurrence scale 1-10."""
    REMOTE             = 1   # < 1 in 1,500,000
    VERY_LOW           = 2   # 1 in 150,000
    LOW_1              = 3   # 1 in 15,000
    LOW_2              = 4   # 1 in 2,000
    MODERATE_1         = 5   # 1 in 400
    MODERATE_2         = 6   # 1 in 80
    HIGH_1             = 7   # 1 in 20
    HIGH_2             = 8   # 1 in 8
    VERY_HIGH_1        = 9   # 1 in 3
    VERY_HIGH_2        = 10  # > 1 in 2


class FMEADetection(Enum):
    """AIAG detection scale 1-10 (1=best detection)."""
    ABSOLUTE_CERTAINTY   = 1
    VERY_HIGH            = 2
    HIGH                 = 3
    MODERATELY_HIGH      = 4
    MODERATE             = 5
    LOW                  = 6
    VERY_LOW             = 7
    REMOTE               = 8
    VERY_REMOTE          = 9
    ABSOLUTE_UNCERTAINTY = 10


@dataclass
class FailureMode:
    """Individual failure mode entry in FMEA table."""
    fm_id: str
    component: str
    component_function: str
    failure_mode: str               # How the component fails
    failure_effect_local: str       # Effect on subsystem
    failure_effect_system: str      # Effect on overall system
    failure_cause: str              # Root cause / mechanism
    failure_mechanism: str          # Physical/chemical mechanism

    # AIAG ratings (1-10)
    severity: int = 5
    occurrence: int = 5
    detection: int = 5

    # Calculated
    rpn: int = 0                    # Risk Priority Number = S × O × D

    # Detection methods
    current_controls_prevention: str = ""
    current_controls_detection: str = ""

    # Corrective actions
    recommended_actions: str = ""
    responsible_person: str = ""
    target_date: str = ""
    action_results: str = ""

    # After actions
    severity_revised: int = 0
    occurrence_revised: int = 0
    detection_revised: int = 0
    rpn_revised: int = 0

    # Classification
    characteristic: str = ""        # Safety, regulatory, etc.
    item_function: str = ""

    def __post_init__(self):
        self.rpn = self.severity * self.occurrence * self.detection
        if self.severity_revised > 0:
            self.rpn_revised = self.severity_revised * self.occurrence_revised * self.detection_revised

    @property
    def risk_level(self) -> str:
        if self.rpn >= 200:   return "CRITICAL"
        elif self.rpn >= 125: return "HIGH"
        elif self.rpn >= 60:  return "MEDIUM"
        else:                 return "LOW"

    @property
    def risk_color(self) -> str:
        return {"CRITICAL": "#ff0000", "HIGH": "#ff8c00",
                "MEDIUM": "#ffcc00", "LOW": "#00cc66"}[self.risk_level]

    @property
    def rpn_reduction_pct(self) -> float:
        if self.rpn_revised > 0 and self.rpn > 0:
            return (1 - self.rpn_revised / self.rpn) * 100
        return 0.0


class FMEAAnalyzer:
    """
    Automated FMEA Analysis System.

    Features:
    - Automatic RPN calculation (Severity × Occurrence × Detection)
    - Risk ranking and prioritization (RPN ≥ 200 = Critical)
    - Corrective action generation based on failure mode
    - AIAG standard scales implementation
    - Before/after RPN tracking
    - Pareto analysis (20% of failure modes → 80% of risk)
    - Export to structured report format

    Failure mode library covers:
    - Electrical failures (short, open, degradation)
    - Mechanical failures (wear, fatigue, corrosion, fracture)
    - Process failures (contamination, misalignment, overstress)
    - Software/control failures (logic error, timing, communication)
    - Human errors (assembly, maintenance, calibration)
    """

    # Standard action templates by failure mechanism
    ACTION_TEMPLATES = {
        "wear":           ("Visual inspection, wear measurement",
                           "Replace with hardened material, improve lubrication schedule",
                           "Maintenance Dept."),
        "fatigue":        ("Vibration monitoring, crack detection PT/UT",
                           "Reduce stress concentration, apply surface treatment, redesign geometry",
                           "Engineering Dept."),
        "corrosion":      ("Visual inspection, corrosion measurement",
                           "Apply protective coating, change material grade, modify environment",
                           "Corrosion Engineer"),
        "overheating":    ("Temperature monitoring, thermal imaging",
                           "Improve cooling, reduce load, install thermal protection relay",
                           "Electrical Dept."),
        "contamination":  ("Oil/fluid analysis, particle counting",
                           "Improve sealing, increase filter frequency, cleaner procedures",
                           "Process Engineer"),
        "vibration":      ("Vibration analysis (FFT), accelerometers",
                           "Dynamic balancing, alignment correction, damping mounts",
                           "Reliability Engineer"),
        "electrical":     ("Insulation resistance test, electrical measurements",
                           "Replace insulation, check connections, install surge protection",
                           "Electrical Dept."),
        "software":       ("Functional testing, watchdog monitoring",
                           "Code review, add error handling, implement redundancy",
                           "Software Engineer"),
        "misalignment":   ("Laser alignment measurement",
                           "Realign per manufacturer spec, add alignment indicators",
                           "Maintenance Dept."),
        "fracture":       ("Visual inspection, NDT (PT, UT, RT)",
                           "Replace part immediately, investigate overload cause, add safety factor",
                           "Quality Dept."),
        "default":        ("Inspection and measurement",
                           "Investigate root cause, apply corrective maintenance",
                           "Maintenance Dept."),
    }

    def __init__(self):
        self.failure_modes: List[FailureMode] = []
        self._analyzed = False

    def add_failure_mode(self, fm: FailureMode):
        """Add failure mode to FMEA."""
        fm.rpn = fm.severity * fm.occurrence * fm.detection
        self.failure_modes.append(fm)

    def auto_generate_actions(self):
        """Auto-populate recommended actions based on failure mechanism."""
        for fm in self.failure_modes:
            mechanism = fm.failure_mechanism.lower()
            template = self.ACTION_TEMPLATES.get(
                next((k for k in self.ACTION_TEMPLATES if k in mechanism),
                     "default"),
                self.ACTION_TEMPLATES["default"]
            )
            if not fm.current_controls_detection:
                fm.current_controls_detection = template[0]
            if not fm.recommended_actions:
                fm.recommended_actions = template[1]
            if not fm.responsible_person:
                fm.responsible_person = template[2]

    def compute_revised_rpn(self, fm_id: str, s_new: int = 0,
                             o_new: int = 0, d_new: int = 0):
        """Update RPN after corrective actions."""
        for fm in self.failure_modes:
            if fm.fm_id == fm_id:
                fm.severity_revised   = s_new or fm.severity
                fm.occurrence_revised = o_new or max(1, fm.occurrence - 2)
                fm.detection_revised  = d_new or max(1, fm.detection - 2)
                fm.rpn_revised = fm.severity_revised * fm.occurrence_revised * fm.detection_revised
                break

    def analyze(self) -> Dict:
        """Run complete FMEA analysis."""
        if not self.failure_modes:
            return {"error": "No failure modes defined"}

        self.auto_generate_actions()

        # Sort by RPN
        sorted_fms = sorted(self.failure_modes, key=lambda f: f.rpn, reverse=True)

        # Risk levels
        critical = [f for f in self.failure_modes if f.rpn >= 200]
        high     = [f for f in self.failure_modes if 125 <= f.rpn < 200]
        medium   = [f for f in self.failure_modes if 60 <= f.rpn < 125]
        low      = [f for f in self.failure_modes if f.rpn < 60]

        # Statistics
        rpns = [f.rpn for f in self.failure_modes]
        total_rpn = sum(rpns)

        # Pareto: cumulative RPN sorted
        pareto_threshold = total_rpn * 0.80
        pareto_cum = 0
        pareto_count = 0
        for fm in sorted_fms:
            pareto_cum += fm.rpn
            pareto_count += 1
            if pareto_cum >= pareto_threshold:
                break

        # Component risk summary
        component_risk = {}
        for fm in self.failure_modes:
            if fm.component not in component_risk:
                component_risk[fm.component] = {"rpn_sum": 0, "n_modes": 0, "max_rpn": 0}
            component_risk[fm.component]["rpn_sum"] += fm.rpn
            component_risk[fm.component]["n_modes"] += 1
            component_risk[fm.component]["max_rpn"] = max(
                component_risk[fm.component]["max_rpn"], fm.rpn
            )

        self._analyzed = True

        return {
            "summary": {
                "n_failure_modes": len(self.failure_modes),
                "n_critical": len(critical),
                "n_high": len(high),
                "n_medium": len(medium),
                "n_low": len(low),
                "total_rpn": total_rpn,
                "avg_rpn": round(np.mean(rpns), 1),
                "max_rpn": max(rpns),
                "pareto_count": pareto_count,
                "pareto_pct": round(pareto_count / len(self.failure_modes) * 100, 1),
            },
            "top_failure_modes": [
                {
                    "fm_id": fm.fm_id,
                    "component": fm.component,
                    "failure_mode": fm.failure_mode,
                    "failure_cause": fm.failure_cause,
                    "effect_system": fm.failure_effect_system,
                    "S": fm.severity, "O": fm.occurrence, "D": fm.detection,
                    "RPN": fm.rpn, "risk_level": fm.risk_level,
                    "detection_method": fm.current_controls_detection,
                    "recommended_action": fm.recommended_actions,
                    "responsible": fm.responsible_person,
                    "rpn_revised": fm.rpn_revised,
                    "rpn_reduction_pct": fm.rpn_reduction_pct,
                }
                for fm in sorted_fms[:15]
            ],
            "component_risk": sorted(
                [{"component": k, **v} for k, v in component_risk.items()],
                key=lambda x: x["rpn_sum"], reverse=True
            ),
            "all_failure_modes": [
                {
                    "fm_id": fm.fm_id, "component": fm.component,
                    "failure_mode": fm.failure_mode, "failure_cause": fm.failure_cause,
                    "failure_mechanism": fm.failure_mechanism,
                    "effect_local": fm.failure_effect_local,
                    "effect_system": fm.failure_effect_system,
                    "S": fm.severity, "O": fm.occurrence, "D": fm.detection,
                    "RPN": fm.rpn, "risk_level": fm.risk_level,
                    "prevention": fm.current_controls_prevention,
                    "detection": fm.current_controls_detection,
                    "action": fm.recommended_actions,
                    "responsible": fm.responsible_person,
                    "target_date": fm.target_date,
                    "S_rev": fm.severity_revised, "O_rev": fm.occurrence_revised,
                    "D_rev": fm.detection_revised, "RPN_rev": fm.rpn_revised,
                }
                for fm in sorted_fms
            ]
        }
