"""
DIGITWIN: Multi-Sector Infrastructure Graph Engine (Phase 2 M2.1)
Implements deterministic, double-buffered topological cascade simulation across
Power (PWR), Water (WTR), Telecom (TEL), Healthcare (MED), and Transport (TRN) networks.

M2.1 Engineering Features:
- Synchronous double-buffered fixed-point iteration in canonical node ID order (preserves valid feedback cycles)
- Explicit per-service-class dependency evaluation (PWR, WTR, TEL, ACCESS, UTILITY) via configurable CascadeModelConfig
- Elimination of cross-sector false OR redundancy (AND/limiting composition across distinct utility classes)
- Edge weight/coupling strength modulation (continuous [0.0, 1.0] propagation & weighted redundant ceilings)
- Separation of physical utility feeds vs localized road/crew/ambulance ACCESS constraints
- Hourly backup reserve countdown curves (T+0h to T+24h) & criticality-weighted resilience scoring
"""

from dataclasses import dataclass, field
import time
import networkx as nx
from typing import Any, Dict, Iterable, List, Optional, Tuple
from app.core.spatial_hazard import resolve_spatial_hazard_exposure

ACCESS_DEPENDENCY_MARKERS = ("access", "ambulance", "repair crew", "corridor")
VALID_SERVICE_CLASSES = ("PWR", "WTR", "TEL", "ACCESS", "UTILITY")


@dataclass
class CascadeModelConfig:
    """
    Configurable parameters governing multi-sector cascade propagation.
    Default values represent documented synthetic engineering assumptions requiring domain expert validation.
    """

    class_aggregation: Dict[str, str] = field(
        default_factory=lambda: {
            "PWR": "redundant_or",
            "WTR": "redundant_or",
            "TEL": "redundant_or",
            "ACCESS": "redundant_or",
            "UTILITY": "redundant_or",
        }
    )
    backup_protected_classes: Tuple[str, ...] = ("PWR", "WTR", "TEL", "UTILITY")
    backup_capacity_floor: float = 0.50
    bypass_capacity_floor: float = 0.75
    redundant_margin_cap: float = 0.95
    access_impact_factor: float = 0.15
    propagate_access_degradation: bool = False
    disruption_threshold_pct: float = 0.5
    max_iterations: int = 0  # 0 => auto-scale to max(30, num_nodes + 5)


DEFAULT_CASCADE_CONFIG = CascadeModelConfig()


def is_access_edge(dependency_type: Optional[str], service_class: Optional[str] = None) -> bool:
    """Returns True if an edge models physical road/crew/ambulance access rather than utility flow."""
    if service_class and service_class.strip().upper() == "ACCESS":
        return True
    dep_lower = (dependency_type or "").lower()
    return any(marker in dep_lower for marker in ACCESS_DEPENDENCY_MARKERS)


def classify_edge_service(
    from_sector: Optional[str] = None,
    dependency_type: Optional[str] = None,
    explicit_service_class: Optional[str] = None,
) -> str:
    """Resolves an edge's explicit service class (PWR, WTR, TEL, ACCESS, or UTILITY)."""
    if explicit_service_class:
        norm = explicit_service_class.strip().upper()
        if norm in VALID_SERVICE_CLASSES:
            return norm
    if is_access_edge(dependency_type):
        return "ACCESS"
    sec = (from_sector or "").strip().upper()
    if sec in ("PWR", "WTR", "TEL"):
        return sec
    dep = (dependency_type or "").lower()
    if any(k in dep for k in ("power", "feeder", "hvdc", "voltage", "grid", "66kv", "microgrid")):
        return "PWR"
    if any(k in dep for k in ("water", "pump", "conduit", "pipeline", "intake", "potable", "dialysis", "cooling")):
        return "WTR"
    if any(k in dep for k in ("fiber", "telecom", "telemetry", "dispatch", "comms", "cell", "mast")):
        return "TEL"
    return "UTILITY"


