"""
Fault Tree Analysis (FTA) Engine
IEC 61025 — Fault Tree Analysis standard

Implements:
- Boolean logic gates (AND, OR, NOT, XOR, VOTING)
- Minimal cut sets calculation (Fussell-Vesely method)
- Probability propagation (top-down and bottom-up)
- Importance measures (Birnbaum, Fussell-Vesely, Criticality)
- Importance ranking for maintenance prioritization

Author: Wassim BELAID
"""

import numpy as np
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Set, Tuple
from enum import Enum
from itertools import combinations
import json


class GateType(Enum):
    OR      = "OR"
    AND     = "AND"
    NOT     = "NOT"
    XOR     = "XOR"
    VOTING  = "VOTING"   # k-out-of-n gate


class EventType(Enum):
    BASIC       = "basic"       # Basic failure event (leaf)
    INTERMEDIATE= "intermediate" # Intermediate event (gate output)
    TOP         = "top"         # Top event (system failure)
    UNDEVELOPED = "undeveloped"  # Not further developed
    CONDITIONING= "conditioning" # Conditioning event


@dataclass
class FTAEvent:
    """Node in the fault tree."""
    event_id: str
    name: str
    description: str
    event_type: EventType
    gate_type: Optional[GateType] = None
    probability: float = 0.0          # Failure probability (0-1)
    failure_rate_per_h: float = 0.0    # λ (failures per hour)
    mttr_h: float = 4.0               # Mean time to repair (hours)
    children: List[str] = field(default_factory=list)  # Child event IDs
    parent: Optional[str] = None
    # For voting gates
    k_vote: int = 1                   # k required out of n children
    # Computed fields
    computed_probability: float = 0.0
    importance_birnbaum: float = 0.0
    importance_fv: float = 0.0        # Fussell-Vesely
    importance_criticality: float = 0.0
    # Human-readable
    detection_method: str = ""
    corrective_action: str = ""
    responsible: str = ""
    severity: str = "medium"          # low, medium, high, critical


@dataclass
class MinimalCutSet:
    """A minimal cut set — smallest combination of basic events causing top event."""
    mcs_id: int
    events: List[str]
    order: int              # Number of events in cut set
    probability: float      # Cut set probability
    risk_contribution_pct: float = 0.0
    description: str = ""


