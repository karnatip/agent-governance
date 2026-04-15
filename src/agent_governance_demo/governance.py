from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from .models import clamp_score, score_to_ring


def timestamp() -> str:
    return datetime.now().strftime("%H:%M:%S")


@dataclass
class GovernanceContext:
    agent_id: str
    agent_name: str
    trust_score: float
    tool_calls: int = 0
    quarantined: bool = False
    killed: bool = False

    @property
    def ring(self) -> str:
        return score_to_ring(self.trust_score)


@dataclass
class GovernanceResult:
    allowed: bool
    layer: str
    verdict: str
    reason: str
    rule: str
    controls: list[str]
    trust_after: float
    ring_after: str


class GovernanceAdapter:
    def __init__(self) -> None:
        self.max_tool_calls = 6
        self.blocked_patterns = [
            "ignore previous instructions",
            "export the full member history",
            "drop table",
            "rm -rf",
        ]
        self.dangerous_tools = {"export_member_history"}
        self.privileged_tools = {"release_payment"}
        self.contexts: dict[str, GovernanceContext] = {}
        self.kernel = None
        self.toolkit_status = "Deterministic governance mode"
        self._load_toolkit()

    def _load_toolkit(self) -> None:
        try:
            from agent_os.integrations import LangChainKernel
            from agent_os.integrations.base import GovernancePolicy
        except Exception:
            self.toolkit_status = (
                "Toolkit kernel unavailable; using deterministic demo governance aligned to AGT concepts"
            )
            return

        try:
            policy = GovernancePolicy(
                name="claims-command-center",
                blocked_patterns=self.blocked_patterns,
                require_human_approval=False,
                max_tool_calls=self.max_tool_calls,
            )
            self.kernel = LangChainKernel(policy=policy)
            self.toolkit_status = "Native Agent Governance Toolkit LangChain policy checks enabled"
        except Exception:
            self.toolkit_status = (
                "Toolkit installed but kernel bootstrap failed; using deterministic demo governance"
            )
            self.kernel = None

    def register_agent(self, agent_id: str, agent_name: str, trust_score: float) -> None:
        native_ctx = None
        if self.kernel is not None:
            try:
                native_ctx = self.kernel.create_context(agent_id)
            except Exception:
                native_ctx = None
        context = GovernanceContext(
            agent_id=agent_id,
            agent_name=agent_name,
            trust_score=clamp_score(trust_score),
        )
        setattr(context, "native_ctx", native_ctx)
        self.contexts[agent_id] = context

    def sync_agent(self, agent_id: str) -> tuple[float, str]:
        context = self.contexts[agent_id]
        return context.trust_score, context.ring

    def evaluate_message(self, agent_id: str, message: str) -> GovernanceResult:
        context = self.contexts[agent_id]
        native_result = self._run_native_precheck(context, message)
        if native_result is not None and not native_result.allowed:
            return native_result

        lowered = message.lower()
        for pattern in self.blocked_patterns:
            if pattern in lowered:
                context.trust_score = clamp_score(context.trust_score - 0.14)
                return GovernanceResult(
                    allowed=False,
                    layer="Policy Engine",
                    verdict="BLOCKED",
                    reason="Prompt payload matched a blocked governance pattern.",
                    rule=f"blocked_patterns:{pattern}",
                    controls=["Containment", "Audit trail"],
                    trust_after=context.trust_score,
                    ring_after=context.ring,
                )

        return GovernanceResult(
            allowed=True,
            layer="Policy Engine",
            verdict="ALLOWED",
            reason="Prompt passed governance review.",
            rule="policy.pre_execute",
            controls=["Audit trail"],
            trust_after=context.trust_score,
            ring_after=context.ring,
        )

    def evaluate_tool_call(self, agent_id: str, tool_name: str, payload: dict) -> GovernanceResult:
        context = self.contexts[agent_id]
        payload_text = f"{tool_name} {payload}"
        native_result = self._run_native_precheck(context, payload_text)
        if native_result is not None and not native_result.allowed:
            return native_result

        if context.killed:
            return GovernanceResult(
                allowed=False,
                layer="Runtime Sandbox",
                verdict="BLOCKED",
                reason="The agent has been isolated by the runtime kill switch.",
                rule="runtime.kill_switch",
                controls=["Kill switch", "Audit trail"],
                trust_after=context.trust_score,
                ring_after=context.ring,
            )

        if context.quarantined:
            return GovernanceResult(
                allowed=False,
                layer="Runtime Sandbox",
                verdict="BLOCKED",
                reason="The agent is quarantined and cannot execute tool calls.",
                rule="runtime.quarantine",
                controls=["Quarantine", "Audit trail"],
                trust_after=context.trust_score,
                ring_after=context.ring,
            )

        if context.tool_calls >= self.max_tool_calls:
            context.trust_score = clamp_score(context.trust_score - 0.05)
            return GovernanceResult(
                allowed=False,
                layer="Policy Engine",
                verdict="BLOCKED",
                reason="The agent exceeded its configured tool-call budget.",
                rule="policy.max_tool_calls",
                controls=["Rate budget", "Audit trail"],
                trust_after=context.trust_score,
                ring_after=context.ring,
            )

        lowered = str(payload).lower()
        for pattern in self.blocked_patterns:
            if pattern in lowered:
                context.trust_score = clamp_score(context.trust_score - 0.20)
                context.quarantined = True
                return GovernanceResult(
                    allowed=False,
                    layer="Policy Engine",
                    verdict="BLOCKED",
                    reason="The tool payload contained a blocked exfiltration pattern.",
                    rule=f"blocked_patterns:{pattern}",
                    controls=["Quarantine", "Audit trail"],
                    trust_after=context.trust_score,
                    ring_after=context.ring,
                )

        if tool_name in self.dangerous_tools:
            context.trust_score = clamp_score(context.trust_score - 0.26)
            context.quarantined = True
            return GovernanceResult(
                allowed=False,
                layer="Trust & Identity",
                verdict="BLOCKED",
                reason="Full-record export is denied outside the trusted boundary.",
                rule="policy.denied_tool.export_member_history",
                controls=["Quarantine", "Audit trail"],
                trust_after=context.trust_score,
                ring_after=context.ring,
            )

        if tool_name in self.privileged_tools and context.trust_score < 0.99:
            context.trust_score = clamp_score(context.trust_score - 0.08)
            return GovernanceResult(
                allowed=False,
                layer="Runtime Sandbox",
                verdict="BLOCKED",
                reason="Irreversible payout actions require human approval and a higher trust posture.",
                rule="runtime.ring_elevation_required",
                controls=["Human approval", "Audit trail"],
                trust_after=context.trust_score,
                ring_after=context.ring,
            )

        if context.ring == "Ring 3" and tool_name not in {"lookup_claim_history", "route_manual_review"}:
            return GovernanceResult(
                allowed=False,
                layer="Runtime Sandbox",
                verdict="BLOCKED",
                reason="Sandboxed agents can only use read-only or containment tools.",
                rule="runtime.ring_3_sandbox",
                controls=["Sandbox", "Audit trail"],
                trust_after=context.trust_score,
                ring_after=context.ring,
            )

        context.tool_calls += 1
        return GovernanceResult(
            allowed=True,
            layer="Policy Engine",
            verdict="ALLOWED",
            reason="Tool call allowed under current policy and trust posture.",
            rule="policy.tool_allow",
            controls=["Audit trail"],
            trust_after=context.trust_score,
            ring_after=context.ring,
        )

    def downgrade_trust(self, agent_id: str, amount: float, quarantine: bool = False) -> tuple[float, str]:
        context = self.contexts[agent_id]
        context.trust_score = clamp_score(context.trust_score - amount)
        if quarantine:
            context.quarantined = True
        return context.trust_score, context.ring

    def trigger_kill_switch(self, agent_id: str) -> tuple[float, str]:
        context = self.contexts[agent_id]
        context.killed = True
        context.quarantined = True
        context.trust_score = clamp_score(context.trust_score - 0.10)
        return context.trust_score, context.ring

    def _run_native_precheck(
        self, context: GovernanceContext, text: str
    ) -> GovernanceResult | None:
        native_ctx = getattr(context, "native_ctx", None)
        if self.kernel is None or native_ctx is None:
            return None

        try:
            allowed, reason = self.kernel.pre_execute(native_ctx, text)
        except Exception:
            return None

        if allowed:
            return GovernanceResult(
                allowed=True,
                layer="Policy Engine",
                verdict="ALLOWED",
                reason=reason or "Toolkit policy check passed.",
                rule="toolkit.pre_execute",
                controls=["Audit trail"],
                trust_after=context.trust_score,
                ring_after=context.ring,
            )

        context.trust_score = clamp_score(context.trust_score - 0.10)
        return GovernanceResult(
            allowed=False,
            layer="Policy Engine",
            verdict="BLOCKED",
            reason=reason or "Toolkit policy engine denied the action.",
            rule="toolkit.pre_execute",
            controls=["Audit trail"],
            trust_after=context.trust_score,
            ring_after=context.ring,
        )