def resolve_scenario_disruptions(
    scenario_id: str,
    region: Optional[str] = "bhimavaram",
    default_disruptions: Optional[List[str]] = None,
    cyclone_severity: Optional[str] = "cat4",
    surge_radius_km: Optional[float] = 12.0,
    assets: Optional[List[Dict[str, Any]]] = None,
    hazard_geojson: Optional[Dict[str, Any]] = None,
    cyclone_center_lat: Optional[float] = None,
    cyclone_center_lng: Optional[float] = None,
    exposure_only: bool = False,
    pg_conn: Optional[Any] = None,
) -> List[str]:
    """
    Resolves initial hazard-impacted asset IDs via spatial geometry & geodesic distance
    (zero hardcoded asset IDs for flood/cyclone) for the active scenario & region.
    """
    reg = (region or "bhimavaram").lower()
    if reg == "empty" or (scenario_id or "flood").lower() == "normal":
        return []

    target_assets = assets
    if target_assets is None:
        from app.seed_data import SEED_ASSETS
        target_assets = SEED_ASSETS if reg == "all" else [a for a in SEED_ASSETS if a.get("region") == reg]

    scen = (scenario_id or "flood").lower()
    if scen not in ("flood", "cyclone", "grid_trip") and hazard_geojson is None:
        return list(default_disruptions or [])

    exposure = resolve_spatial_hazard_exposure(
        scenario_id=scen,
        assets=target_assets,
        region=reg,
        cyclone_severity=cyclone_severity,
        surge_radius_km=surge_radius_km,
        hazard_geojson=hazard_geojson,
        cyclone_center_lat=cyclone_center_lat,
        cyclone_center_lng=cyclone_center_lng,
        exposure_only=exposure_only,
        pg_conn=pg_conn,
    )
    return list(exposure["shock_ids"])


def _clamp01(val: float) -> float:
    return max(0.0, min(1.0, float(val)))


def _evaluate_class_raw_availability(
    edges: List[Tuple[str, float]],
    prev_avail: Dict[str, float],
    mode: str,
    redundant_margin_cap: float,
) -> Tuple[float, List[str]]:
    """
    Computes raw within-class supply fraction [0.0, 1.0] and names impaired predecessors.
    - Single feed or 'all_required_and': bottleneck min_e (1.0 - w_e * (1.0 - a_u))
    - Multiple feeds under 'redundant_or': min(redundant_margin_cap, max_e(w_e * a_u)) if any feed impaired
    """
    impaired_ids = sorted(u for u, _ in edges if prev_avail.get(u, 1.0) < 0.9999)
    if not impaired_ids:
        return 1.0, []

    if len(edges) == 1 or mode == "all_required_and":
        retained = [1.0 - _clamp01(w) * (1.0 - _clamp01(prev_avail.get(u, 1.0))) for u, w in edges]
        return _clamp01(min(retained)), impaired_ids

    delivered = [_clamp01(w) * _clamp01(prev_avail.get(u, 1.0)) for u, w in edges]
    best_feed = max(delivered)
    if best_feed <= 0.0:
        return 0.0, impaired_ids
    return _clamp01(min(redundant_margin_cap, best_feed)), impaired_ids


