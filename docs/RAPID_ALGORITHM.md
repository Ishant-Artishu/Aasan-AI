# RAPID — Resilient Assignment Planning with Incremental Disruption Recovery

## Central Hypothesis
> Strategically distributing spare seating capacity can improve disruption recovery without increasing the number of available seats.

The default run evaluates A, B, C, D and F. The implementation also supports E when requested. Each candidate shares the same room capacity. A solver timeout can leave a candidate unresolved.

## Algorithm Phases

1. **Phase 1 — Initial Feasibility**:
   Builds the conventional comfort-first CP-SAT seating arrangement (`A_COMFORT_FIRST`) under identical hard constraints and total venue capacity.

2. **Phase 2 — Adaptive Seating Reserve**:
   Generates alternative candidate plans using distinct reserve shaping strategies:
   - **Candidate A (`COMFORT_FIRST`)**: Standard soft preference optimization without reserve shaping.
   - **Candidate B (`CONTIGUOUS_FAMILY`)**: Preserves multi-seat spare pockets (≥ 6 and ≥ 4 seats) on eligible tables so unexpected families fit together without relocating seated guests.
   - **Candidate C (`ACCESSIBILITY_AWARE`)**: Preserves spare accessible slots + adjacent caregiver capacity on wheelchair-accessible tables.
   - **Candidate D (`HEATED_ZONE`)**: Retains buffer seats inside active warm zones (H1, H2, H3) to absorb single-heater failures.
   - **Candidate E (`BALANCED_CONTINGENCY`)**: Spreads single-seat buffers across tables.
   - **Candidate F (`COMBINED_RESERVE`)**: Combines contiguous family pockets, accessible buffer slots, and warm-zone headroom.

3. **Phase 3 — Explicit Scenario Generation**:
   Constructs concrete disruption scenarios from the organizer's **Seating Resilience Contract** (`UNEXPECTED_FAMILY`, `ADDITIONAL_WHEELCHAIR`, `HEATER_FAILURE`, `TABLE_UNAVAILABLE`, `FAMILY_CANCELLATION`, `NEW_SEPARATION`, and `COMBINED`).

4. **Phase 4 — Lexicographic Minimum-Disruption Recovery**:
   For each `(candidate, scenario)` pair:
   1. Preserve all hard constraints (capacity, accessibility, caregivers, separations, mandatory thermal).
   2. Accommodate all confirmed & arriving guests where feasible.
   3. Preserve all locked assignments (`locked == True`).
   4. Minimize existing guest table relocations `M = sum_{g in G_existing} (1 - x[g, t_old])`.
   5. When time remains, minimize optional preference degradation subject to `M <= M_best`. A feasible result may still be short of a proven optimum.

5. **Phase 5 — Resilience Scoring**:
   For relocation budget `K`:
   `R(x) = 100 * (verified feasible scenarios with M <= K) / (total specified scenarios)`
   Timeouts are reported honestly as `UNVERIFIED`, never misclassified as mathematically infeasible (`FAILED`).

6. **Phase 6 — Candidate Selection**:
   Ranks feasible candidates lexicographically by:
   1. Verified scenario count (descending)
   2. Worst-case guest relocation among verified cases (ascending)
   3. Mean relocation across verified scenarios (ascending)
   4. Initial preference cost (ascending)
   5. Optimization runtime (ascending)
