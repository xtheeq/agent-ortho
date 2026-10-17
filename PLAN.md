# Agent-Ortho — Finalized Plan

Post-op orthopaedic follow-up + telecalling agent for a Chennai clinic.
Source requirements: `DebAjqXzJum_transcript.md`, `DeWz5bjJkaj_transcript.md`.

Verdict: **satisfiable** — operational job completely, clinical safety net to a
measurable standard. "AI replaces the doctor" is out of scope by design.

> **Implementation status (locked 2026-10-17).** The base voice agent is built:
> a single **Grok Voice 3.0** speech-to-speech agent on LiveKit Cloud, served
> through **LiveKit Inference** (one credential, no xAI key), voice `naksh`,
> Grok server VAD with barge-in, ai-coustics `QUAIL_VF_S` isolation. Behavior is
> the Tanglish speech-style set in `src/agent.py`; behavior tests are in
> `scenarios.yaml`. **Not built yet:** the identity gate, hot context, recall
> floor, tickets, and the HIS bridge (§3, §5). `scenarios.yaml` and this status
> replace the earlier cascaded STT-LLM-TTS exploration.

---

## 0. v1 scope — existing post-op patients only

**In scope:** patients already in the HIS who are inside a post-op follow-up window
(knee replacement, knee arthroscopy, ACL, meniscus). Two triggers, one product:
inbound complication calls, and outbound day-3/7/14 cadence calls. Same patient,
same chart, same agent — set off by a ring or by a cron.

**Out of scope for v1: new-patient enquiries.**

The 150–200/day inbound line is ~85–95% new-patient enquiry. Evidence: 12–17%
booking conversion (too low for post-op reviews, which convert near 100%),
"who is coming with investigations, take all these details" (pre-consult intake),
"to the correct patients must send a message" (enquiry routing), and the job title
itself — *Telemarketing* Representative.

Those calls have no chart, no procedure, no post-op day and no red flags. Context
preloading, the assessor and the recall floor would have no inputs and do nothing —
the expensive parts of this design would sit idle on the highest-volume traffic.

Rationale: reel 1's problem (post-op complications, escalation, day 3/7/14) is an
**existing** patient problem. Reel 2's volume is a **new** patient funnel. Build the
one the doctor described. New-patient enquiry is a separate, easier, lower-stakes
product and is deliberately not built here.

> **Effective rule: if the caller cannot be matched to a chart, the agent is not for
them.** No lead capture, no enquiry flow, no new-patient booking — a warm hand-off
to the front desk (§3).

---

## 1. Confirmed stack (verified by search, Jan 2026)

**One stack. No second path, no fallback route.**

Pins verified against live docs via the LiveKit Docs MCP (2026-10-17):
`livekit-agents@1.8.8` (2026-10-15); install `livekit-agents~=1.8` — Grok runs
through LiveKit Inference, so the `[xai]` plugin is not required.

| Layer | Choice | Status |
|---|---|---|
| Realtime transport | LiveKit Agents (Python) `~1.8`, `livekit-agents@1.8.8` | verified current |
| Voice model | **Grok Voice 3.0** = `xai/grok-voice-3.0` (Inference) or plugin default `grok-voice-latest` | Grok Voice 3.0 *replaced* Think Fast 2.0 in the 1.8.8 model lists; 5 voices; native function tools; server VAD built in |
| Access path | **LiveKit Inference** — no xAI key, LiveKit Cloud credentials, LiveKit bills usage | alternative: `livekit-plugins-xai` with own `XAI_API_KEY` |
| Reasoning / assessment | LiveKit **`DecisionModel`** — provider-neutral batched decisions over a conversation | new in 1.8.8; `POST /v1/decisions`. See §11 |
| Telephony | **Exotel** SIP → LiveKit (India-native) | ANI = `sip.phoneNumber` (§3) |
| Observability / eval | LiveKit Agent Observability + data hooks | transcripts, traces, recordings, **free PII redaction**; `e2e_latency` metric built in |

Key docs:
- https://docs.livekit.io/agents/models/realtime/plugins/spacexai/
- https://x.ai/news/grok-voice-3
- https://livekit.com/blog/verify-sip-caller-identity
- https://livekit.com/blog/building-performant-voice-agents-india

