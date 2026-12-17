"""
DIGITWIN: Multi-Sector Infrastructure Graph Engine
Implements topological cascade simulation across Power, Water, Healthcare,
Telecom, and Transport networks using NetworkX.

Features:
- Shared region- and hazard-aware shock initializer (Bhimavaram & Palakollu)
- Time-aware cascading failure propagation (T+0h to T+24h)
- Dual-feed redundancy and partial operational degradation modeling
- Separation of physical utility feeds vs transport crew-access constraints
- Backup diesel generator and BESS battery exhaustion curves
- Continuous criticality-weighted resilience scoring
"""

import time
import networkx as nx
from typing import List, Dict, Any, Optional

ACCESS_DEPENDENCY_MARKERS = ("access", "ambulance", "repair crew")


def is_access_edge(dependency_type: Optional[str]) -> bool:
    """Returns True if an edge models physical road/crew/ambulance access rather than utility flow."""
    dep_lower = (dependency_type or "").lower()
    return any(marker in dep_lower for marker in ACCESS_DEPENDENCY_MARKERS)


def resolve_scenario_disruptions(
    scenario_id: str,
    region: Optional[str] = "bhimavaram",
    default_disruptions: Optional[List[str]] = None,
    cyclone_severity: Optional[str] = "cat4",
    surge_radius_km: Optional[float] = 12.0,
) -> List[str]:
    """
    Resolves initial hazard-impacted asset IDs consistently for the active
    scenario, geographic region, cyclone intensity, and storm surge reach.
    """
    reg = (region or "bhimavaram").lower()
    scen = (scenario_id or "flood").lower()
    sev = (cyclone_severity or "cat4").lower()
    surge = float(surge_radius_km if surge_radius_km is not None else 12.0)

    if reg == "empty":
        return []

    if scen == "normal":
        return []

    if reg == "palakollu":
        if scen == "flood":
            return ["pwr-pk-1", "wtr-pk-1"]
        if scen == "cyclone":
            if sev == "cat1":
                shocks = ["tel-pk-2", "trn-pk-1"]
            elif sev == "cat3":
                shocks = ["pwr-pk-2", "tel-pk-2"]
            else:  # cat4
                shocks = ["pwr-pk-2", "tel-pk-2", "trn-pk-2"]
            if surge >= 18.0 and "wtr-pk-1" not in shocks:
                shocks.append("wtr-pk-1")
            return shocks
        if scen == "grid_trip":
            return ["pwr-pk-1"]
        return []

    # Default: Bhimavaram Central District (or "all")
    if scen == "flood":
        return ["pwr-1", "wtr-1", "wtr-5"]
    if scen == "cyclone":
        if sev == "cat1":
            shocks = ["tel-3", "trn-2"]
        elif sev == "cat3":
            shocks = ["pwr-2", "tel-1"]
        else:  # cat4
            shocks = ["pwr-2", "tel-1", "trn-3"]
        if surge >= 18.0:
            for extra in ("pwr-5", "wtr-3"):
                if extra not in shocks:
                    shocks.append(extra)
        return shocks
    if scen == "grid_trip":
        return ["pwr-3"]

    return list(default_disruptions or [])


