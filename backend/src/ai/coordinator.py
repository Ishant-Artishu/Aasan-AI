"""AI Wedding Coordinator with Hinglish/Hindi/English NLP & strict guardrails (Section 10, F18)."""

from __future__ import annotations

import re
from enum import Enum
from typing import Any, Optional

from pydantic import BaseModel, Field

from ..domain import (
    Constraint,
    ConstraintType,
    DisruptionScenario,
    Event,
    Guest,
    ScenarioType,
    SeatingPlan,
    VenueConfig,
)
from ..optimization.recovery_solver import solve_minimum_disruption_recovery
from ..resilience.scenario_generator import apply_scenario_to_state
from ..validation.input_validator import validate_event_inputs

HINDI_NUMBERS: dict[str, int] = {
    "ek": 1, "one": 1, "1": 1,
    "do": 2, "two": 2, "2": 2,
    "teen": 3, "tin": 3, "three": 3, "3": 3,
    "chaar": 4, "char": 4, "four": 4, "4": 4,
    "paanch": 5, "panch": 5, "five": 5, "5": 5,
    "chhe": 6, "che": 6, "six": 6, "6": 6,
    "saat": 7, "sat": 7, "seven": 7, "7": 7,
    "aath": 8, "ath": 8, "eight": 8, "8": 8,
    "nau": 9, "nine": 9, "9": 9,
    "das": 10, "ten": 10, "10": 10,
}


class AiActionType(str, Enum):
    UPDATE_PREFERENCE = "UPDATE_PREFERENCE"
    ADD_CONSTRAINT = "ADD_CONSTRAINT"
    ADD_GUESTS = "ADD_GUESTS"
    SIMULATE_DISRUPTION = "SIMULATE_DISRUPTION"
    REQUEST_CLARIFICATION = "REQUEST_CLARIFICATION"


class AiActionProposal(BaseModel):
    """Pydantic-validated structured proposal awaiting organizer confirmation."""

    proposalId: str
    action: AiActionType
    summary: str
    confidence: float = Field(default=0.9, ge=0.0, le=1.0)
    matchedGuestIds: list[str] = Field(default_factory=list)
    ambiguousCandidates: list[dict[str, str]] = Field(default_factory=list)
    payload: dict[str, Any] = Field(default_factory=dict)
    requiresConfirmation: bool = True


class AiInterpretResponse(BaseModel):
    """Structured response from the AI Wedding Coordinator."""

    originalInstruction: str
    detectedLanguage: str
    proposals: list[AiActionProposal] = Field(default_factory=list)
    guardrailNotes: list[str] = Field(default_factory=list)
    validationWarnings: list[str] = Field(default_factory=list)
    requiresOrganizerApproval: bool = True