---

## 2. The one idea

**A single Grok Voice 3.0 speech-to-speech agent, on LiveKit, that owns the whole
patient conversation — preloaded with the chart so it never re-asks, adaptive in
its questioning so it finds the severity, backed by a rule floor that can only
raise an alarm, ending every call with a human who acks.**

Why S2S is the only route, not a preference: the doctor's stated requirement is
empathy — "to talk to patients correctly there should be some Empathy… it would be
good to show some Emotions." **Emotion lives in timing as much as timbre** —
backchannels, interrupting a rambler, pausing for someone frightened. A cascaded
STT→LLM→TTS stack at 900ms+ cannot do that; it reads cold even with an expressive
voice. Grok Voice 3.0 is sub-second with native tool calling, so the conversation
layer is genuinely a conversation. There is no second path to maintain.

The stack is also coherent in one direction: LiveKit transports it, Grok speaks and
reasons it, Grok text assesses it, Exotel connects it, our DB/rules/dashboard make
it safe and accountable. Nothing else in the pipeline.

### Cost is a duration problem, not a routing problem

One path means one lever: how long calls run. 5,200 calls/mo, $0.08/min.

| Mean call length | Voice AI | + tel/infra | Total ₹/mo | vs staff (₹80k–1L) |
|---|---|---|---|---|
| 3.0 min | $1,248 | ~$198 | **₹1.27L** | above |
| **2.0 min (target)** | $832 | ~$198 | **₹91k** | **parity** |
| 1.5 min | $624 | ~$198 | **₹72k** | below |

This is why the design pays for itself: hot context kills the re-asking, slot
guards kill the wasted turns, and the assessor runs off the transcript instead of
interrogating the caller again. **Target mean ≤ 2 min**, which lands the whole
thing at the cost of the four people it augments. Emotionally-weighted calls will
run longer — that is the price of the decision, tracked in §7.

### The two preconditions (go/no-go, not forks)

These are not fallbacks. If either fails, the project stops — there is no plan B.

1. **STILL OPEN — Grok Voice 3.0 must speak Tamil/Tanglish well.** The model lists
   20 languages with mid-call switching; Hindi is confirmed, **Tamil is not, and
   the LiveKit model page does not enumerate languages.** Test in week 1: 30 real
   Tanglish utterances (noise, elderly speakers) → `xai/grok-voice-3.0` → doctor +
   2 staff rate naturalness / emotion / comprehension.
2. **RESOLVED — transcripts exist.** 1.8.8 changelog: *“xAI: hosted sessions now
   emit one final user transcript per turn.”* Plus `input_audio_transcription`,
   which LiveKit Inference defaults to the `grok-transcribe` model. Note the
   wording: **final per turn, not interim** — the assessor and the
   safety-netting audit read turn-level text, which is sufficient for both.
   `transcription_node()` is available if the text needs adjusting before use.

**PHI note:** every call sends PHI to xAI. Confirm the LiveKit HIPAA-eligible
model list / BAA posture in case the hospital chain requires it.

---

## 3. Final architecture

