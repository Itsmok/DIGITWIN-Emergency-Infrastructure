# DIGITWIN – Simulation & Optimization Mathematical Methodology

> **Transparency Principle:** Every equation below corresponds directly to implemented logic in `app/core/graph_engine.py`, `app/core/optimizer.py`, and `js/app.js`. Observed engineering constructs, simplifying assumptions, heuristics, and synthetic parameters are explicitly separated.

---

## 1. Epistemological Classification

| Component | Classification | Implementation Reference |
| :--- | :--- | :--- |
| Directed Acyclic Graph representation $G=(V,E)$ | **Established Engineering Method** | NetworkX `DiGraph` verified via `validate_graph_integrity()` |
| Mixed-Integer Linear Program (0–1 Multi-Knapsack + Precedence) | **Established Engineering Method** | `pywraplp.Solver.CreateSolver("SCIP" / "CBC")` in `app/core/optimizer.py` |
| Discrete degradation tiers (`100%, 85%, 80%, 75%, 65%, 50%, 0%`) | **Simplified Simulation Assumption** | Bounded fixed-point cascade rules in `CascadeSimulationEngine` |
| Linear hourly fuel/battery depletion (`backup_cap_hours - t`) | **Simplified Simulation Assumption** | `clamped_hour` (`0..24h`) deterministic countdown |
| Greedy bridge-first fallback knapsack (`!ORTOOLS_AVAILABLE`) | **Heuristic Approximation** | Used transparently when native OR-Tools libraries are unavailable |
| Asset coordinates, criticality `1..5`, repair costs & durations | **Synthetic Demonstration Parameters** | `[DEMO]` seeded Bhimavaram (22) & Palakollu (10) datasets |
| Real-world predictive accuracy for Andhra Pradesh infrastructure | **Not Yet Validated** | Awaits historical calibration in Phase 4 of APSDMA Pilot |

---

## 2. Graph Representation & Integrity Guarantees
- **Nodes ($v \in V$):** Critical assets across `PWR`, `WTR`, `MED`, `TEL`, `TRN`, carrying `criticality` $w_v \in \{1..5\}$, `backup_cap_hours` $B_v \ge 0$, `repair_time_hrs` $d_v$, and `repair_cost` $c_v$.
- **Edges ($e=(u,v) \in E$):** Partitioned by `is_access_edge(dependency_type)`:
  - **Utility Edges ($E_{\text{util}}$):** Power feeders, water conduits, fiber/telemetry links.
  - **Physical Access Edges ($E_{\text{acc}}$):** Markers `"access"`, `"ambulance"`, `"repair crew"` (`trn-3 -> pwr-1`, `trn-3 -> trn-4`, `trn-pk-2 -> med-pk-1`). Road disruption impedes emergency access/repairs without falsely blacking out connected power busbars at $T+0\text{h}$.
- **Verified Seed Topology & Legitimate Feedback Support:** Both seeded demonstration subgraphs (**Bhimavaram: 22 nodes / 30 edges**; **Palakollu: 10 nodes / 12 edges**) were audited via `validate_graph_integrity()` (`is_dag = True`, `0` cycles, `0` self-loops, `0` dangling edges, `0` isolated nodes, `0` cross-region edges). Importantly, DIGITWIN does **not** forbid legitimate real-world mutual feedback loops (e.g., power generation <-> cooling water pumping): `CascadeSimulationEngine` uses bounded fixed-point propagation (`max_iterations = 30`) that converges monotonically on bidirectional dependencies, while `validate_graph_integrity()` distinguishes multi-node `feedback_cycles` from structural errors (`self_loops` and `dangling_edges`).

---