class CascadeSimulationEngine:
    """Directed infrastructure network simulator powered by NetworkX."""

    def __init__(self, assets: List[Dict[str, Any]], edges: List[Dict[str, Any]]):
        self.raw_assets = {a["id"]: dict(a) for a in assets}
        self.raw_edges = edges
        self.dangling_edges: List[Dict[str, Any]] = []
        self.graph = nx.DiGraph()
        self._build_graph()

    def _build_graph(self) -> None:
        """Constructs the directed dependency graph and records dangling edge references."""
        self.graph.clear()
        self.dangling_edges = []
        for a_id, a in self.raw_assets.items():
            self.graph.add_node(a_id, **a)

        for e in self.raw_edges:
            from_id = e.get("from_asset_id") or e.get("from")
            to_id = e.get("to_asset_id") or e.get("to")
            dep_type = e.get("dependency_type") or e.get("type", "feeder")
            weight = float(e.get("weight", 1.0))
            if from_id in self.raw_assets and to_id in self.raw_assets:
                self.graph.add_edge(from_id, to_id, dependency_type=dep_type, weight=weight)
            else:
                self.dangling_edges.append({"from_asset_id": from_id, "to_asset_id": to_id, "dependency_type": dep_type})

    def run_simulation(
        self,
        initial_disrupted_ids: List[str],
        time_hour: int = 0,
        manual_fault_ids: Optional[List[str]] = None,
        repaired_ids: Optional[List[str]] = None
    ) -> Dict[str, Any]:
        """
        Executes time-aware cascading failure propagation across the multi-sector graph.
        Uses bounded fixed-point iteration to prevent infinite loops on cycles.
        """
        start_time = time.perf_counter()
        clamped_hour = max(0, min(24, int(time_hour)))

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
            self.graph.nodes[node]["access_blocked_by"] = []

        # 2. Apply initial hazard shocks & manual faults (unless explicitly repaired)
        active_initial_shocks = (set(initial_disrupted_ids) | manual_fault_set) - repaired_set

        for node_id in active_initial_shocks:
            if node_id in self.graph:
                self.graph.nodes[node_id]["status"] = "disrupted"
                self.graph.nodes[node_id]["operational_capacity"] = 0.0
                self.graph.nodes[node_id]["backup_hours_left"] = 0
                is_manual = node_id in manual_fault_set and node_id not in set(initial_disrupted_ids)
                self.graph.nodes[node_id]["failure_reason"] = (
                    "Manual Operator Fault Injection" if is_manual else "Direct Hazard Shock / Physical Damage"
                )
                self.graph.nodes[node_id]["dependency_chain"] = [node_id]

        # 3. Iterative topological cascade propagation loop (bounded against cycles)
        changed = True
        iterations = 0
        max_iterations = 30

        while changed and iterations < max_iterations:
            changed = False
            iterations += 1

            for node in self.graph.nodes:
                if node in active_initial_shocks:
                    continue

                predecessors = list(self.graph.predecessors(node))
                if not predecessors:
                    continue

                # Separate utility feeders from road/bridge access links
                utility_preds = [
                    p for p in predecessors
                    if not is_access_edge(self.graph.edges[p, node].get("dependency_type"))
                ]
                access_preds = [
                    p for p in predecessors
                    if is_access_edge(self.graph.edges[p, node].get("dependency_type"))
                ]

                disrupted_access = [p for p in access_preds if self.graph.nodes[p]["status"] == "disrupted"]
                if disrupted_access:
                    self.graph.nodes[node]["access_blocked_by"] = disrupted_access

                # Classify utility predecessor states
                disrupted_util = [p for p in utility_preds if self.graph.nodes[p]["status"] == "disrupted"]
                degraded_util = [p for p in utility_preds if self.graph.nodes[p]["status"] in ("at_risk", "degraded")]
                operational_util = [p for p in utility_preds if self.graph.nodes[p]["status"] == "operational"]

                backup_cap = int(self.graph.nodes[node].get("backup_cap_hours", 0))
                hours_left = max(0, backup_cap - clamped_hour)
                self.graph.nodes[node]["backup_hours_left"] = hours_left

                # Explicit operator repair restores utility on emergency auxiliary / bypass unless still unpowered
                has_redundancy = len(utility_preds) > 1 and len(operational_util) > 0

                if disrupted_util:
                    pred_names = [self.graph.nodes[p].get("name", p) for p in disrupted_util]
                    chain = sorted(set(
                        disrupted_util +
                        [c for p in disrupted_util for c in self.graph.nodes[p].get("dependency_chain", [])]
                    ))

                    if has_redundancy:
                        if self.graph.nodes[node]["status"] != "degraded":
                            self.graph.nodes[node]["status"] = "degraded"
                            self.graph.nodes[node]["operational_capacity"] = 65.0
                            self.graph.nodes[node]["failure_reason"] = (
                                f"Redundant operation: lost feed from {pred_names[0]}; operating on secondary supply"
                            )
                            self.graph.nodes[node]["dependency_chain"] = chain
                            changed = True
                    elif hours_left > 0:
                        if self.graph.nodes[node]["status"] != "at_risk":
                            self.graph.nodes[node]["status"] = "at_risk"
                            self.graph.nodes[node]["operational_capacity"] = 50.0
                            self.graph.nodes[node]["failure_reason"] = (
                                f"Running on backup reserve ({hours_left}h left); lost upstream {', '.join(pred_names[:2])}"
                            )
                            self.graph.nodes[node]["dependency_chain"] = chain
                            changed = True
                    elif node in repaired_set:
                        # Repaired downstream unit running on emergency bypass while upstream repairs proceed
                        if self.graph.nodes[node]["status"] != "degraded":
                            self.graph.nodes[node]["status"] = "degraded"
                            self.graph.nodes[node]["operational_capacity"] = 75.0
                            self.graph.nodes[node]["failure_reason"] = (
                                f"Emergency bypass active post-repair; upstream {', '.join(pred_names[:2])} still offline"
                            )
                            self.graph.nodes[node]["dependency_chain"] = chain
                            changed = True
                    else:
                        if self.graph.nodes[node]["status"] != "disrupted":
                            self.graph.nodes[node]["status"] = "disrupted"
                            self.graph.nodes[node]["operational_capacity"] = 0.0
                            self.graph.nodes[node]["failure_reason"] = (
                                f"Cascading outage: lost upstream {', '.join(pred_names[:2])} (backup depleted)"
                            )
                            self.graph.nodes[node]["dependency_chain"] = chain
                            changed = True

                elif degraded_util:
                    if self.graph.nodes[node]["status"] not in ("at_risk", "disrupted", "degraded"):
                        self.graph.nodes[node]["status"] = "degraded"
                        self.graph.nodes[node]["operational_capacity"] = 80.0
                        self.graph.nodes[node]["failure_reason"] = "Sub-optimal upstream pressure / voltage degradation"
                        changed = True

                elif disrupted_access:
                    # Only transport / ambulance access impeded, utility power/water still nominal
                    bridge_names = [self.graph.nodes[p].get("name", p) for p in disrupted_access]
                    if self.graph.nodes[node]["status"] not in ("at_risk", "disrupted", "degraded"):
                        self.graph.nodes[node]["status"] = "degraded"
                        self.graph.nodes[node]["operational_capacity"] = 85.0
                        self.graph.nodes[node]["failure_reason"] = (
                            f"Logistics / Crew Access Restricted: {bridge_names[0]} blocked"
                        )
                        self.graph.nodes[node]["dependency_chain"] = disrupted_access
                        changed = True

        compute_ms = round((time.perf_counter() - start_time) * 1000, 2)

        # 4. Clamp capacity bounds [0.0, 100.0] & compute Continuous Weighted Resilience
        for n in self.graph.nodes:
            raw_cap = float(self.graph.nodes[n].get("operational_capacity", 100.0))
            self.graph.nodes[n]["operational_capacity"] = max(0.0, min(100.0, raw_cap))
            self.graph.nodes[n]["backup_hours_left"] = max(0, int(self.graph.nodes[n].get("backup_hours_left", 0)))

        total_weight = sum(max(1, int(self.graph.nodes[n].get("criticality", 3))) for n in self.graph.nodes)
        if total_weight == 0:
            resilience = 0.0
        else:
            weighted_health = sum(
                max(1, int(self.graph.nodes[n].get("criticality", 3))) * (self.graph.nodes[n]["operational_capacity"] / 100.0)
                for n in self.graph.nodes
            )
            resilience = round(max(0.0, min(100.0, (weighted_health / total_weight) * 100.0)), 1)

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

    def validate_graph_integrity(self) -> Dict[str, Any]:
        """Verifies DAG properties, coordinate bounds, dangling edges, region isolation, and edge validity."""
        raw_cycles = list(nx.simple_cycles(self.graph))
        # Rotate each directed cycle so its lexicographically smallest ID starts first for determinism
        all_cycles = sorted(
            (c[c.index(min(c)):] + c[:c.index(min(c))] for c in raw_cycles if c),
            key=tuple,
        )
        self_loops = sorted(nx.selfloop_edges(self.graph))
        feedback_cycles = [c for c in all_cycles if len(c) > 1]
        isolated = [n for n in self.graph.nodes if self.graph.degree(n) == 0]
        invalid_coords = []
        cross_region_edges = []

        for n, data in self.graph.nodes(data=True):
            lat = data.get("lat")
            lng = data.get("lng")
            if not isinstance(lat, (int, float)) or not isinstance(lng, (int, float)) or not (-90 <= lat <= 90) or not (-180 <= lng <= 180):
                invalid_coords.append(n)

        for u, v in self.graph.edges():
            ru = self.graph.nodes[u].get("region")
            rv = self.graph.nodes[v].get("region")
            if ru and rv and ru != rv:
                cross_region_edges.append((u, v))

        return {
            "is_dag": nx.is_directed_acyclic_graph(self.graph),
            "cycle_count": len(all_cycles),
            "cycles": all_cycles[:10],
            "feedback_cycles": feedback_cycles[:10],
            "self_loops": self_loops,
            "dangling_edges": self.dangling_edges[:20],
            "dangling_edge_count": len(self.dangling_edges),
            "node_count": self.graph.number_of_nodes(),
            "edge_count": self.graph.number_of_edges(),
            "isolated_nodes": isolated,
            "invalid_coordinate_ids": invalid_coords,
            "cross_region_edges": cross_region_edges,
        }