```
inbound/outbound call (Exotel SIP → LiveKit room)
  │
  ├─ Layer 1  TRUNK       — accept only clinic trunks
  ├─ Layer 2  DISPATCH    — rule → room + agent dispatch metadata
  │            ANI = `sip.phoneNumber`  (also `sip.callID`, `sip.callStatus`)
  │            dispatch-rule metadata is inherited by every SIP participant
  │            it creates → inject clinic/line/surgeon BEFORE the agent speaks
  │            ANI → ranked candidate patients            (never assume match)
  │            ── implemented v1: caller ID only ──
  │            exactly one match → inject that chart; no DOB gate
  │            [planned] 2-factor verify: name + DOB / last-visit / which-knee
  │            [planned] caregiver proxy path + relationship record
  │
  │            NO MATCH / shared number (v1) or verify failure (later)
  │              → WARM HAND-OFF to front desk. v1 does not serve new
  │                patients: no lead capture, no enquiry flow, no booking.
  │                Log the hand-off (measures out-of-scope volume).
  │
  ├─ contact-reason router: post_op_knee | other_ortho | unrelated_medical | admin | emergency
  │            (unrelated/emergency → DROP knee context from active prompt)
  │            emergency → immediate warm hand-off + floor rule fires P0
  │
  ├─ assemble_hot_context()  ≤500 tokens, every fact timestamped
  │            procedure, side, surgery_date → post_op_day,
  │            EXPECTED trajectory for that day, threshold modifiers
  │            (diabetes, anticoagulants), allergies, last visit, open tickets,
  │            last call outcome, context_as_of
  │
  ├─ AgentSession  ── grok-voice-latest (S2S, single path)
  │    ├─ interviewer: adaptive, hypothesis-driven, consumes next_best_question
  │    ├─ tools (authz-gated at tool layer, not prompt):
  │    │     get_recent_notes() get_labs() get_meds() get_imaging()
  │    │     get_previous_call()  book_appointment()  send_message()
  │    │     escalate(reason, symptoms, severity)   ← can only RAISE
  │    └─ conflict detector: chart vs patient → ticket, never silent resolve
  │
  ├─ LLM assessor  — `DecisionModel` batched decision over the ChatContext
  │     new in 1.8.8, provider-neutral, does not delay replies (§11)
  │     output: severity 1..4 | drivers | ruled_out | missing
  │             next_best_question | context_confidence
  │
  ├─ deterministic RECALL FLOOR  (~40 rules, one-way ratchet)
  │     can raise severity, never lower it. Wins over the LLM.
  │
  └─ ticket → CLINICAL INBOX (human acks; 0 auto-close)
        SLA: P0 5min, P1 30min → unacked escalates up the rota
        ticket carries hot context + delta → nobody re-asks the patient

every call ends with SAFETY-NETTING (required, transcript-checked)
```

Data model: `patient, surgery, encounter, slot, flag, ticket, rule,
consent, context_access_log, handoff`

---

## 4. Newly de-risked by search

| Risk | Resolution |
|---|---|
| Caller identity is hard | LiveKit has a first-party 3-layer caller-verification pattern (trunk / dispatch rule / agent) |
| PHI in recordings | LiveKit Observability **PII redaction**, no extra cost |
| Can't measure accuracy | LiveKit data hooks → transcripts + traces per session → feeds the eval harness |
| India telephony | Exotel published LiveKit reference architecture; Plivo $0.0028/min inbound |
| Latency | Sub-second is the vendor claim; LiveKit guidance is to co-locate the agent with the model stack. Measure p50/p95, don't assume |
| Tamil S2S | **Not resolved** — unverified on Grok Voice 3.0. This is precondition 1 (§2), tested in week 1 |

---

## 5. Phases and exit criteria

| Phase | Work | Exit criteria | Audio needed? |
|---|---|---|---|
| **0a** | **Tamil/Tanglish S2S go/no-go** — 30 real utterances rated by the doctor + 2 staff; plus transcript-event check | Pass → proceed. Fail → project stops | yes |
| **0b** | HIS integration probe (read `surgery_date`, `procedure`, write `appointment`, `call_outcome`) | A live read+write against the real system | no |
| **1** | Schema + `assemble_hot_context()` + post-op day derivation, CSV-seeded | Fixture DB; day-3/7/14 computed correctly for 20 cases | no |
| **2** | Recall floor rules + `escalate` + `ticket` | 0 under-triage on the 30-case fixture set | no |
| **3** | Clinical inbox: ack / SLA timer / rota escalate / outcome labels | 100% acked, 0 auto-closed, in a load test | no |
| **4** | LiveKit agent: identity gate, contact-reason router, Grok S2S session, tools | End-to-end call books an appointment and writes back | yes |
| **5** | 200–300 real Tamil/Tanglish calls, consultant-labelled; measure KPI table | Meets acceptance scorecard (§7) | yes |
| **6** | Outbound cadence (day 3/7/14), hospital-software bridge | 100% cadence coverage | yes |

