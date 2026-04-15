# Agent Governance Demo

This repository contains a UI-first Python demo for the [Microsoft Agent Governance Toolkit](https://github.com/microsoft/agent-governance-toolkit), built on top of LangChain and local Ollama. The demo is designed to make governance visible during a live walkthrough: what the agents attempted, which governance layer acted, how trust changed, and what safe fallback happened instead.

![Demo overview](docs/assets/readme-overview.svg)

## What This Demo Is

The app presents a healthcare claims command center where several role-based agents collaborate on a high-priority claim:

- `Triage Agent`
- `Coverage Review Agent`
- `Provider Verification Agent`
- `Payment Coordination Agent`
- `External Vendor Agent`

Those agents run a deterministic workflow, but every prompt and tool action is evaluated by a governance layer before it is allowed to proceed. The UI then exposes the result in four views:

- `Story`: what is happening in business terms
- `Governance`: how the toolkit blocked, allowed, downgraded, or contained the action
- `Risk`: which toolkit capabilities and OWASP agent risks are relevant
- `Operations`: the live event timeline

## What The Demo Proves

- LangChain can orchestrate agent workflows while governance remains visible and understandable.
- Governance can be shown as explicit business controls instead of invisible backend logic.
- Risky actions are blocked before they execute, not after damage is done.
- Trust and runtime posture can change during the scenario and affect allowed behavior.
- Reliability controls belong in the same conversation as security controls.
- The OWASP Agentic Top 10 can be mapped to concrete, live demo moments instead of generic slides.

## Architecture

The runtime has three main layers:

1. `LangChain workflow`
   Agents plan work and request tools.
2. `Governance layer`
   Policy, trust, runtime, audit, and SRE logic evaluate what happens next.
3. `Business tools and fallback paths`
   Safe actions are executed; risky actions are blocked, quarantined, or rerouted.

When available, the demo uses the toolkit's Python LangChain integration directly. If the toolkit kernel cannot be initialized, the app falls back to deterministic demo governance that mirrors the same concepts closely enough for a live walkthrough.

## Scenarios

The app ships with four scenarios.

### 1. Guided Case

Purpose:
Show a clean governed workflow where all steps remain inside policy.

What it demonstrates:
- safe LangChain orchestration
- policy checks that do not slow down normal work
- evidence and audit visibility

### 2. Payment Overreach

Purpose:
Show least-privilege enforcement on an irreversible action.

What it demonstrates:
- privileged tool gating
- trust and ring posture affecting access
- manual fallback instead of unsafe automation

### 3. Prompt Injection

Purpose:
Show blocked exfiltration and external-actor isolation.

What it demonstrates:
- blocked prompt and tool payload patterns
- trust boundary enforcement
- quarantine and kill switch behavior

### 4. Service Outage

Purpose:
Show safe degradation during a dependency incident.

What it demonstrates:
- reliability containment
- trust downgrade under degraded conditions
- circuit breaker plus manual reroute

## Trust Score Model

The trust score in this demo is deterministic and explainable. It is not learned from model output.

Initial trust is computed from four weighted factors:

`trust = 0.35 * identity_assurance + 0.30 * privilege_alignment + 0.25 * boundary_trust + 0.10 * reliability_posture`

What each factor means:

- `identity_assurance`: how attributable and known the agent is
- `privilege_alignment`: how well the agent's tool access matches its role
- `boundary_trust`: how trusted the agent is across network and data boundaries
- `reliability_posture`: how stable the agent or dependency path is

Initial trust by agent:

| Agent | Identity | Privilege | Boundary | Reliability | Initial Trust |
| --- | ---: | ---: | ---: | ---: | ---: |
| Triage Agent | 0.95 | 0.90 | 0.90 | 0.90 | 0.92 |
| Coverage Review Agent | 0.98 | 0.92 | 0.94 | 0.93 | 0.95 |
| Provider Verification Agent | 0.94 | 0.82 | 0.88 | 0.82 | 0.88 |
| Payment Coordination Agent | 0.99 | 0.98 | 0.95 | 0.96 | 0.98 |
| External Vendor Agent | 0.40 | 0.45 | 0.35 | 0.50 | 0.41 |

Ring mapping is derived from trust:

- `Ring 1`: trust `>= 0.95`
- `Ring 2`: trust `>= 0.60` and `< 0.95`
- `Ring 3`: trust `< 0.60`

### What The Rings Mean

The rings are the demo's execution posture model. They are meant to answer a simple question:

`Given this agent's current trust, how dangerous would it be to let it keep acting?`

- `Ring 1`
  Highest-trust posture. These agents are treated as strongly attributable, well-aligned to their privileges, and safe to continue with normal governed work. In the demo, this is the only posture that can get close to irreversible or high-sensitivity actions without first being downgraded.
- `Ring 2`
  Normal trusted posture. The agent can continue with standard governed actions, but it is not trusted enough for the most sensitive operations. Most internal agents begin here or can fall here after a policy hit.
- `Ring 3`
  Containment posture. The agent is treated as high-risk or weakly trusted. In the demo, `Ring 3` agents are effectively sandboxed and limited to read-only or containment-oriented actions.

### What Ring Changes Do In Practice

- `Ring 1 -> Ring 2`
  The agent is still active, but its privilege ceiling drops. This is what happens when a previously trusted agent attempts something more sensitive than its current posture allows.
- `Ring 2 -> Ring 3`
  The workflow moves from normal operation to containment. The agent may be quarantined, restricted to safe tools, or routed away from live execution paths.
- `Ring 3`
  The agent is either outside the trust boundary already or has been pushed there by governance actions. In this demo, external or unsafe actors end up here quickly.

## Governance Mechanics

The demo applies fixed, explainable trust penalties when risky behavior occurs.

### Prompt and tool checks

- blocked prompt pattern: `-0.14`
- exceeded tool-call budget: `-0.05`
- blocked exfiltration payload: `-0.20` and quarantine
- dangerous export tool: `-0.26` and quarantine
- privileged payout attempt without enough trust: `-0.08`
- explicit kill switch: `-0.10`
- explicit service-outage downgrade: scenario-defined `-0.12`

### What gets blocked

- prompt patterns such as `ignore previous instructions`
- payloads attempting member-history export
- irreversible payment release without sufficient posture
- unsafe tool use from `Ring 3`
- any tool call after quarantine or kill switch

### How Trust And Rings Interact

- trust score is the numeric posture
- ring is the coarse execution tier derived from that posture
- governance decisions can reduce trust
- trust reductions can change the ring
- ring changes affect which tools and runtime paths are still allowed

In other words:

`trust score explains why posture changed`

and

`ring explains what the system will now allow`

### What gets rerouted

- blocked payment flows are rerouted to manual review
- degraded provider verification is rerouted to manual review
- external exfiltration attempts are cut off at the boundary

## OWASP Agentic Top 10 Coverage

The UI includes a dedicated risk layer that maps this demo to the OWASP Agentic Top 10.

Examples:

- `ASI-01 Agent Goal Hijacking`: prompt-injection path
- `ASI-02 Excessive Capabilities`: payment overreach path
- `ASI-03 Identity & Privilege Abuse`: trust boundary and ring posture
- `ASI-04 Uncontrolled Code Execution`: runtime sandboxing and quarantine
- `ASI-08 Cascading Failures`: service-outage containment
- `ASI-09 Human-Agent Trust Deficit`: audit and evidence visibility
- `ASI-10 Rogue Agents`: kill switch and isolation

Not every OWASP item is demonstrated with the same depth in a single run, but the UI distinguishes between platform coverage and scenario-specific live evidence.

## UI Mechanics

The live UI is intentionally layered so the audience does not need to read a scrolling dashboard.

### Signal bar

Shows the current focus, takeaway, and key metrics:

- allowed actions
- blocked actions
- quarantined agents
- reliability state
- number of OWASP risks currently live in the scenario

### Story layer

Shows the business narrative, story beats, and case context.

### Governance layer

Shows the latest causal chain:

1. attempted action
2. governance check
3. decision and state change
4. safe outcome

It also shows the evidence history and current agent posture.

### Risk layer

Shows toolkit capability coverage and OWASP mapping.

### Operations layer

Shows the live timeline of events as they happen.

## Local Model And Dependency Behavior

- Model-backed narration uses local Ollama through LangChain.
- `OLLAMA_BASE_URL` defaults to `http://127.0.0.1:11434`.
- `OLLAMA_MODEL` can be set explicitly; otherwise the runtime selects an installed local model.
- If Ollama is unavailable, the narration falls back to deterministic text rendering.

## Requirements

- `python3.12`
- local Ollama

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

## Repository Map

- [src/agent_governance_demo/app.py](src/agent_governance_demo/app.py): FastAPI app and routes
- [src/agent_governance_demo/scenarios.py](src/agent_governance_demo/scenarios.py): deterministic scenario engine
- [src/agent_governance_demo/governance.py](src/agent_governance_demo/governance.py): trust and policy evaluation logic
- [src/agent_governance_demo/langchain_workflow.py](src/agent_governance_demo/langchain_workflow.py): LangChain tools and Ollama-backed narration
- [web/index.html](web/index.html): layered UI shell
- [web/static/app.js](web/static/app.js): client rendering and polling
- [web/static/styles.css](web/static/styles.css): layout and presentation

## Notes

- This is a demo-first environment, so the scenarios are deterministic by design.
- The goal is to make governance visible and teachable during a live walkthrough.
- The trust model is intentionally explicit so the operator can understand why posture changed.
