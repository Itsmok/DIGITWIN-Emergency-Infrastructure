import time
import networkx as nx
from typing import List, Dict, Any

class CascadeSimulationEngine:
    def __init__(self, assets: List[Dict[str, Any]], edges: List[Dict[str, Any]]):
        self.raw_assets = {a["id"]: dict(a) for a in assets}
        self.raw_edges = edges
        self.graph = nx.DiGraph()
        self._build_graph()

    def _build_graph(self):
        self.graph.clear()
        for a_id, a in self.raw_assets.items():
            self.graph.add_node(a_id, **a)

        for e in self.raw_edges:
            self.graph.add_edge(e["from_asset_id"], e["to_asset_id"], 
                                type=e["dependency_type"], weight=e.get("weight", 1.0))

    def run_simulation(self, initial_disrupted_ids: List[str], time_hour: int = 0) -> Dict[str, Any]:
        """
        Executes time-aware cascading failure propagation across the multi-sector directed graph.
        """
        start_time = time.perf_counter()

        # Reset all nodes to base state
        for node in self.graph.nodes:
            self.graph.nodes[node]["status"] = "operational"
            self.graph.nodes[node]["backup_hours_left"] = self.graph.nodes[node].get("backup_cap_hours", 0)
            self.graph.nodes[node]["failure_reason"] = None

        # Apply initial shock
        for node_id in initial_disrupted_ids:
            if node_id in self.graph:
                self.graph.nodes[node_id]["status"] = "disrupted"
                self.graph.nodes[node_id]["backup_hours_left"] = 0
                self.graph.nodes[node_id]["failure_reason"] = "Direct Hazard Impact"

        # Time-aware cascade loop
        changed = True
        iterations = 0
        max_iterations = 25

        while changed and iterations < max_iterations:
            changed = False
            iterations += 1

            for node in self.graph.nodes:
                if self.graph.nodes[node]["status"] == "disrupted":
                    continue

                # Inspect incoming suppliers (predecessors in directed graph)
                predecessors = list(self.graph.predecessors(node))
                if not predecessors:
                    continue  # Independent root feeder

                failed_predecessors = [p for p in predecessors if self.graph.nodes[p]["status"] == "disrupted"]

                if failed_predecessors:
                    cap = self.graph.nodes[node].get("backup_cap_hours", 0)
                    hours_left = max(0, cap - time_hour)
                    self.graph.nodes[node]["backup_hours_left"] = hours_left

                    if hours_left > 0:
                        if self.graph.nodes[node]["status"] != "at_risk":
                            self.graph.nodes[node]["status"] = "at_risk"
                            supplier_names = [self.graph.nodes[p]["name"] for p in failed_predecessors]
                            self.graph.nodes[node]["failure_reason"] = f"Running on backup ({hours_left}h left; lost {supplier_names[0]})"
                            changed = True
                    else:
                        self.graph.nodes[node]["status"] = "disrupted"
                        supplier_names = [self.graph.nodes[p]["name"] for p in failed_predecessors]
                        self.graph.nodes[node]["failure_reason"] = f"Cascading loss: {', '.join(supplier_names)}"
                        changed = True

        compute_ms = round((time.perf_counter() - start_time) * 1000, 2)

        # Compute metrics
        total_assets = len(self.graph.nodes)
        operational = sum(1 for n in self.graph.nodes if self.graph.nodes[n]["status"] == "operational")
        at_risk = sum(1 for n in self.graph.nodes if self.graph.nodes[n]["status"] == "at_risk")
        disrupted = sum(1 for n in self.graph.nodes if self.graph.nodes[n]["status"] == "disrupted")

        total_weight = sum(self.graph.nodes[n].get("criticality", 3) for n in self.graph.nodes)
        healthy_weight = sum(
            self.graph.nodes[n].get("criticality", 3) if self.graph.nodes[n]["status"] == "operational"
            else (self.graph.nodes[n].get("criticality", 3) * 0.6 if self.graph.nodes[n]["status"] == "at_risk" else 0)
            for n in self.graph.nodes
        )
        resilience = round((healthy_weight / max(1, total_weight)) * 100, 1)

        result_assets = [dict(self.graph.nodes[n]) for n in self.graph.nodes]

        return {
            "resilience_score": resilience,
            "operational_count": operational,
            "at_risk_count": at_risk,
            "disrupted_count": disrupted,
            "compute_time_ms": compute_ms,
            "assets": result_assets
        }

    def get_downstream_beneficiaries(self, asset_id: str) -> List[str]:
        """Returns all assets that transitively depend on this node"""
        if asset_id not in self.graph:
            return []
        # Use NetworkX descendant traversal
        descendants = nx.descendants(self.graph, asset_id)
        return list(descendants)