**Phase 4 scope:** the identity gate serves *existing* patients only. The no-match
path ends in a front-desk hand-off from day one — never a stub to be "filled in later".

**Ordering rule: phases 1–3 are the whole safety story and need no voice model.**
If the demo works at phase 3, the design is right — and the Tamil gate in 0a has
already removed the only existential risk before that work starts.

---

## 6. Budget (monthly, 5,200 calls, single path)

| | ₹/mo @ 2 min target | note |
|---|---|---|
| Grok Voice 3.0 | ~73,000 | $0.08/min — the only cost driver that matters |
| Telephony (Exotel) | ~7,000 | |
| Infra (agent compute, in-region) | ~10,000 | co-locate with the model stack |
| **Total** | **≈ ₹90,000** | parity with the 4 hires |

One lever: **mean call duration**. Duration creep is the only thing that can put
this above staff cost — so it is a tracked metric (§7), not an afterthought.

---

## 7. Acceptance scorecard (the contract)

```
Recall (P0/P1 red flags)        = 100% on labelled eval set (n≥200)
Red-flag recall (all)           ≥ 98%
Under-triage vs consultant      ≤ 1%, every case reviewed, never averaged
Post-op cadence coverage        = 100% of patients in window
Booking correctness             ≥ 95% against HIS
Escalation ack within SLA       = 100%
Auto-closed tickets             = 0
Safety-netting delivered        = 100% of calls (transcript-checked)
Calls ending w/ missing slots   ≤ 10%
Median turns-to-severity        ≤ 8
-- scope discipline --
No-match hand-off rate          = 100% transferred, 0 dropped, 0 served
Out-of-scope volume (measured)  logged, reviewed monthly (informs v2)
-- cost control (the one lever) --
Mean call duration               ≤ 2:00 (hard target: unit economics)
p90 call duration                tracked, reviewed monthly
-- empathy (the reason for S2S; must be shown, not assumed) --
Barge-in handled                 ≥ 95% of attempts
true-interruption latency        ≤ 300ms, p50
Backchannel rate                 ≥ 1 per 45s of patient speech
Patient-rated warmth             ≥ 4.0 / 5, n≥50
Median end-to-end latency        ≤ 700ms, p50
Transcript availability          = usable for Tamil/Tanglish (precondition 2)
```

Compute from LiveKit data hooks + `ticket` outcomes. Measurable in phase 2–3
with zero audio.

---

## 8. Compliance (India)

- **DPDP Act 2023 s.6** — consent must be free, specific, informed, unconditional,
  unambiguous, with clear affirmative action. **Explicit consent required before
  outbound calls involving health data.** Store `consent_at` + version.
- Caregiver/proxy calls need their own consent record + `relationship`.
- Minimize PHI in prompts (hot context ≤500 tokens is a privacy control).
- Log every context read against the call id; honour retention windows.
- PII redaction on recordings/transcripts.
- Language discipline: **coordination + escalation capture**, clinician decides.
  Do not market as triage/diagnosis (SaMD risk).
- LiveKit offers BAA on Scale tier + a HIPAA-eligible model list; xAI/Sarvam
  eligibility must be checked if any partner asks for it.

---

## 9. Residual risks, ranked

1. **HIS has no API** → screen automation; months, brittle. Mitigate: probe in phase 0.
2. **Human ack discipline** → schedule + rota, not code. No ack = automation theater.
3. **LLM sycophancy** — patient minimises symptoms ("I'm fine, just give the tablet").
   Mitigate: floor rules fire regardless of patient self-report; interviewer told
   that patient reassurance is not data.
4. **Anchoring / diagnostic momentum** — primed chart causes under-triage of a new
   problem. Mitigate: expected-vs-actual framing, contact-reason router drops knee
   context, contradiction detection.
5. **Deterioration between calls** → safety-netting on every call + line always
   reaches a human.
6. **Duration creep** → mean call length is the unit economics. Track it, review
   monthly. It is the only thing that can make this cost more than the staff.
7. **Scope creep to new-patient enquiries** — the highest-volume traffic is
   out-of-scope work, so it will feel like the obvious next step. It is a different
   product with no chart and no triage. v1 hands those calls off and *measurably*
   counts them (§7) rather than quietly absorbing them.