class AiWeddingCoordinator:
    """
    Translates English / Hindi / Hinglish organizer instructions into Pydantic-validated
    structured action proposals. Enforces Section 10 guardrails:
      - Never directly publishes plans
      - Never overrides mandatory accessibility constraints
      - Never applies guest relationships without explicit organizer confirmation
      - Never fabricates optimization results
    """

    # ---- Explicit Agent Tools (Section 10) ----

    def get_event_context(self, event: Event, guests: list[Guest], venue: VenueConfig) -> dict[str, Any]:
        return {
            "eventId": event.eventId,
            "eventName": event.eventName,
            "version": event.version,
            "guestCount": len(guests),
            "tableCount": len(venue.tables),
            "warmZones": [z.zoneId for z in venue.warmZones if z.active],
        }

    def find_guest(self, query: str, guests: list[Guest]) -> list[Guest]:
        q = query.strip().lower()
        if not q:
            return []
        exact_id = [g for g in guests if g.guestId.lower() == q]
        if exact_id:
            return exact_id
        raw_tokens = [t for t in q.split() if len(t) >= 2]
        cleaned = re.sub(r"\b(uncle|aunty|auntie|ji|sahab|bhai|sir|madam)\b", "", q).strip()
        tokens = [t for t in cleaned.split() if len(t) >= 2] or raw_tokens
        scored: list[tuple[int, Guest]] = []
        for g in guests:
            name_l = g.name.lower()
            fam_l = g.familyId.lower()
            score = 0
            for tok in tokens:
                if tok in name_l.split():
                    score += 4
                elif tok in name_l:
                    score += 2
                elif tok in fam_l:
                    score += 1
            # Secondary boost if honorific/role word (e.g. "uncle", "dadi") also appears in name
            for rtok in raw_tokens:
                if rtok not in tokens and rtok in name_l.split():
                    score += 2
            if score > 0:
                scored.append((score, g))
        scored.sort(key=lambda x: (-x[0], x[1].guestId))
        if len(scored) >= 2 and scored[0][0] > scored[1][0]:
            return [scored[0][1]]
        return [g for _, g in scored[:8]]

    def get_venue_constraints(self, venue: VenueConfig, constraints: list[Constraint]) -> dict[str, Any]:
        return {
            "tables": [t.tableId for t in venue.tables if t.available],
            "warmZones": [z.zoneId for z in venue.warmZones if z.active],
            "accessibleTables": [t.tableId for t in venue.tables if t.available and t.accessiblePositions > 0],
            "existingConstraintsCount": len(constraints),
        }

    def propose_constraint(
        self,
        proposal_id: str,
        action: AiActionType,
        summary: str,
        matched_ids: list[str],
        payload: dict[str, Any],
        ambiguous: list[dict[str, str]] | None = None,
    ) -> AiActionProposal:
        return AiActionProposal(
            proposalId=proposal_id,
            action=action,
            summary=summary,
            matchedGuestIds=matched_ids,
            ambiguousCandidates=ambiguous or [],
            payload=payload,
            requiresConfirmation=True,
        )

    def validate_constraints(
        self,
        guests: list[Guest],
        venue: VenueConfig,
        constraints: list[Constraint],
    ) -> list[str]:
        res = validate_event_inputs(guests, venue, constraints)
        return res.errors + res.warnings

    def simulate_disruption(
        self,
        scenario: DisruptionScenario,
        guests: list[Guest],
        venue: VenueConfig,
        constraints: list[Constraint],
        plan: Optional[SeatingPlan],
    ) -> dict[str, Any]:
        if not plan or not plan.assignments:
            return {"status": "NO_ACTIVE_PLAN", "message": "Generate an initial seating plan before simulating recovery."}
        dg, dv, dc = apply_scenario_to_state(scenario, guests, venue, constraints, plan.assignments)
        outcome = solve_minimum_disruption_recovery(plan.assignments, dg, dv, dc, time_limit_seconds=3.0)
        return {
            "solverStatus": outcome.solver_status.value,
            "movedGuests": outcome.moved_guests,
            "newGuestsAccommodated": outcome.new_guests_accommodated,
            "failureReason": outcome.failure_reason,
        }

    def preview_recovery(
        self,
        scenario: DisruptionScenario,
        guests: list[Guest],
        venue: VenueConfig,
        constraints: list[Constraint],
        plan: SeatingPlan,
    ) -> dict[str, Any]:
        return self.simulate_disruption(scenario, guests, venue, constraints, plan)

    def explain_result(self, plan: SeatingPlan) -> str:
        return (
            f"Plan {plan.planId} ({plan.strategyName}) achieved solver status {plan.solverStatus.value} "
            f"with preference cost {plan.preferenceCost}, resilience score {plan.resilienceScore}%, "
            f"and {plan.verifiedCount}/{plan.totalScenarios} verified scenarios."
        )

    # ---- Natural Language Interpreter ----

    def interpret(
        self,
        instruction: str,
        event: Event,
        guests: list[Guest],
        venue: VenueConfig,
        constraints: list[Constraint],
    ) -> AiInterpretResponse:
        text = instruction.strip()
        clauses = [c.strip() for c in re.split(r"[.\n;]+|,(?=\s*(?:aur|and|also|plus)\b)|,(?=\s*[A-Z])", text) if c and c.strip()]
        # Also split comma-separated distinct instructions when first clause has a complete action
        expanded_clauses: list[str] = []
        for cl in clauses:
            parts = [p.strip() for p in re.split(r",\s*(?=[A-Za-z]+\s+(?:uncle|aunty|family|ko|and|must)\b)", cl) if p.strip()]
            expanded_clauses.extend(parts)

        proposals: list[AiActionProposal] = []
        prop_idx = 1

        hinglish_markers = ["ko", "ke", "paas", "nahi", "chahiye", "rahe", "bithana", "saath", "kharab", "chaar", "paanch", "dadi", "dada"]
        lower_full = text.lower()
        is_hinglish = any(re.search(rf"\b{m}\b", lower_full) for m in hinglish_markers)
        detected_lang = "Hinglish / Hindi-English" if is_hinglish else "English"

        for clause in expanded_clauses:
            cl = clause.lower()
            pid = f"PROP-{prop_idx:02d}"

            # 1. Extra / unexpected guests arrival
            if any(k in cl for k in ["extra guest", "aa rahe", "arriving", "unexpected", "more guest", "aa rahi", "add guest"]):
                count = self._extract_count(cl, default=2)
                fam_match = re.search(r"([A-Za-z]+)\s+family", clause, re.IGNORECASE)
                fam_name = fam_match.group(1).capitalize() if fam_match else "Unexpected"
                proposals.append(
                    self.propose_constraint(
                        proposal_id=pid,
                        action=AiActionType.ADD_GUESTS,
                        summary=f"Add {count} additional {fam_name} family guest(s)",
                        matched_ids=[],
                        payload={
                            "familyName": fam_name,
                            "guestCount": count,
                            "keepTogether": True,
                        },
                    )
                )
                prop_idx += 1
                continue

            # 2. Warm zone / heater preference
            if any(k in cl for k in ["heater", "warm", "garam", "garmi", "draught", "cold", "thanda"]) and not any(
                k in cl for k in ["fail", "kharab", "band", "broken", "unavailable", "off"]
            ):
                target_query = self._extract_subject_before_ko(clause) or self._extract_person_phrase(clause)
                matches = self.find_guest(target_query, guests)
                if len(matches) == 1:
                    g = matches[0]
                    proposals.append(
                        self.propose_constraint(
                            proposal_id=pid,
                            action=AiActionType.UPDATE_PREFERENCE,
                            summary=f"Set HIGH warmth preference (near warm zone) for {g.name} ({g.guestId})",
                            matched_ids=[g.guestId],
                            payload={"guestId": g.guestId, "warmthPreference": "HIGH", "mandatoryThermal": True},
                        )
                    )
                elif len(matches) > 1:
                    proposals.append(
                        self.propose_constraint(
                            proposal_id=pid,
                            action=AiActionType.REQUEST_CLARIFICATION,
                            summary=f"Multiple guests match '{target_query}' for warm-zone placement. Select the intended guest.",
                            matched_ids=[m.guestId for m in matches[:5]],
                            ambiguous=[{"guestId": m.guestId, "name": m.name, "familyId": m.familyId} for m in matches[:5]],
                            payload={"intendedAction": "UPDATE_PREFERENCE", "warmthPreference": "HIGH", "mandatoryThermal": True},
                        )
                    )
                else:
                    proposals.append(
                        self.propose_constraint(
                            proposal_id=pid,
                            action=AiActionType.REQUEST_CLARIFICATION,
                            summary=f"Could not find guest '{target_query}' for warm-zone placement. Please specify Guest ID or full name.",
                            matched_ids=[],
                            payload={"intendedAction": "UPDATE_PREFERENCE", "query": target_query},
                        )
                    )
                prop_idx += 1
                continue

            # 3. Separation constraint ("nahi hone chahiye", "must not sit", "separate", "alag")
            if any(k in cl for k in ["nahi hone chahiye", "ek table par nahi", "separate", "must not sit", "alag", "apart", "not together"]):
                pair_queries = self._extract_pair_queries(clause)
                if len(pair_queries) >= 2:
                    m1 = self.find_guest(pair_queries[0], guests)
                    m2 = self.find_guest(pair_queries[1], guests)
                    if len(m1) == 1 and len(m2) == 1:
                        proposals.append(
                            self.propose_constraint(
                                proposal_id=pid,
                                action=AiActionType.ADD_CONSTRAINT,
                                summary=f"Mandatory separation: {m1[0].name} ({m1[0].guestId}) and {m2[0].name} ({m2[0].guestId}) must not share a table",
                                matched_ids=[m1[0].guestId, m2[0].guestId],
                                payload={"type": ConstraintType.SEPARATION.value, "guestIds": [m1[0].guestId, m2[0].guestId], "hard": True},
                            )
                        )
                    else:
                        amb = [{"guestId": m.guestId, "name": f"{m.name} ({m.familyId})", "familyId": m.familyId} for m in (m1[:3] + m2[:3])]
                        proposals.append(
                            self.propose_constraint(
                                proposal_id=pid,
                                action=AiActionType.REQUEST_CLARIFICATION,
                                summary=f"Resolve guest identities for separation between '{pair_queries[0]}' and '{pair_queries[1]}'",
                                matched_ids=[x["guestId"] for x in amb],
                                ambiguous=amb,
                                payload={"intendedAction": "ADD_CONSTRAINT", "type": ConstraintType.SEPARATION.value, "pairQueries": pair_queries},
                            )
                        )
                    prop_idx += 1
                    continue

            # 4. Grouping constraint ("saath bithana", "together", "must sit with")
            if any(k in cl for k in ["saath", "together", "must sit with", "ek saath", "same table"]):
                pair_queries = self._extract_pair_queries(clause)
                if len(pair_queries) >= 2:
                    m1 = self.find_guest(pair_queries[0], guests)
                    m2 = self.find_guest(pair_queries[1], guests)
                    if len(m1) == 1 and len(m2) == 1:
                        proposals.append(
                            self.propose_constraint(
                                proposal_id=pid,
                                action=AiActionType.ADD_CONSTRAINT,
                                summary=f"Mandatory grouping: {m1[0].name} ({m1[0].guestId}) and {m2[0].name} ({m2[0].guestId}) must sit together",
                                matched_ids=[m1[0].guestId, m2[0].guestId],
                                payload={"type": ConstraintType.GROUPING.value, "guestIds": [m1[0].guestId, m2[0].guestId], "hard": True},
                            )
                        )
                    else:
                        amb = [{"guestId": m.guestId, "name": f"{m.name} ({m.familyId})", "familyId": m.familyId} for m in (m1[:3] + m2[:3])]
                        proposals.append(
                            self.propose_constraint(
                                proposal_id=pid,
                                action=AiActionType.REQUEST_CLARIFICATION,
                                summary=f"Resolve guest identities to seat '{pair_queries[0]}' and '{pair_queries[1]}' together",
                                matched_ids=[x["guestId"] for x in amb],
                                ambiguous=amb,
                                payload={"intendedAction": "ADD_CONSTRAINT", "type": ConstraintType.GROUPING.value},
                            )
                        )
                    prop_idx += 1
                    continue

            # 5. Wheelchair / accessibility request
            if any(k in cl for k in ["wheelchair", "accessible", "accessibility", "ramp"]):
                target_query = self._extract_subject_before_ko(clause) or self._extract_person_phrase(clause)
                matches = self.find_guest(target_query, guests)
                if len(matches) == 1:
                    g = matches[0]
                    proposals.append(
                        self.propose_constraint(
                            proposal_id=pid,
                            action=AiActionType.UPDATE_PREFERENCE,
                            summary=f"Mark {g.name} ({g.guestId}) as requiring wheelchair-accessible seating",
                            matched_ids=[g.guestId],
                            payload={"guestId": g.guestId, "accessibilityRequired": True},
                        )
                    )
                else:
                    proposals.append(
                        self.propose_constraint(
                            proposal_id=pid,
                            action=AiActionType.REQUEST_CLARIFICATION,
                            summary=f"Clarify guest requiring wheelchair seating ('{target_query or clause}')",
                            matched_ids=[m.guestId for m in matches[:4]],
                            ambiguous=[{"guestId": m.guestId, "name": m.name, "familyId": m.familyId} for m in matches[:4]],
                            payload={"intendedAction": "UPDATE_PREFERENCE", "accessibilityRequired": True},
                        )
                    )
                prop_idx += 1
                continue

            # 6. Heater failure or Table unavailable disruption
            if any(k in cl for k in ["fail", "kharab", "unavailable", "band", "broken", "remove"]):
                zone_match = re.search(r"\b(H[1-9])\b", clause, re.IGNORECASE)
                table_match = re.search(r"\b(T\d{1,2})\b", clause, re.IGNORECASE)
                if zone_match:
                    zid = zone_match.group(1).upper()
                    proposals.append(
                        self.propose_constraint(
                            proposal_id=pid,
                            action=AiActionType.SIMULATE_DISRUPTION,
                            summary=f"Simulate / trigger warm zone {zid} heater failure",
                            matched_ids=[],
                            payload={"type": ScenarioType.HEATER_FAILURE.value, "params": {"zoneId": zid}},
                        )
                    )
                    prop_idx += 1
                    continue
                if table_match:
                    tid = table_match.group(1).upper()
                    if len(tid) == 2:
                        tid = f"T0{tid[1]}"
                    proposals.append(
                        self.propose_constraint(
                            proposal_id=pid,
                            action=AiActionType.SIMULATE_DISRUPTION,
                            summary=f"Simulate / mark table {tid} unavailable",
                            matched_ids=[],
                            payload={"type": ScenarioType.TABLE_UNAVAILABLE.value, "params": {"tableId": tid}},
                        )
                    )
                    prop_idx += 1
                    continue

        if not proposals:
            proposals.append(
                self.propose_constraint(
                    proposal_id="PROP-01",
                    action=AiActionType.REQUEST_CLARIFICATION,
                    summary="Could not map instruction to a specific seating action. Try naming guests, families, warm zones, or constraints.",
                    matched_ids=[],
                    payload={"original": text},
                )
            )

        guardrails = [
            "Proposals require organizer approval before updating event state or running optimization.",
            "Mandatory wheelchair accessibility and locked seat invariants cannot be overridden by AI.",
            "All optimization metrics are computed by Google OR-Tools CP-SAT and verified independently.",
        ]
        warnings = self.validate_constraints(guests, venue, constraints)

        return AiInterpretResponse(
            originalInstruction=text,
            detectedLanguage=detected_lang,
            proposals=proposals,
            guardrailNotes=guardrails,
            validationWarnings=warnings,
            requiresOrganizerApproval=True,
        )

    def _extract_count(self, clause: str, default: int = 2) -> int:
        for word, val in HINDI_NUMBERS.items():
            if re.search(rf"\b{re.escape(word)}\b", clause):
                return val
        m = re.search(r"\b(\d+)\b", clause)
        return int(m.group(1)) if m else default

    def _extract_subject_before_ko(self, clause: str) -> str:
        m = re.search(r"^(.+?)\s+\bko\b", clause, re.IGNORECASE)
        if m:
            return m.group(1).strip()
        return ""

    def _extract_person_phrase(self, clause: str) -> str:
        # Fallback: first 1-2 capitalized words or guestId
        gid = re.search(r"\b(G\d{3})\b", clause, re.IGNORECASE)
        if gid:
            return gid.group(1).upper()
        words = re.findall(r"\b[A-Z][a-z]+\b", clause)
        return " ".join(words[:2]) if words else clause.split()[0]

    def _extract_pair_queries(self, clause: str) -> list[str]:
        parts = re.split(r"\b(?:aur|and|&|with)\b", clause, maxsplit=1, flags=re.IGNORECASE)
        if len(parts) < 2:
            return []
        left = parts[0].strip()
        right = parts[1].strip()
        # Trim trailing action words from right side
        right = re.split(
            r"\b(?:ek|same|must|nahi|separate|together|saath|ko|par|cannot|should)\b",
            right,
            maxsplit=1,
            flags=re.IGNORECASE,
        )[0].strip()
        left = re.sub(r"^(?:seat|keep|separate)\s+", "", left, flags=re.IGNORECASE).strip()
        return [left, right]
