<a href="https://livekit.io/">
  <img src="./.github/assets/livekit-mark.png" alt="LiveKit logo" width="100" height="100">
</a>

# Agent-Ortho

A Tamil/Tanglish voice agent for post-op orthopaedic follow-up at a Chennai
clinic. Built with [LiveKit Agents for Python](https://github.com/livekit/agents)
and [LiveKit Cloud](https://cloud.livekit.io/).

It is a **single speech-to-speech agent** — **Grok Voice 3.0** through
[LiveKit Inference](https://docs.livekit.io/agents/models/inference/) — so there
is no STT/LLM/TTS pipeline to orchestrate and **one credential** (LiveKit Cloud).

## What it does

- Speaks **colloquial Chennai Tamil / Tanglish** — never literary Tamil, never
  pure English.
- Sounds like a person on a phone call, not an assistant: short turns, one
  question at a time, natural backchannels, empathy that matches the moment.
- Stays inside a patient-coordinator role: no diagnosis, no prescription, and a
  clear path for emergencies.

The behavior lives in the speech-style prompt in
[`src/instructions.md`](src/instructions.md); [`src/prompts.py`](src/prompts.py)
assembles it with the caller's context. [`PLAN.md`](PLAN.md) has the full design
and [`scenarios.yaml`](scenarios.yaml) holds the behavior tests.

## Stack

| Layer | Choice |
|---|---|
| Transport / hosting | LiveKit Cloud |
| Voice model | Grok Voice 3.0 (`xai/grok-voice-3.0`), speech-to-speech, via LiveKit Inference |
| Voice | `naksh` — warm, thoughtful, Indian accent |
| Turn detection | Grok server VAD with barge-in (`interrupt_response`) |
| Noise cancellation | ai-coustics `QUAIL_VF_S` voice isolation |

## Setup

Install the [LiveKit CLI](https://docs.livekit.io/intro/basics/cli/) (2.18.8 or
later), then install dependencies with [uv](https://docs.astral.sh/uv/):

```console
uv sync
```

Sign up for [LiveKit Cloud](https://cloud.livekit.io/), copy `.env.example` to
`.env.local`, and fill it in — or let the CLI write it:

```console
lk cloud auth
lk app env --write --destination .env.local
```

Only LiveKit credentials are required; Grok is served through LiveKit Inference.
Optional overrides:

| Variable | Default | Purpose |
|---|---|---|
| `GROK_MODEL` | `xai/grok-voice-3.0` | Pinned voice model |
| `GROK_VOICE` | `naksh` | Voice. Caring alternatives: `carina`, `celeste`, `luna` (no Indian accent) |

## Run the agent

```console
lk agent console   # talk to it in your terminal
lk agent dev       # connect to LiveKit Cloud for a frontend, phone call, or Agent Console
uv run src/agent.py start   # production
```

## Testing and debugging

Simulations run full multi-turn conversations against the agent on LiveKit
Cloud, then judge each transcript:

```console
lk agent simulate text --scenarios scenarios.yaml
```

The [`Simulations`](.github/workflows/simulations.yml) workflow runs the same
file on every merge to `main`. A scenario can pin the caller by passing
`caller_number` in its `userdata`; the agent reads it through
`ctx.simulation_context()`, so the chart-injection, not-on-file, and
shared-number paths are exercised deterministically. For turn-by-turn checks,
use the [agent debugger](https://docs.livekit.io/testing/debugger/):

```console
lk agent debugger start
lk agent debugger say "Vanakkam"
lk agent debugger stop
```

Run `lk agent dev --log-level DEBUG` for verbose logs, and open the
[Agent Console](https://docs.livekit.io/testing/agent-console/) to inspect
turn-taking and model timing for a live session.

## Telephony

The plan targets inbound and outbound calls on a local Indian SIP trunk
(Exotel recommended). See the [telephony guide](https://docs.livekit.io/telephony/)
and [building performant voice agents in India](https://livekit.com/blog/building-performant-voice-agents-india).

## Deploying

The included `Dockerfile` deploys to LiveKit Cloud or any container platform.
See the [deployment guide](https://docs.livekit.io/deploy/agents/). To keep
latency low for users in India, deploy the agent to the Mumbai (`ap-south`)
region.

## Status

The base voice agent is built and locked, and the caller's record is now
resolved and injected: the phone number (SIP `sip.phoneNumber`, or the person
selected in the dev frontend) maps to a chart, and the chart card goes into the
guidance before the agent speaks. There is no identity-verification step —
caller ID alone identifies the patient, and when a number matches more than one
record no chart is loaded and the caller is routed to staff.

The patient data lives in `src/clinic.py`, backed by the synthetic
`src/data/patients.json`; `find_patients()` and `phone_for_patient()` are the
only boundary an HIS client replaces later. Still unbuilt from
[`PLAN.md`](PLAN.md): the recall floor, tickets, and the HIS bridge. The open
risk is Tamil/Tanglish quality on Grok Voice 3.0, which xAI does not list as a
supported language; it is validated by listening and by the scenarios in
[`scenarios.yaml`](scenarios.yaml), which now cover language, empathy, safety,
chart injection, not-on-file, and shared-number hand-off.
