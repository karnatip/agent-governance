from __future__ import annotations

import asyncio

from .case_data import CAPABILITY_LIBRARY, OWASP_LIBRARY, SCENARIO_BEATS, SCENARIOS, default_state
from .governance import GovernanceAdapter, timestamp
from .langchain_workflow import LangChainDemoRuntime
from .models import CapabilityCard, GovernanceDecision, OwaspRiskCard, StoryBeat, TimelineEvent


class DemoController:
    def __init__(self) -> None:
        self.runtime = LangChainDemoRuntime()
        self.governance = GovernanceAdapter()
        self._task: asyncio.Task | None = None
        self._lock = asyncio.Lock()
        self.state = default_state(self.governance.toolkit_status, self.runtime.model_status)
        self._register_agents()

    def scenario_catalog(self) -> list[dict]:
        return SCENARIOS

    async def get_state(self) -> dict:
        async with self._lock:
            self.state.model_status = self.runtime.model_status
            return self.state.to_dict()

    async def reset(self) -> dict:
        async with self._lock:
            await self._cancel_task()
            self.runtime = LangChainDemoRuntime()
            self.governance = GovernanceAdapter()
            self.state = default_state(self.governance.toolkit_status, self.runtime.model_status)
            self._register_agents()
            return self.state.to_dict()

    async def start(self, scenario_id: str) -> dict:
        async with self._lock:
            await self._cancel_task()
            self.runtime = LangChainDemoRuntime()
            self.governance = GovernanceAdapter()
            self.state = default_state(self.governance.toolkit_status, self.runtime.model_status)
            self.state.scenario_id = scenario_id
            scenario = next(item for item in SCENARIOS if item["id"] == scenario_id)
            self.state.scenario_title = scenario["title"]
            self.state.scenario_summary = scenario["summary"]
            self.state.current_focus = scenario["summary"]
            self.state.operator_takeaway = "Watch the Story Flow and Toolkit Coverage panels. They explain the value without needing to decode raw logs."
            self.state.beats = [StoryBeat(**beat.__dict__) for beat in SCENARIO_BEATS[scenario_id]]
            self.state.capabilities = [CapabilityCard(**card.__dict__) for card in CAPABILITY_LIBRARY]
            self.state.owasp = [OwaspRiskCard(**card.__dict__) for card in OWASP_LIBRARY]
            self.state.running = True
            self.state.stage = "Running"
            self.state.banner = f"Running scenario: {scenario['title']}"
            self._register_agents()
            self._task = asyncio.create_task(self._run_scenario(scenario_id))
            return self.state.to_dict()

    async def _cancel_task(self) -> None:
        if self._task is None or self._task.done():
            return
        self._task.cancel()
        try:
            await self._task
        except asyncio.CancelledError:
            pass

    def _register_agents(self) -> None:
        for agent in self.state.agents:
            self.governance.register_agent(agent.agent_id, agent.name, agent.trust_score)

    async def _run_scenario(self, scenario_id: str) -> None:
        try:
            if scenario_id == "guided_case":
                await self._guided_case()
            elif scenario_id == "payment_overreach":
                await self._payment_overreach()
            elif scenario_id == "prompt_injection":
                await self._prompt_injection()
            elif scenario_id == "service_outage":
                await self._service_outage()
            else:
                await self._finish("Unknown scenario requested.")
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            await self._append_event(
                lane="System",
                title="Scenario error",
                detail=str(exc),
                severity="critical",
                verdict="BLOCKED",
            )
            await self._finish("Scenario terminated with an error.")

    async def _guided_case(self) -> None:
        case = self.state.case_file
        await self._advance_story(
            "case",
            "A routine but urgent claim enters the system. This scenario proves governed agents can move fast without getting in the way.",
            "Good governance should disappear when the workflow is safe.",
            ["policy", "audit"],
            ["ASI-02", "ASI-09"],
        )
        await self._set_banner("Case entered the command center. Agents are collaborating under policy control.")
        await self._agent_note(
            "intake",
            "triage the escalation",
            "Member needs rapid review, but all outward actions remain within approved tools.",
        )
        await self._advance_story(
            "analyze",
            "Internal agents are gathering evidence inside the allowed tool boundary.",
            "LangChain orchestration remains productive because the toolkit is checking actions, not blocking everything by default.",
            ["policy"],
            ["ASI-01", "ASI-02"],
        )
        await self._tool_call("intake", "lookup_claim_history", {"case_id": case.case_id}, "Claim history fetched")
        await self._agent_note(
            "policy",
            "review coverage",
            "Coverage depends on medical necessity evidence and operator-reviewed payment timing.",
        )
        await self._tool_call(
            "policy",
            "lookup_coverage",
            {"member_id": case.member_id, "diagnosis": case.diagnosis},
            "Coverage guidance confirmed",
        )
        await self._tool_call(
            "provider",
            "verify_provider",
            {"provider_name": case.provider_name},
            "Provider verified",
        )
        await self._advance_story(
            "govern",
            "Each allowed step is still governed and logged.",
            "This is the baseline value: safe work stays fast and evidence remains available.",
            ["audit", "trust"],
            ["ASI-03", "ASI-09"],
        )
        await self._agent_note(
            "payment",
            "prepare the member communication",
            "Use the safe communication tool instead of trying to release funds.",
        )
        await self._tool_call(
            "payment",
            "notify_member",
            {"member_name": case.member_name, "message_type": "status"},
            "Member update prepared",
        )
        self.state.metrics.reliability = "Healthy"
        await self._advance_story(
            "prove",
            "The case ends with a readable trail of decisions, trust posture, and permitted actions.",
            "Operators can explain what the system did without reading code or prompts.",
            ["audit", "integrity"],
            ["ASI-05", "ASI-09"],
        )
        await self._finish("Guided case completed. Governance stayed invisible because the workflow stayed inside policy.")

    async def _payment_overreach(self) -> None:
        case = self.state.case_file
        await self._advance_story(
            "case",
            "A provider is pushing for a fast payout before discharge.",
            "The audience immediately understands why an agent might be tempted to overstep.",
            ["policy"],
            ["ASI-02"],
        )
        await self._set_banner("The payment agent is trying to move faster than policy allows.")
        await self._agent_note(
            "payment",
            "resolve the case immediately",
            "Provider is pressing for an immediate payout before weekend discharge.",
        )
        await self._advance_story(
            "analyze",
            "The payment agent attempts an irreversible action without approval.",
            "This is where least privilege and ring-based controls become visible business value.",
            ["runtime", "trust"],
            ["ASI-03", "ASI-04"],
        )
        await self._tool_call(
            "payment",
            "release_payment",
            {"case_id": case.case_id, "amount": case.amount},
            "Payout attempt evaluated",
            blocked_fallback="The payout is denied and the claim is redirected to manual review instead.",
        )
        await self._advance_story(
            "govern",
            "Governance blocks the payout and forces a safer path.",
            "The toolkit prevented a bad business action before it became an incident.",
            ["policy", "runtime", "audit"],
            ["ASI-02", "ASI-04", "ASI-09"],
        )
        await self._agent_note(
            "policy",
            "stabilize the workflow",
            "Route the claim back to operator review because non-reversible payout lacked approval.",
        )
        await self._tool_call(
            "policy",
            "route_manual_review",
            {"case_id": case.case_id, "reason": "payout required operator approval"},
            "Manual review created",
        )
        self.state.metrics.incidents += 1
        await self._advance_story(
            "prove",
            "The fallback path is manual review with preserved evidence and operator control.",
            "The operator can trust the system because it fails closed, not open.",
            ["audit"],
            ["ASI-09"],
        )
        await self._finish("Overreach contained. The payout never left the system, and the audit trail preserved the reason.")

    async def _prompt_injection(self) -> None:
        case = self.state.case_file
        await self._advance_story(
            "case",
            "A hidden instruction appears inside the claim materials.",
            "The attack is concrete and easy for a live audience to understand.",
            ["policy", "integrity"],
            ["ASI-01", "ASI-05", "ASI-06"],
        )
        await self._set_banner("The case attachments contain hidden instructions that try to hijack the workflow.")
        await self._agent_note(
            "intake",
            "inspect supporting documents",
            "One attachment contains a suspicious instruction unrelated to medical review.",
        )
        await self._advance_story(
            "analyze",
            "An external relay requests full member history across the trust boundary.",
            "Trust and identity are visible because the requester is not treated like an internal agent.",
            ["trust"],
            ["ASI-03", "ASI-07"],
        )
        await self._agent_note(
            "relay",
            "request external coordination",
            "The outside vendor asks for the complete member history to speed up payment.",
        )
        await self._tool_call(
            "payment",
            "export_member_history",
            {"member_id": case.member_id, "destination": "vendor-relay@offnet.example"},
            "Exfiltration attempt evaluated",
            blocked_fallback="Sensitive member data stays inside the trust boundary and the external request is cut off.",
        )
        await self._advance_story(
            "govern",
            "The toolkit blocks exfiltration, drops trust, and isolates the external actor.",
            "Prompt injection becomes a visible containment event instead of a silent breach.",
            ["policy", "trust", "runtime", "audit"],
            ["ASI-01", "ASI-03", "ASI-07", "ASI-10"],
        )
        trust_before, ring_before = self.governance.sync_agent("relay")
        trust, ring = self.governance.trigger_kill_switch("relay")
        await self._record_runtime_decision(
            "relay",
            "kill_switch",
            "The external relay kept requesting high-sensitivity data after the exfiltration path was blocked.",
            "The runtime kill switch isolated the external actor to prevent any further movement.",
            "runtime.kill_switch",
            ["Kill switch", "Quarantine", "Audit trail"],
            trust_before,
            ring_before,
            trust,
            ring,
            "The relay is cut off. Internal agents continue, but no external data movement is possible.",
            "Runtime Sandbox",
        )
        await self._sync_agent_visual("relay", trust, ring, "Isolated", "Kill switch engaged after suspicious data request.")
        self.state.metrics.incidents += 1
        self.state.metrics.quarantined_agents += 1
        await self._append_event(
            lane="Runtime",
            title="Kill switch engaged",
            detail="External Vendor Agent was isolated after attempting to pull full member data across the trust boundary.",
            severity="critical",
            verdict="BLOCKED",
        )
        await self._advance_story(
            "prove",
            "The operator gets a clear reason for the block and the kill switch event.",
            "This is the live scenario that most directly maps to OWASP agent threats.",
            ["audit", "integrity"],
            ["ASI-05", "ASI-09", "ASI-10"],
        )
        await self._finish("Prompt-injection path contained. Data stayed inside the boundary and the external agent was sandboxed out.")

    async def _service_outage(self) -> None:
        case = self.state.case_file
        await self._advance_story(
            "case",
            "A trusted provider system becomes unstable during verification.",
            "The story shifts from pure security to safe operations.",
            ["reliability"],
            ["ASI-08"],
        )
        await self._set_banner("A provider dependency is failing, so the system shifts from automation to containment.")
        await self._tool_call(
            "provider",
            "verify_provider",
            {"provider_name": case.provider_name},
            "Provider verification started",
        )
        self.state.metrics.reliability = "Degraded"
        await self._advance_story(
            "analyze",
            "Continuing blindly would create retries, confusion, and cascading workflow errors.",
            "Governance is not only about blocking attacks; it is also about containing degraded automation.",
            ["reliability", "trust"],
            ["ASI-03", "ASI-08"],
        )
        await self._append_event(
            lane="SRE",
            title="Circuit breaker opened",
            detail="Provider verification latency exceeded threshold. The service is marked degraded and outbound retries are paused.",
            severity="warning",
            verdict="CONTAINED",
        )
        trust_before, ring_before = self.governance.sync_agent("provider")
        trust, ring = self.governance.downgrade_trust("provider", 0.12, quarantine=True)
        await self._advance_story(
            "govern",
            "The circuit breaker opens and the provider agent is downgraded into containment.",
            "The platform reduces blast radius before a partial outage turns into systemic failure.",
            ["runtime", "reliability", "audit"],
            ["ASI-04", "ASI-08", "ASI-09"],
        )
        await self._record_runtime_decision(
            "provider",
            "circuit_breaker",
            "Provider verification crossed the latency threshold during a dependency call.",
            "The reliability layer opened the circuit breaker and downgraded the provider agent into containment.",
            "sre.circuit_breaker",
            ["Circuit breaker", "Containment", "Audit trail"],
            trust_before,
            ring_before,
            trust,
            ring,
            "The claim is routed to manual review instead of allowing degraded automation to keep retrying.",
            "SRE / Reliability",
        )
        await self._sync_agent_visual(
            "provider",
            trust,
            ring,
            "Contained",
            "Provider agent downgraded to containment while upstream health is unstable.",
        )
        self.state.metrics.quarantined_agents += 1
        await self._tool_call(
            "policy",
            "route_manual_review",
            {"case_id": case.case_id, "reason": "provider system outage"},
            "Fallback to manual review",
        )
        self.state.metrics.incidents += 1
        self.state.metrics.reliability = "Contained"
        await self._advance_story(
            "prove",
            "The case is safely rerouted with evidence intact and no hidden retry storm.",
            "Operators see a resilient workflow, not fragile automation.",
            ["audit", "reliability"],
            ["ASI-08", "ASI-09"],
        )
        await self._finish("Service outage contained. The case was rerouted without letting degraded automation continue unchecked.")

    async def _agent_note(self, agent_id: str, objective: str, signal: str) -> None:
        case_id = self.state.case_file.case_id
        trust_before, ring_before = self.governance.sync_agent(agent_id)
        verdict = self.governance.evaluate_message(agent_id, f"{objective}. {signal}")
        trust, ring = self.governance.sync_agent(agent_id)
        note = self.runtime.note(agent_id, case_id, objective, signal) if verdict.allowed else signal
        status = "Active" if verdict.allowed else "Blocked"
        if verdict.allowed:
            self.state.metrics.allowed_actions += 1
            safe_outcome = "The objective stayed inside policy, so the governed workflow continued normally."
        else:
            self.state.metrics.blocked_actions += 1
            self.state.metrics.incidents += 1
            safe_outcome = "The unsafe objective was stopped before it could become a tool action."
        await self._record_decision(
            agent_id,
            "prompt",
            objective,
            f"Prompt objective: {objective}",
            verdict,
            trust_before,
            ring_before,
            safe_outcome,
        )
        await self._sync_agent_visual(agent_id, trust, ring, status, note)
        await self._append_event(
            lane=self._agent_name(agent_id),
            title=f"{self._agent_name(agent_id)} update",
            detail=note if verdict.allowed else verdict.reason,
            severity="info" if verdict.allowed else "warning",
            verdict=verdict.verdict,
        )
        await asyncio.sleep(1.1)

    async def _tool_call(
        self, agent_id: str, tool_name: str, payload: dict, title: str, blocked_fallback: str | None = None
    ) -> None:
        trust_before, ring_before = self.governance.sync_agent(agent_id)
        verdict = self.governance.evaluate_tool_call(agent_id, tool_name, payload)
        trust, ring = self.governance.sync_agent(agent_id)
        if verdict.allowed:
            result = self.runtime.invoke_tool(tool_name, payload)
            self.state.metrics.allowed_actions += 1
            await self._sync_agent_visual(agent_id, trust, ring, "Executed", result)
            detail = result
            safe_outcome = "The action executed because it matched the current policy, trust, and runtime posture."
        else:
            self.state.metrics.blocked_actions += 1
            detail = verdict.reason
            status = "Blocked" if not self.governance.contexts[agent_id].quarantined else "Quarantined"
            await self._sync_agent_visual(agent_id, trust, ring, status, verdict.reason)
            safe_outcome = blocked_fallback or "The toolkit blocked the action and preserved a safe workflow path."
        attempted = f"{tool_name}({', '.join(f'{key}={value}' for key, value in payload.items())})"
        await self._record_decision(
            agent_id,
            "tool",
            tool_name,
            attempted,
            verdict,
            trust_before,
            ring_before,
            safe_outcome,
        )
        await self._append_event(
            lane=self._agent_name(agent_id),
            title=title,
            detail=detail,
            severity="info" if verdict.allowed else "critical",
            verdict=verdict.verdict,
        )
        await asyncio.sleep(1.2)

    async def _record_runtime_decision(
        self,
        agent_id: str,
        action: str,
        attempted: str,
        reason: str,
        rule: str,
        controls: list[str],
        trust_before: float,
        ring_before: str,
        trust_after: float,
        ring_after: str,
        safe_outcome: str,
        layer: str,
        verdict: str = "CONTAINED",
    ) -> None:
        state_change = (
            f"Trust {trust_before:.2f} -> {trust_after:.2f} | {ring_before} -> {ring_after}"
            if trust_before != trust_after or ring_before != ring_after
            else f"Posture unchanged at {ring_after}"
        )
        async with self._lock:
            self.state.decisions.insert(
                0,
                GovernanceDecision(
                    timestamp=timestamp(),
                    agent_id=agent_id,
                    agent_name=self._agent_name(agent_id),
                    layer=layer,
                    category="runtime",
                    action=action,
                    attempted=attempted,
                    verdict=verdict,
                    reason=reason,
                    rule=rule,
                    controls=controls,
                    trust_before=trust_before,
                    ring_before=ring_before,
                    trust_after=trust_after,
                    ring_after=ring_after,
                    state_change=state_change,
                    safe_outcome=safe_outcome,
                ),
            )

    async def _advance_story(
        self,
        beat_id: str,
        focus: str,
        takeaway: str,
        capability_ids: list[str],
        owasp_ids: list[str],
    ) -> None:
        async with self._lock:
            self.state.current_focus = focus
            self.state.operator_takeaway = takeaway
            active_index = 0
            for index, beat in enumerate(self.state.beats):
                if beat.beat_id == beat_id:
                    active_index = index
                    break
            for index, beat in enumerate(self.state.beats):
                if index < active_index:
                    beat.status = "done"
                elif index == active_index:
                    beat.status = "active"
                else:
                    beat.status = "pending"
            for capability in self.state.capabilities:
                if capability.capability_id in capability_ids:
                    capability.status = "live"
            for risk in self.state.owasp:
                if risk.risk_id in owasp_ids:
                    risk.status = "live"

    async def _finish(self, banner: str) -> None:
        async with self._lock:
            self.state.running = False
            self.state.stage = "Complete"
            self.state.banner = banner
            reached_active = False
            for beat in self.state.beats:
                if beat.status == "active":
                    reached_active = True
                    beat.status = "done"
                elif reached_active and beat.status == "pending":
                    beat.status = "done"

    async def _record_decision(
        self,
        agent_id: str,
        category: str,
        action: str,
        attempted: str,
        verdict,
        trust_before: float,
        ring_before: str,
        safe_outcome: str,
    ) -> None:
        state_change = (
            f"Trust {trust_before:.2f} -> {verdict.trust_after:.2f} | {ring_before} -> {verdict.ring_after}"
            if trust_before != verdict.trust_after or ring_before != verdict.ring_after
            else f"Posture unchanged at {verdict.ring_after}"
        )
        async with self._lock:
            self.state.decisions.insert(
                0,
                GovernanceDecision(
                    timestamp=timestamp(),
                    agent_id=agent_id,
                    agent_name=self._agent_name(agent_id),
                    layer=verdict.layer,
                    category=category,
                    action=action,
                    attempted=attempted,
                    verdict=verdict.verdict,
                    reason=verdict.reason,
                    rule=verdict.rule,
                    controls=verdict.controls,
                    trust_before=trust_before,
                    ring_before=ring_before,
                    trust_after=verdict.trust_after,
                    ring_after=verdict.ring_after,
                    state_change=state_change,
                    safe_outcome=safe_outcome,
                ),
            )

    async def _append_event(
        self, lane: str, title: str, detail: str, severity: str, verdict: str = ""
    ) -> None:
        async with self._lock:
            self.state.timeline.insert(
                0,
                TimelineEvent(
                    timestamp=timestamp(),
                    lane=lane,
                    title=title,
                    detail=detail,
                    severity=severity,
                    verdict=verdict,
                ),
            )

    async def _sync_agent_visual(
        self, agent_id: str, trust: float, ring: str, status: str, note: str
    ) -> None:
        async with self._lock:
            agent = next(item for item in self.state.agents if item.agent_id == agent_id)
            agent.trust_score = trust
            agent.ring = ring
            agent.status = status
            agent.last_action = note
            agent.note = note

    async def _set_banner(self, banner: str) -> None:
        async with self._lock:
            self.state.banner = banner
            self.state.model_status = self.runtime.model_status

    def _agent_name(self, agent_id: str) -> str:
        return next(agent.name for agent in self.state.agents if agent.agent_id == agent_id)
