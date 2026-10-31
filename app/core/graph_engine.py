"""
DIGITWIN: Multi-Sector Infrastructure Graph Engine
Implements topological cascade simulation across Power, Water, Healthcare,
Telecom, and Transport networks using NetworkX.

Features:
- Time-aware cascading failure propagation (T+0h to T+12h)
- Dual-feed redundancy and multi-criteria degradation modeling
- Backup diesel generator and BESS battery exhaustion curves
- Continuous weighted resilience scoring
- Cycle detection and loop prevention
"""

import time
import networkx as nx
from typing import List, Dict, Any, Optional, Set

class CascadeSimulationEngine:
    def __init__(self, assets: List[Dict[str, Any]], edges: List[Dict[str, Any]]):
        self.raw_assets = {a["id"]: dict(a) for a in assets}
        self.raw_edges = edges
        self.graph = nx.DiGraph()
        self._build_graph()

    def _build_graph(self):
        """Constructs the directed dependency graph."""
        self.graph.clear()
        for a_id, a in self.raw_assets.items():
            self.graph.add_node(a_id, **a)

        for e in self.raw_edges:
            from_id = e.get("from_asset_id") or e.get("from")
            to_id = e.get("to_asset_id") or e.get("to")
            dep_type = e.get("dependency_type") or e.get("type", "feeder")
            weight = float(e.get("weight", 1.0))
            if from_id in self.raw_assets and to_id in self.raw_assets:
                self.graph.add_edge(from_id, to_id, dependency_type=dep_type, weight=weight)

    def run_simulation(
        self,
        initial_disrupted_ids: List[str],
        time_hour: int = 0,
        manual_fault_ids: Optional[List[str]] = None,
        repaired_ids: Optional[List[str]] = None
    ) -> Dict[str, Any]:
        """
        Executes time-aware cascading failure propagation across the multi-sector graph.
        """
        start_time = time.perf_counter()

        manual_fault_set = set(manual_fault_ids or [])
        repaired_set = set(repaired_ids or [])

        # 1. Reset all nodes to nominal baseline state
        for node in self.graph.nodes:
            self.graph.nodes[node]["status"] = "operational"
            self.graph.nodes[node]["operational_capacity"] = 100.0
            cap_hours = int(self.graph.nodes[node].get("backup_cap_hours", 0))
            self.graph.nodes[node]["backup_hours_left"] = cap_hours
            self.graph.nodes[node]["failure_reason"] = None
            self.graph.nodes[node]["dependency_chain"] = []

        # 2. Apply initial hazard shocks & manual faults (unless explicitly repaired)
        active_initial_shocks = (set(initial_disrupted_ids) | manual_fault_set) - repaired_set

        for node_id in active_initial_shocks:
            if node_id in self.graph:
                self.graph.nodes[node_id]["status"] = "disrupted"
                self.graph.nodes[node_id]["operational_capacity"] = 0.0
                self.graph.nodes[node_id]["backup_hours_left"] = 0
                self.graph.nodes[node_id]["failure_reason"] = "Direct Hazard Shock / Physical Damage"
                self.graph.nodes[node_id]["dependency_chain"] = [node_id]

        # 3. Iterative topological cascade loop
        changed = True
        iterations = 0
        max_iterations = 30

        while changed and iterations < max_iterations:
            changed = False
            iterations += 1

            for node in self.graph.nodes:
                # If already completely disrupted by initial shock, skip
                if node in active_initial_shocks:
                    continue

                # Inspect incoming suppliers (predecessors in directed dependency graph)
                predecessors = list(self.graph.predecessors(node))
                if not predecessors:
                    continue  # Independent root feeder node

                # Classify predecessor states
                disrupted_preds = [p for p in predecessors if self.graph.nodes[p]["status"] == "disrupted"]
                degraded_preds = [p for p in predecessors if self.graph.nodes[p]["status"] in ("at_risk", "degraded")]
                operational_preds = [p for p in predecessors if self.graph.nodes[p]["status"] == "operational"]

                total_preds = len(predecessors)
                backup_cap = int(self.graph.nodes[node].get("backup_cap_hours", 0))
                hours_left = max(0, backup_cap - time_hour)
                self.graph.nodes[node]["backup_hours_left"] = hours_left

                # Check if this node has redundancy (e.g. primary + auxiliary feeder)
                has_redundancy = total_preds > 1 and len(operational_preds) > 0

                if disrupted_preds:
                    pred_names = [self.graph.nodes[p].get("name", p) for p in disrupted_preds]
                    chain = list(set([p for p in disrupted_preds] + [c for p in disrupted_preds for c in self.graph.nodes[p].get("dependency_chain", [])]))

                    if has_redundancy:
                        # Redundant feed active: partial degradation
                        if self.graph.nodes[node]["status"] != "degraded":
                            self.graph.nodes[node]["status"] = "degraded"
                            self.graph.nodes[node]["operational_capacity"] = 65.0
                            self.graph.nodes[node]["failure_reason"] = f"Redundant operation: lost feed from {pred_names[0]}; operating on secondary supply"
                            self.graph.nodes[node]["dependency_chain"] = chain
                            changed = True
                    else:
                        # All primary feeds disrupted
                        if hours_left > 0:
                            # Operating on internal battery / emergency generator
                            if self.graph.nodes[node]["status"] != "at_risk":
                                self.graph.nodes[node]["status"] = "at_risk"
                                self.graph.nodes[node]["operational_capacity"] = 50.0
                                self.graph.nodes[node]["failure_reason"] = f"Running on backup reserve ({hours_left}h left); lost upstream {', '.join(pred_names[:2])}"
                                self.graph.nodes[node]["dependency_chain"] = chain
                                changed = True
                        else:
                            # Backup exhausted -> Complete outage
                            if self.graph.nodes[node]["status"] != "disrupted":
                                self.graph.nodes[node]["status"] = "disrupted"
                                self.graph.nodes[node]["operational_capacity"] = 0.0
                                self.graph.nodes[node]["failure_reason"] = f"Cascading outage: lost upstream {', '.join(pred_names[:2])} (backup depleted)"
                                self.graph.nodes[node]["dependency_chain"] = chain
                                changed = True

                elif degraded_preds and not disrupted_preds:
                    # Upstream suppliers are degraded -> minor throughput reduction
                    if self.graph.nodes[node]["status"] not in ("at_risk", "disrupted", "degraded"):
                        self.graph.nodes[node]["status"] = "degraded"
                        self.graph.nodes[node]["operational_capacity"] = 80.0
                        self.graph.nodes[node]["failure_reason"] = "Sub-optimal upstream pressure / voltage degradation"
                        changed = True

        compute_ms = round((time.perf_counter() - start_time) * 1000, 2)

        # 4. Continuous Weighted Resilience Calculation
        total_weight = sum(self.graph.nodes[n].get("criticality", 3) for n in self.graph.nodes)
        weighted_health = sum(
            self.graph.nodes[n].get("criticality", 3) * (self.graph.nodes[n].get("operational_capacity", 100.0) / 100.0)
            for n in self.graph.nodes
        )
        resilience = round((weighted_health / max(1, total_weight)) * 100, 1)

        operational_cnt = sum(1 for n in self.graph.nodes if self.graph.nodes[n]["status"] == "operational")
        at_risk_cnt = sum(1 for n in self.graph.nodes if self.graph.nodes[n]["status"] in ("at_risk", "degraded"))
        disrupted_cnt = sum(1 for n in self.graph.nodes if self.graph.nodes[n]["status"] == "disrupted")

        result_assets = [dict(self.graph.nodes[n]) for n in self.graph.nodes]

        return {
            "resilience_score": resilience,
            "operational_count": operational_cnt,
            "at_risk_count": at_risk_cnt,
            "disrupted_count": disrupted_cnt,
            "compute_time_ms": compute_ms,
            "assets": result_assets
        }

    def get_downstream_beneficiaries(self, asset_id: str) -> List[str]:
        """Returns all assets that transitively depend on this node."""
        if asset_id not in self.graph:
            return []
        try:
            return list(nx.descendants(self.graph, asset_id))
        except Exception:
            return []

    def get_upstream_dependencies(self, asset_id: str) -> List[str]:
        """Returns all assets that this node transitively depends upon."""
        if asset_id not in self.graph:
            return []
        try:
            return list(nx.ancestors(self.graph, asset_id))
        except Exception:
            return []