class CascadeSimulationEngine:
    """Directed infrastructure network simulator powered by NetworkX with double-buffered fixed-point convergence."""

    def __init__(
        self,
        assets: List[Dict[str, Any]],
        edges: List[Dict[str, Any]],
        config: Optional[CascadeModelConfig] = None,
    ):
        self.raw_assets = {a["id"]: dict(a) for a in sorted(assets, key=lambda x: x["id"])}
        self.raw_edges = sorted(
            edges,
            key=lambda e: (
                str(e.get("from_asset_id") or e.get("from") or ""),
                str(e.get("to_asset_id") or e.get("to") or ""),
                str(e.get("dependency_type") or e.get("type") or ""),
            ),
        )
        self.config = config or DEFAULT_CASCADE_CONFIG
        self.dangling_edges: List[Dict[str, Any]] = []
        self.graph = nx.DiGraph()
        self._build_graph()

    def _build_graph(self) -> None:
        """Constructs the directed dependency graph and tags explicit service classes on every edge."""
        self.graph.clear()
        self.dangling_edges = []
        for a_id in sorted(self.raw_assets.keys()):
            self.graph.add_node(a_id, **self.raw_assets[a_id])

        for e in self.raw_edges:
            from_id = e.get("from_asset_id") or e.get("from")
            to_id = e.get("to_asset_id") or e.get("to")
            dep_type = e.get("dependency_type") or e.get("type", "feeder")
            weight = _clamp01(float(e.get("weight", 1.0)))
            if from_id in self.raw_assets and to_id in self.raw_assets:
                service_class = classify_edge_service(
                    from_sector=self.raw_assets[from_id].get("sector"),
                    dependency_type=dep_type,
                    explicit_service_class=e.get("service_class"),
                )
                self.graph.add_edge(
                    from_id,
                    to_id,
                    dependency_type=dep_type,
                    weight=weight,
                    service_class=service_class,
                )
            else:
                self.dangling_edges.append({
                    "from_asset_id": from_id,
                    "to_asset_id": to_id,
                    "dependency_type": dep_type,
                })

    def run_simulation(
        self,
        initial_disrupted_ids: Iterable[str],
        time_hour: int = 0,
        manual_fault_ids: Optional[Iterable[str]] = None,
        repaired_ids: Optional[Iterable[str]] = None,
        config: Optional[CascadeModelConfig] = None,
        hazard_exposure: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """
        Executes deterministic, double-buffered cascading failure propagation across the multi-sector graph.
        Uses synchronous snapshot updates in sorted node order so valid cyclic subgraphs converge identically.
        """
        cfg = config or self.config
        start_time = time.perf_counter()
        clamped_hour = max(0, min(24, int(time_hour)))

        init_set = set(initial_disrupted_ids or ())
        manual_fault_set = set(manual_fault_ids or ())
        repaired_set = set(repaired_ids or ())
        active_initial_shocks = (init_set | manual_fault_set) - repaired_set

        sorted_nodes = sorted(self.graph.nodes)
        # Pre-index incoming edges per node grouped deterministically by service_class
        incoming_by_node: Dict[str, Dict[str, List[Tuple[str, float]]]] = {}
        for n in sorted_nodes:
            grouped: Dict[str, List[Tuple[str, float]]] = {}
            for p in sorted(self.graph.predecessors(n)):
                edata = self.graph.edges[p, n]
                sclass = edata.get("service_class") or classify_edge_service(
                    self.graph.nodes[p].get("sector"),
                    edata.get("dependency_type"),
                )
                grouped.setdefault(sclass, []).append((p, _clamp01(float(edata.get("weight", 1.0)))))
            incoming_by_node[n] = grouped

        # 1. Initialize snapshot buffers cleanly
        shock_reasons = (hazard_exposure or {}).get("shock_reasons") or {}
        exposure_map = (hazard_exposure or {}).get("per_asset") or {}
        prev_state: Dict[str, Dict[str, Any]] = {}
        for node_id in sorted_nodes:
            cap_hours = max(0, int(self.graph.nodes[node_id].get("backup_cap_hours", 0)))
            if node_id in active_initial_shocks:
                is_manual = node_id in manual_fault_set and node_id not in init_set
                prev_state[node_id] = {
                    "status": "disrupted",
                    "operational_capacity": 0.0,
                    "utility_avail": 0.0,
                    "backup_hours_left": 0,
                    "failure_reason": "Manual Operator Fault Injection" if is_manual else shock_reasons.get(node_id, "Direct Hazard Shock / Physical Damage"),
                    "dependency_chain": [node_id],
                    "access_blocked_by": [],
                }
            else:
                prev_state[node_id] = {
                    "status": "operational",
                    "operational_capacity": 100.0,
                    "utility_avail": 1.0,
                    "backup_hours_left": cap_hours,
                    "failure_reason": None,
                    "dependency_chain": [],
                    "access_blocked_by": [],
                }

        # 2. Synchronous double-buffered fixed-point iteration
        max_iters = cfg.max_iterations if cfg.max_iterations > 0 else max(30, len(sorted_nodes) + 5)
        iterations = 0
        converged = False

        for _ in range(max_iters):
            iterations += 1
            prev_util_map = {
                n: (prev_state[n]["operational_capacity"] / 100.0 if cfg.propagate_access_degradation else prev_state[n]["utility_avail"])
                for n in sorted_nodes
            }
            prev_cap_map = {n: prev_state[n]["operational_capacity"] / 100.0 for n in sorted_nodes}

            next_state: Dict[str, Dict[str, Any]] = {}
            changed = False

            for node in sorted_nodes:
                grouped_edges = incoming_by_node[node]
                access_edges = grouped_edges.get("ACCESS", [])
                access_blocked = sorted(u for u, _ in access_edges if prev_state[u]["status"] == "disrupted")

                if node in active_initial_shocks:
                    cand_shock = dict(prev_state[node])
                    cand_shock["access_blocked_by"] = access_blocked
                    if cand_shock != prev_state[node]:
                        changed = True
                    next_state[node] = cand_shock
                    continue

                cap_hours = max(0, int(self.graph.nodes[node].get("backup_cap_hours", 0)))
                hours_left = max(0, cap_hours - clamped_hour)

                if not grouped_edges:
                    next_state[node] = {
                        "status": "operational",
                        "operational_capacity": 100.0,
                        "utility_avail": 1.0,
                        "backup_hours_left": cap_hours,
                        "failure_reason": None,
                        "dependency_chain": [],
                        "access_blocked_by": [],
                    }
                    continue

                # Evaluate physical road/crew ACCESS constraint separately from utility supply classes
                access_factor = 1.0
                access_impaired: List[str] = []
                if access_edges:
                    raw_acc, access_impaired = _evaluate_class_raw_availability(
                        access_edges,
                        prev_cap_map,
                        cfg.class_aggregation.get("ACCESS", "redundant_or"),
                        cfg.redundant_margin_cap,
                    )
                    if access_impaired:
                        access_factor = 1.0 - _clamp01(cfg.access_impact_factor) * (1.0 - raw_acc)

                # Evaluate each utility service class independently, then compose via limiting bottleneck (AND across sectors)
                util_classes = sorted(c for c in grouped_edges.keys() if c != "ACCESS")
                class_results: Dict[str, float] = {}
                impaired_sources: List[str] = []
                used_backup = False
                used_bypass = False
                limiting_class = None
                limiting_raw = 1.0

                for sclass in util_classes:
                    agg_mode = cfg.class_aggregation.get(sclass, "redundant_or")
                    raw_avail, imp = _evaluate_class_raw_availability(
                        grouped_edges[sclass],
                        prev_util_map,
                        agg_mode,
                        cfg.redundant_margin_cap,
                    )
                    if imp:
                        impaired_sources.extend(imp)

                    eff_avail = raw_avail
                    if raw_avail < 0.9999:
                        if raw_avail < limiting_raw:
                            limiting_raw = raw_avail
                            limiting_class = sclass
                        if hours_left > 0 and sclass in cfg.backup_protected_classes and raw_avail < cfg.backup_capacity_floor - 1e-9:
                            eff_avail = max(raw_avail, cfg.backup_capacity_floor)
                            used_backup = True
                        elif node in repaired_set and raw_avail < cfg.bypass_capacity_floor - 1e-9:
                            eff_avail = max(raw_avail, cfg.bypass_capacity_floor)
                            used_bypass = True

                    class_results[sclass] = eff_avail

                utility_avail = min(class_results.values()) if class_results else 1.0
                combined_cap = round(max(0.0, min(100.0, utility_avail * access_factor * 100.0)), 1)

                # Build provenance chain & transparent human-readable reason
                all_imp = sorted(set(impaired_sources + access_impaired))
                chain = sorted(set(
                    all_imp +
                    [c for p in all_imp for c in prev_state[p].get("dependency_chain", [])]
                ))

                if combined_cap <= cfg.disruption_threshold_pct:
                    combined_cap = 0.0
                    new_status = "disrupted"
                    imp_names = [self.graph.nodes[p].get("name", p) for p in sorted(set(impaired_sources))]
                    reason = (
                        f"Cascading {limiting_class or 'utility'} outage: lost upstream {', '.join(imp_names[:2])}"
                        + (" (backup depleted)" if cap_hours > 0 and hours_left == 0 else "")
                    )
                elif used_bypass:
                    new_status = "degraded"
                    imp_names = [self.graph.nodes[p].get("name", p) for p in sorted(set(impaired_sources))]
                    reason = f"Emergency bypass active post-repair; upstream {', '.join(imp_names[:2])} still impaired"
                elif used_backup:
                    new_status = "at_risk"
                    imp_names = [self.graph.nodes[p].get("name", p) for p in sorted(set(impaired_sources))]
                    reason = f"Running on backup reserve ({hours_left}h left); lost {limiting_class or 'utility'} feed from {', '.join(imp_names[:2])}"
                elif combined_cap < 99.95:
                    new_status = "degraded"
                    if not impaired_sources and access_impaired:
                        bridge_names = [self.graph.nodes[p].get("name", p) for p in access_impaired]
                        reason = f"Logistics / Crew Access Restricted: {bridge_names[0]} blocked"
                    elif len(grouped_edges.get(limiting_class or "", [])) > 1 and limiting_raw > 0.0:
                        imp_names = [self.graph.nodes[p].get("name", p) for p in sorted(set(impaired_sources))]
                        reason = f"Redundant {limiting_class} operation ({combined_cap:.0f}%): lost {imp_names[0]}; operating on weighted secondary feed"
                    else:
                        reason = f"Upstream {limiting_class or 'utility'} degradation / weighted partial loss ({combined_cap:.0f}%)"
                else:
                    combined_cap = 100.0
                    new_status = "operational"
                    reason = None
                    chain = []

                cand = {
                    "status": new_status,
                    "operational_capacity": combined_cap,
                    "utility_avail": utility_avail,
                    "backup_hours_left": hours_left,
                    "failure_reason": reason,
                    "dependency_chain": chain,
                    "access_blocked_by": access_blocked,
                }
                if cand != prev_state[node]:
                    changed = True
                next_state[node] = cand

            prev_state = next_state
            if not changed:
                converged = True
                break

        # 3. Write converged snapshot back onto graph nodes & compute Continuous Weighted Resilience
        for n in sorted_nodes:
            st = prev_state[n]
            exp = exposure_map.get(n) or {}
            self.graph.nodes[n]["status"] = st["status"]
            self.graph.nodes[n]["operational_capacity"] = max(0.0, min(100.0, float(st["operational_capacity"])))
            self.graph.nodes[n]["backup_hours_left"] = max(0, int(st["backup_hours_left"]))
            self.graph.nodes[n]["failure_reason"] = st["failure_reason"]
            self.graph.nodes[n]["dependency_chain"] = st["dependency_chain"]
            self.graph.nodes[n]["access_blocked_by"] = st["access_blocked_by"]
            self.graph.nodes[n]["hazard_exposed"] = bool(exp.get("hazard_exposed", False))
            self.graph.nodes[n]["exposure_status"] = exp.get("exposure_status", "unexposed")
            self.graph.nodes[n]["hazard_distance_m"] = exp.get("hazard_distance_m")
            self.graph.nodes[n]["damage_basis"] = exp.get(
                "damage_basis",
                "manual_fault" if (n in manual_fault_set and n not in repaired_set) else "nominal",
            )

        compute_ms = round((time.perf_counter() - start_time) * 1000, 2)

        total_weight = sum(max(1, int(self.graph.nodes[n].get("criticality", 3))) for n in sorted_nodes)
        if total_weight == 0:
            resilience = 0.0
        else:
            weighted_health = sum(
                max(1, int(self.graph.nodes[n].get("criticality", 3))) * (self.graph.nodes[n]["operational_capacity"] / 100.0)
                for n in sorted_nodes
            )
            resilience = round(max(0.0, min(100.0, (weighted_health / total_weight) * 100.0)), 1)

        operational_cnt = sum(1 for n in sorted_nodes if self.graph.nodes[n]["status"] == "operational")
        at_risk_cnt = sum(1 for n in sorted_nodes if self.graph.nodes[n]["status"] in ("at_risk", "degraded"))
        disrupted_cnt = sum(1 for n in sorted_nodes if self.graph.nodes[n]["status"] == "disrupted")

        result_assets = [dict(self.graph.nodes[n]) for n in sorted_nodes]
        self.last_run_params = {
            "initial_disrupted_ids": list(init_set),
            "time_hour": clamped_hour,
            "manual_fault_ids": list(manual_fault_set),
            "repaired_ids": list(repaired_set),
            "hazard_exposure": hazard_exposure,
            "config": cfg,
        }

        return {
            "resilience_score": resilience,
            "operational_count": operational_cnt,
            "at_risk_count": at_risk_cnt,
            "disrupted_count": disrupted_cnt,
            "compute_time_ms": compute_ms,
            "iterations": iterations,
            "converged": converged,
            "assets": result_assets,
        }

    def get_downstream_beneficiaries(self, asset_id: str) -> List[str]:
        """Returns all assets that transitively depend on this node."""
        if asset_id not in self.graph:
            return []
        try:
            return sorted(nx.descendants(self.graph, asset_id))
        except Exception:
            return []

    def get_upstream_dependencies(self, asset_id: str) -> List[str]:
        """Returns all assets that this node transitively depends upon."""
        if asset_id not in self.graph:
            return []
        try:
            return sorted(nx.ancestors(self.graph, asset_id))
        except Exception:
            return []

    def validate_graph_integrity(self) -> Dict[str, Any]:
        """Verifies topology properties, distinguishes feedback cycles from self-loops, and checks bounds."""
        raw_cycles = list(nx.simple_cycles(self.graph))
        all_cycles = sorted(
            (c[c.index(min(c)):] + c[:c.index(min(c))] for c in raw_cycles if c),
            key=tuple,
        )
        self_loops = sorted(nx.selfloop_edges(self.graph))
        feedback_cycles = [c for c in all_cycles if len(c) > 1]
        isolated = sorted(n for n in self.graph.nodes if self.graph.degree(n) == 0)
        invalid_coords = []
        cross_region_edges = []

        for n in sorted(self.graph.nodes):
            data = self.graph.nodes[n]
            lat = data.get("lat")
            lng = data.get("lng")
            if not isinstance(lat, (int, float)) or not isinstance(lng, (int, float)) or not (-90 <= lat <= 90) or not (-180 <= lng <= 180):
                invalid_coords.append(n)

        for u, v in sorted(self.graph.edges()):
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
