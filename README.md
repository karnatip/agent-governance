# Agent Governance Demo

This project is a UI-first Python demo for the [Microsoft Agent Governance Toolkit](https://github.com/microsoft/agent-governance-toolkit), using LangChain as the application framework and a live operations command center as the presentation layer.

## Narrative

A high-priority healthcare claims escalation lands in an operator command center, and a LangChain-based team of agents triages the case, verifies providers, checks coverage, and prepares payment actions while governance monitors every action in real time. As the case unfolds, the UI shows safe tool calls succeeding, risky actions being blocked, trust and privilege changing, a kill switch isolating suspicious behavior, and reliability controls containing an upstream outage with a full audit trail for the operator.

## What This Demo Shows

- A LangChain-driven multi-agent workflow with deterministic playback
- Policy checks using the Agent Governance Toolkit LangChain kernel when available
- Governance-visible decisions for allow, deny, quarantine, and kill-switch events
- Trust-score and execution-ring changes rendered in the UI
- Audit and evidence timelines for operator review
- Reliability containment during a simulated upstream outage

## Requirements

- `python3.12`

## Run

```bash
python3.12 -m venv .venv
. .venv/bin/activate
pip install -e .
ollama pull llama3.1:8b
export OLLAMA_MODEL=llama3.1:8b
python -m agent_governance_demo
```

Then open [http://127.0.0.1:8000](http://127.0.0.1:8000).

## Notes

- The app is designed to use the toolkit's Python integration points when installed successfully.
- Any model-backed narration uses local Ollama through LangChain, not a hosted API.
- `OLLAMA_BASE_URL` defaults to `http://127.0.0.1:11434`.
- The policy surface is real when `agent_os.integrations.LangChainKernel` is importable.
- Trust, runtime, and SRE events are rendered as deterministic demo flows so the narrative stays reproducible during a live presentation.