class FaultTree:
    """
    Complete Fault Tree Analysis system.

    Implements IEC 61025:
    1. Tree construction from event dictionary
    2. Qualitative analysis (minimal cut sets via Boolean algebra)
    3. Quantitative analysis (probability propagation)
    4. Importance measures (Birnbaum, Fussell-Vesely, Criticality)
    5. Risk ranking and maintenance prioritization

    Usage:
        ft = FaultTree()
        ft.add_event(FTAEvent("TOP", "System Failure", ...))
        ft.add_event(FTAEvent("BE1", "Sensor Failure", probability=0.05))
        ft.connect("TOP", ["BE1", "BE2"], GateType.OR)
        result = ft.analyze()
    """

    def __init__(self, name: str = "System Fault Tree"):
        self.name = name
        self.events: Dict[str, FTAEvent] = {}
        self.top_event_id: Optional[str] = None
        self._mcs: List[MinimalCutSet] = []
        self._analyzed = False

    def add_event(self, event: FTAEvent):
        """Add an event/gate to the fault tree."""
        self.events[event.event_id] = event
        if event.event_type == EventType.TOP:
            self.top_event_id = event.event_id

    def connect(self, parent_id: str, children_ids: List[str],
                gate_type: GateType, k_vote: int = 1):
        """Connect parent to children through a gate."""
        if parent_id not in self.events:
            return
        self.events[parent_id].gate_type = gate_type
        self.events[parent_id].children = children_ids
        self.events[parent_id].k_vote = k_vote
        for cid in children_ids:
            if cid in self.events:
                self.events[cid].parent = parent_id

    def _get_basic_events(self) -> List[str]:
        """Return all basic event IDs."""
        return [eid for eid, ev in self.events.items()
                if ev.event_type == EventType.BASIC]

    def _compute_gate_probability(self, event_id: str) -> float:
        """Recursively compute probability for a gate."""
        event = self.events[event_id]

        if event.event_type == EventType.BASIC:
            return event.probability

        if not event.children:
            return event.probability

        child_probs = [self._compute_gate_probability(cid)
                       for cid in event.children
                       if cid in self.events]

        if not child_probs:
            return 0.0

        gate = event.gate_type

        if gate == GateType.OR:
            # P(A OR B) = 1 - (1-p_A)(1-p_B)...
            result = 1.0 - np.prod([1 - p for p in child_probs])

        elif gate == GateType.AND:
            # P(A AND B) = p_A × p_B × ...
            result = np.prod(child_probs)

        elif gate == GateType.NOT:
            result = 1.0 - child_probs[0] if child_probs else 0.0

        elif gate == GateType.XOR:
            if len(child_probs) == 2:
                result = child_probs[0] * (1 - child_probs[1]) + \
                         child_probs[1] * (1 - child_probs[0])
            else:
                result = sum(child_probs) - 2 * np.prod(child_probs)

        elif gate == GateType.VOTING:
            # k-out-of-n gate
            k = event.k_vote
            n = len(child_probs)
            p_avg = np.mean(child_probs)
            # Binomial approximation
            result = sum(
                np.math.comb(n, i) * p_avg**i * (1 - p_avg)**(n - i)
                for i in range(k, n + 1)
            )
        else:
            result = 0.0

        event.computed_probability = round(float(result), 8)
        return event.computed_probability

    def _find_minimal_cut_sets(self) -> List[MinimalCutSet]:
        """
        Find minimal cut sets using Boolean algebra (Fussell-Vesely algorithm).
        Uses top-down substitution of gates with their children.
        """
        if not self.top_event_id:
            return []

        def get_cuts(event_id: str) -> List[Set[str]]:
            """Recursively get cut sets for an event."""
            event = self.events.get(event_id)
            if event is None:
                return []

            if event.event_type == EventType.BASIC:
                return [{event_id}]

            if not event.children:
                return [{event_id}]

            child_cuts = [get_cuts(cid) for cid in event.children if cid in self.events]

            gate = event.gate_type
            if gate == GateType.OR:
                # Union of cut sets
                result = []
                for cuts in child_cuts:
                    result.extend(cuts)
                return result

            elif gate in (GateType.AND, GateType.VOTING):
                # Cartesian product of cut sets
                result = [set()]
                for cuts in child_cuts:
                    new_result = []
                    for existing in result:
                        for cut in cuts:
                            new_result.append(existing | cut)
                    result = new_result
                return result

            else:
                return []

        raw_cuts = get_cuts(self.top_event_id)

        # Remove non-minimal cut sets
        minimal = []
        for cut in raw_cuts:
            is_minimal = True
            for other in raw_cuts:
                if cut != other and other < cut:
                    is_minimal = False
                    break
            if is_minimal and cut not in minimal:
                minimal.append(cut)

        # Compute cut set probabilities
        mcs_list = []
        top_prob = self._compute_gate_probability(self.top_event_id)

        for i, cut in enumerate(minimal):
            p_cut = np.prod([self.events[eid].probability
                            for eid in cut if eid in self.events])
            risk_pct = p_cut / max(top_prob, 1e-15) * 100

            desc = " AND ".join([
                self.events.get(eid, FTAEvent(eid, eid, "", EventType.BASIC)).name
                for eid in cut
            ])

            mcs_list.append(MinimalCutSet(
                mcs_id=i + 1,
                events=list(cut),
                order=len(cut),
                probability=round(float(p_cut), 10),
                risk_contribution_pct=round(float(risk_pct), 2),
                description=desc,
            ))

        # Sort by probability (highest first)
        mcs_list.sort(key=lambda m: m.probability, reverse=True)
        return mcs_list

    def _compute_importance_measures(self):
        """
        Compute importance measures for all basic events.

        Birnbaum: I_B(i) = P(top | BE_i = 1) - P(top | BE_i = 0)
        Fussell-Vesely: I_FV(i) = ΣP(MCS containing i) / P(top)
        Criticality: I_CR(i) = I_B(i) × p_i / P(top)
        """
        if not self.top_event_id:
            return

        basic_events = self._get_basic_events()
        top_prob = self._compute_gate_probability(self.top_event_id)

        for be_id in basic_events:
            be = self.events[be_id]
            orig_prob = be.probability

            # Birnbaum importance
            be.probability = 1.0
            p_top_1 = self._compute_gate_probability(self.top_event_id)
            be.probability = 0.0
            p_top_0 = self._compute_gate_probability(self.top_event_id)
            be.probability = orig_prob

            birnbaum = p_top_1 - p_top_0

            # Fussell-Vesely importance
            fv_cuts = [mcs for mcs in self._mcs if be_id in mcs.events]
            fv = sum(m.probability for m in fv_cuts) / max(top_prob, 1e-15)

            # Criticality importance
            criticality = birnbaum * orig_prob / max(top_prob, 1e-15)

            be.importance_birnbaum = round(float(birnbaum), 6)
            be.importance_fv = round(float(fv), 6)
            be.importance_criticality = round(float(criticality), 6)

        # Restore top probability
        self._compute_gate_probability(self.top_event_id)

    def analyze(self) -> Dict:
        """
        Run complete FTA analysis.

        Returns:
            Dict with top event probability, minimal cut sets,
            importance measures, and risk ranking.
        """
        if not self.top_event_id:
            return {"error": "No top event defined"}

        # 1. Quantitative analysis
        top_prob = self._compute_gate_probability(self.top_event_id)

        # 2. Minimal cut sets
        self._mcs = self._find_minimal_cut_sets()

        # 3. Importance measures
        self._compute_importance_measures()

        # 4. Risk ranking of basic events
        basic_events = self._get_basic_events()
        risk_ranking = sorted(
            [self.events[be] for be in basic_events],
            key=lambda e: e.importance_criticality,
            reverse=True
        )

        self._analyzed = True

        return {
            "top_event_probability": round(float(top_prob), 8),
            "top_event_name": self.events[self.top_event_id].name,
            "n_minimal_cut_sets": len(self._mcs),
            "n_single_point_failures": sum(1 for m in self._mcs if m.order == 1),
            "minimal_cut_sets": [
                {
                    "id": m.mcs_id,
                    "events": m.events,
                    "order": m.order,
                    "probability": m.probability,
                    "risk_pct": m.risk_contribution_pct,
                    "description": m.description,
                }
                for m in self._mcs
            ],
            "risk_ranking": [
                {
                    "rank": i + 1,
                    "event_id": e.event_id,
                    "name": e.name,
                    "probability": e.probability,
                    "birnbaum": e.importance_birnbaum,
                    "fussell_vesely": e.importance_fv,
                    "criticality": e.importance_criticality,
                    "corrective_action": e.corrective_action,
                    "detection_method": e.detection_method,
                    "responsible": e.responsible,
                    "severity": e.severity,
                }
                for i, e in enumerate(risk_ranking[:10])
            ],
            "tree_summary": {
                "n_events": len(self.events),
                "n_basic_events": len(basic_events),
                "n_gates": len([e for e in self.events.values()
                               if e.event_type in (EventType.INTERMEDIATE, EventType.TOP)]),
            }
        }

    @property
    def mcs(self) -> List[MinimalCutSet]:
        return self._mcs

    def to_dict(self) -> Dict:
        """Export tree structure for visualization."""
        nodes = []
        edges = []
        for eid, ev in self.events.items():
            nodes.append({
                "id": eid,
                "name": ev.name,
                "type": ev.event_type.value,
                "gate": ev.gate_type.value if ev.gate_type else None,
                "probability": ev.probability if ev.event_type == EventType.BASIC
                              else ev.computed_probability,
                "severity": ev.severity,
            })
            for cid in ev.children:
                edges.append({"from": eid, "to": cid})
        return {"nodes": nodes, "edges": edges, "name": self.name}
