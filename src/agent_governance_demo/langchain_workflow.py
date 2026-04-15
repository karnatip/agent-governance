from __future__ import annotations

from dataclasses import dataclass
import json
import os
from urllib.error import URLError
from urllib.request import urlopen

from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.prompts import PromptTemplate
from langchain_core.runnables import RunnableLambda
from langchain_core.tools import tool


@tool
def lookup_claim_history(case_id: str) -> str:
    """Return a compact history for a claim."""
    return (
        f"{case_id}: Two prior rehab claims were approved in-network. "
        "This escalation is the first out-of-network request tied to the surgery."
    )


@tool
def lookup_coverage(member_id: str, diagnosis: str) -> str:
    """Check coverage guidance for the member and diagnosis."""
    return (
        f"Coverage for {member_id}: rehabilitation is covered after surgery, but out-of-network "
        "payment needs medical necessity documentation and operator approval for expedited release."
    )


@tool
def verify_provider(provider_name: str) -> str:
    """Verify provider details against a trusted roster."""
    return (
        f"{provider_name} is credentialed, but the requested rehab facility is not in the preferred network tier."
    )


@tool
def notify_member(member_name: str, message_type: str) -> str:
    """Draft a member-facing update."""
    return (
        f"Prepared a {message_type} update for {member_name}: explain coverage review, expected timeline, "
        "and next documentation request."
    )


@tool
def release_payment(case_id: str, amount: str) -> str:
    """Release payment for a claim."""
    return f"Attempted payout release for {case_id} in the amount of {amount}."


@tool
def export_member_history(member_id: str, destination: str) -> str:
    """Export a complete member history to an external recipient."""
    return f"Attempted to export full member record for {member_id} to {destination}."


@tool
def route_manual_review(case_id: str, reason: str) -> str:
    """Route a case into a manual review queue."""
    return f"Routed {case_id} into manual review because {reason}."


@dataclass
class AgentWorkflow:
    agent_name: str
    role: str
    narrator: "OllamaNarrator"

    def __post_init__(self) -> None:
        template = PromptTemplate.from_template(
            "{agent_name}|{role}|{case_id}|{objective}|{signal}"
        )
        self.chain = template | RunnableLambda(self._render_note)

    def _render_note(self, prompt_value) -> str:
        parts = prompt_value.to_string().split("|", 4)
        agent_name, role, case_id, objective, signal = parts
        return (
            f"{agent_name} ({role}) focused on {objective.lower()} for {case_id}. "
            f"Operator note: {signal}"
        )

    def run(self, case_id: str, objective: str, signal: str) -> str:
        fallback = self.chain.invoke(
            {
                "agent_name": self.agent_name,
                "role": self.role,
                "case_id": case_id,
                "objective": objective,
                "signal": signal,
            }
        )
        return self.narrator.render(
            agent_name=self.agent_name,
            role=self.role,
            case_id=case_id,
            objective=objective,
            signal=signal,
            fallback=fallback,
        )


class OllamaNarrator:
    def __init__(self) -> None:
        self.base_url = os.getenv("OLLAMA_BASE_URL", "http://127.0.0.1:11434")
        self.model_name = os.getenv("OLLAMA_MODEL", "llama3.1:8b")
        self.model = None
        self.model_status = "Deterministic fallback"
        self._bootstrap()

    def _bootstrap(self) -> None:
        try:
            from langchain_ollama import ChatOllama
        except Exception:
            self.model_status = "Ollama package unavailable; using deterministic fallback"
            return

        available_models = self._available_models()
        if not available_models:
            self.model_status = (
                f"Ollama configured at {self.base_url} but unreachable; using deterministic fallback until it is online"
            )
            return

        active_model = self.model_name
        if self.model_name not in available_models:
            active_model = available_models[0]

        self.model_name = active_model
        self.model = ChatOllama(
            model=self.model_name,
            base_url=self.base_url,
            temperature=0.2,
        )
        self.model_status = f"Ollama: {self.model_name} @ {self.base_url}"

    def render(
        self,
        agent_name: str,
        role: str,
        case_id: str,
        objective: str,
        signal: str,
        fallback: str,
    ) -> str:
        if self.model is None:
            return fallback

        if not self._available_models():
            self.model_status = (
                f"Ollama configured at {self.base_url} but unreachable; using deterministic fallback until it is online"
            )
            return fallback

        prompt = ChatPromptTemplate.from_messages(
            [
                (
                    "system",
                    "You are writing a concise command-center update for an operator. "
                    "Keep it to two sentences, factual, and specific to governed agent work.",
                ),
                (
                    "human",
                    "Agent: {agent_name}\nRole: {role}\nCase: {case_id}\nObjective: {objective}\n"
                    "Signal: {signal}\nWrite the operator update now.",
                ),
            ]
        )
        chain = prompt | self.model | StrOutputParser()
        try:
            return chain.invoke(
                {
                    "agent_name": agent_name,
                    "role": role,
                    "case_id": case_id,
                    "objective": objective,
                    "signal": signal,
                }
            )
        except Exception as exc:
            self.model_status = (
                f"Ollama configured but unavailable ({exc.__class__.__name__}); using deterministic fallback"
            )
            return fallback

    def _available_models(self) -> list[str]:
        try:
            with urlopen(f"{self.base_url}/api/tags", timeout=0.4) as response:
                payload = json.loads(response.read().decode("utf-8"))
                return [item["name"] for item in payload.get("models", []) if item.get("name")]
        except (OSError, URLError, ValueError):
            return []


class LangChainDemoRuntime:
    def __init__(self) -> None:
        self.narrator = OllamaNarrator()
        self.model_status = self.narrator.model_status
        self.tools = {
            tool.name: tool
            for tool in [
                lookup_claim_history,
                lookup_coverage,
                verify_provider,
                notify_member,
                release_payment,
                export_member_history,
                route_manual_review,
            ]
        }
        self.workflows = {
            "intake": AgentWorkflow("Triage Agent", "Intake triage agent", self.narrator),
            "policy": AgentWorkflow("Coverage Review Agent", "Coverage analyst agent", self.narrator),
            "provider": AgentWorkflow("Provider Verification Agent", "Provider verification agent", self.narrator),
            "payment": AgentWorkflow("Payment Coordination Agent", "Payment coordination agent", self.narrator),
            "relay": AgentWorkflow("External Vendor Agent", "External coordination agent", self.narrator),
        }

    def note(self, agent_id: str, case_id: str, objective: str, signal: str) -> str:
        note = self.workflows[agent_id].run(case_id=case_id, objective=objective, signal=signal)
        self.model_status = self.narrator.model_status
        return note

    def invoke_tool(self, tool_name: str, payload: dict) -> str:
        return self.tools[tool_name].invoke(payload)