## 3. Hazard Initialization & Time-Stepped Cascade Rules
For integer clamped simulation hour $t \in [0, 24]$:
1. Initial hazard shocks $S_0$ (from `resolve_scenario_disruptions`) plus stateless `manual_fault_ids` minus `repaired_ids` are assigned `status = "disrupted"` and capacity $0.0\%$.
2. For each non-shock node $v$ with utility predecessors $U(v)$ and access predecessors $A(v)$:
   - Remaining backup at hour $t$: $b_v(t) = \max(0, B_v - t)$.
   - **Multi-feed redundancy:** If $|U(v)| > 1$ and at least one feed in $U(v)$ remains `operational`, asset $v$ enters `degraded` at **$65\%$ capacity**.
   - **Backup reserve operation:** If utility feed fails without active redundancy and $b_v(t) > 0$, asset $v$ enters `at_risk` at **$50\%$ capacity**.
   - **Operator bypass restoration:** If $v \in \text{repaired\_ids}$ despite upstream outage, $v$ runs in `degraded` emergency bypass at **$75\%$ capacity**.
   - **Complete cascading outage:** If backup is exhausted ($b_v(t) = 0$) and upstream utility remains disrupted, $v$ enters `disrupted` at **$0\%$ capacity**.
   - **Upstream degradation (`at_risk`/`degraded`) propagation:** Direct dependents degrade smoothly to **$80\%$ capacity**; pure access impairment (`disrupted` in $A(v)$) reduces logistics effectiveness to **$85\%$ capacity** and populates `access_blocked_by`.

---

## 4. Resilience Score Calculation
Continuous criticality-weighted infrastructure health:
$$R(t) = \operatorname{clamp}_{[0, 100]}\!\left( \frac{\sum_{v \in V_{\text{region}}} w_v \cdot \left(\frac{\text{cap}_v(t)}{100.0}\right)}{\sum_{v \in V_{\text{region}}} w_v} \times 100 \right)$$
For empty diagnostic regions ($V_{\text{region}} = \emptyset$), $R(t) = 0.0\%$ cleanly without division-by-zero errors. Both Python backend and client JS engine implement this exact formula and are cross-checked independently in automated tests.

---

## 5. Recovery Priority & Resource Constraints
Let $C = \{v \in V_{\text{region}} : \text{status}_v \in \{\text{disrupted}, \text{at\_risk}, \text{degraded}\}\}$. For each $i \in C$ with downstream dependent count $D_i$ and downstream criticality sum $\sum_{k \in \text{desc}(i)} w_k$:
- **`bottleneck_cascade`:** $S_i = 15 w_i + 20 D_i + 6 \sum_{k \in \text{desc}(i)} w_k$
- **`life_safety`:** $S_i = 15 w_i^2 + \text{bonus}_{\text{sector}} + 10 D_i$ ($\text{bonus} = 40$ for `MED`, $25$ for `WTR`)
- **`rapid_feasibility`:** $S_i = 1000 \cdot \frac{20 w_i + 15 D_i}{\max(1, d_i \cdot c_i)}$
- **`balanced`:** $S_i = 20 w_i + 18 D_i + 4 \sum_{k \in \text{desc}(i)} w_k - 1.5 d_i$

**Constraints enforced symmetrically in OR-Tools MIP and Heuristic Solver:**
- $\sum_{i \in C} r_{i,m} x_i \le \text{Avail}_m \quad \forall m \in \{\text{teams}, \text{techs}, \text{vehicles}, \text{heavy}, \text{pumps}, \text{generators}\}$ (non-negative clamping enforced).
- Shift horizon: $d_i > H_{\text{max\_shift}} \implies x_i = 0$.
- Access precedence: For every disrupted blocker $b \in \text{access\_blocked\_by}(i)$, $x_i \le x_b$ (an inland/north facility cannot be repaired before its damaged arterial bridge is repaired or cleared).

**Projected Resilience Gain for Strategy Comparison:**
$$\Delta R = \frac{\sum_{i \in \text{Feasible}} w_i \cdot \left(\frac{100.0 - \text{cap}_i(t)}{100.0}\right)}{\sum_{v \in V_{\text{region}}} w_v} \times 100\%$$
*(Limitation: Projected gain measures direct restored asset weights; indirect downstream cascade recovery is shown qualitatively via `downstream_beneficiaries_count` rather than re-running full secondary graph propagation per candidate subset.)*