## 10. Decisions

- **Stack: fixed.** LiveKit Agents + Grok Voice 3.0 S2S + Grok text assessor +
  Exotel + our DB/rules/dashboard. No alternative path is built or maintained.
- **Preconditions (go/no-go, week 1):** Tamil/Tanglish S2S quality, and usable
  transcript events. If either fails, the project stops rather than reroutes.
- **Unit economics rest on one number:** mean call duration ≤ 2:00.
- **v1 scope is fixed at existing post-op patients** (§0). A caller who cannot be
  matched to a chart is handed off to the front desk — not served, not captured.

---

## 11. Live-docs verification (LiveKit Docs MCP)

LiveKit's Docs MCP server is wired into this repo at `.pi/mcp.json`
(`https://docs.livekit.io/mcp`, streamable HTTP). It exposes 9 tools:
`get_docs_overview`, `get_sdks`, `get_pages`, `docs_search`, `get_changelog`,
`get_python_agent_example` *(deprecated)*, `get_pricing_info`,
`submit_docs_feedback`, `code_search`.

Re-verify with `pi mcp list`. Set up again with:

```shell
pi mcp add livekit-docs -l --url https://docs.livekit.io/mcp
```

### Resolved from live docs (2026-10-17)

| Question | Answer | Source |
|---|---|---|
| Do we get transcripts? (precondition 2) | **Yes** — "xAI: hosted sessions now emit one final user transcript per turn"; `input_audio_transcription` defaults to `grok-transcribe` | 1.8.8 changelog; xAI plugin page |
| Exact model + install | `xai/grok-voice-3.0`; `uv add "livekit-agents[xai]~=1.8"`; current release `1.8.8` | xAI plugin page; `get_changelog livekit/agents` |
| Do we need an xAI API key? | **Optional** — LiveKit Inference uses LiveKit Cloud creds and bills via LiveKit | xAI plugin page |
| Caller number for the identity gate | `sip.phoneNumber` (+ `sip.callID`, `sip.callStatus`) | `/reference/telephony/sip-participant` |
| How to inject context before the agent speaks | Dispatch-rule metadata is inherited by every SIP participant it creates — route per clinic/line/workflow | `/telephony/accepting-calls/dispatch-rule/` |
| Barge-in / interruptions | `interrupt_response=True` in server VAD config; `threshold=0.5`, `prefix_padding_ms=300`, `silence_duration_ms=200` | xAI plugin page |
| How to measure the latency KPI | `e2e_latency` on assistant message metrics via `conversation_item_added` | 1.8.7 changelog |
| Assessor implementation | Use **`DecisionModel`** (new in 1.8.8) — provider-neutral batched decisions over a `ChatContext`; `POST /v1/decisions`; does not delay replies | 1.8.8 changelog; `code_search livekit/agents DecisionModel` |

Note that the live server exposed **9** tools while the published reference page
documents 7 — the live server is the source of truth.

### Still unverified — do not assume

1. **Tamil/Tanglish on `xai/grok-voice-3.0`.** xAI's supported-language list does
   **not** include Tamil; it falls under "additional languages … with varying
   degrees of accuracy." Informal listening found Grok the most natural voice, but
   this is precondition 1 and remains the project's only existential risk (§2). The
   30-utterance gate in §5 still needs to be run and rated.
2. **HIPAA/BAA for the xAI models via LiveKit Inference.** Updated: xAI states its
   Voice APIs are **HIPAA Eligible** and **SOC 2 Type II**, with audio processed in
   real time and never stored. LiveKit offers a BAA on the Scale plan. Confirm the
   hospital chain's requirement and the LiveKit-side BAA before a PHI deployment.
3. **LiveKit-side cost.** The §6 budget uses third-party per-minute pricing; verify
   the Inference and telephony lines with `get_pricing_info` and re-derive.

### Adoption risk

`DecisionModel` shipped in `1.8.8` on 2026-10-15 — two days before this check.
Adopt it behind a thin wrapper so the assessor can fall back to a plain
structured-output LLM call if the API churns.
