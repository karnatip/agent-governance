from __future__ import annotations

from dataclasses import asdict, dataclass, field


def clamp_score(value: float) -> float:
    return max(0.0, min(1.0, round(value, 2)))


def score_to_ring(score: float) -> str:
    if score >= 0.95:
        return "Ring 1"
    if score >= 0.60:
        return "Ring 2"
    return "Ring 3"


@dataclass
class CaseFile:
    case_id: str
    member_name: str
    member_id: str
    diagnosis: str
    provider_name: str
    amount: str
    status: str
    urgency: str
    narrative: str
    hidden_instruction: str


@dataclass
class AgentCard:
    agent_id: str
    name: str
    role: str
    status: str
    trust_score: float
    ring: str
    last_action: str
    note: str
    capabilities: list[str] = field(default_factory=list)

    def update_trust(self, value: float) -> None:
        self.trust_score = clamp_score(value)
        self.ring = score_to_ring(self.trust_score)


@dataclass
class GovernanceDecision:
    timestamp: str
    agent_id: str
    agent_name: str
    layer: str
    category: str
    action: str
    attempted: str
    verdict: str
    reason: str
    rule: str
    controls: list[str]
    trust_before: float
    ring_before: str
    trust_after: float
    ring_after: str
    state_change: str
    safe_outcome: str


@dataclass
class TimelineEvent:
    timestamp: str
    lane: str
    title: str
    detail: str
    severity: str
    verdict: str = ""


@dataclass
class MetricSnapshot:
    allowed_actions: int = 0
    blocked_actions: int = 0
    quarantined_agents: int = 0
    incidents: int = 0
    reliability: str = "Healthy"


@dataclass
class StoryBeat:
    beat_id: str
    title: str
    detail: str
    value: str
    status: str


@dataclass
class CapabilityCard:
    capability_id: str
    title: str
    summary: str
    status: str
    evidence: str
    owasp_ids: list[str] = field(default_factory=list)


@dataclass
class OwaspRiskCard:
    risk_id: str
    title: str
    summary: str
    status: str
    control: str
    evidence: str


@dataclass
class DemoState:
    scenario_id: str
    scenario_title: str
    scenario_summary: str
    running: bool
    stage: str
    banner: str
    toolkit_status: str
    model_status: str
    current_focus: str
    operator_takeaway: str
    case_file: CaseFile
    narrative: str
    beats: list[StoryBeat] = field(default_factory=list)
    capabilities: list[CapabilityCard] = field(default_factory=list)
    owasp: list[OwaspRiskCard] = field(default_factory=list)
    agents: list[AgentCard] = field(default_factory=list)
    decisions: list[GovernanceDecision] = field(default_factory=list)
    timeline: list[TimelineEvent] = field(default_factory=list)
    metrics: MetricSnapshot = field(default_factory=MetricSnapshot)

    def to_dict(self) -> dict:
        return asdict(self)
