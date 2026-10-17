import logging
import os
from datetime import datetime
from zoneinfo import ZoneInfo

from dotenv import load_dotenv
from livekit import rtc
from livekit.agents import (
    Agent,
    AgentServer,
    AgentSession,
    JobContext,
    TurnHandlingOptions,
    cli,
    inference,
    room_io,
)
from livekit.plugins import ai_coustics
from openai.types.realtime.realtime_audio_input_turn_detection import ServerVad

from clinic import (
    CallContext,
    ClinicConfig,
    PatientRepository,
    SyntheticPatientRepository,
    dev_patient_id,
    simulated_ani,
)
from prompts import assistant_instructions, greeting_instructions

load_dotenv(".env.local")

logger = logging.getLogger("agent-ortho")

# Grok Voice 3.0 speech-to-speech, served through LiveKit Inference — one
# LiveKit Cloud credential, no separate provider key.
# Pinned (not `grok-voice-latest`) for production stability.
GROK_MODEL = os.getenv("GROK_MODEL", "xai/grok-voice-3.0")
# `naksh`: warm, thoughtful, Indian accent, tagged for Support — the best fit
# for Tamil/Tanglish care calls. Alternatives with a caring register: carina
# (soft/empathetic), celeste (compassionate/reassuring), luna (gentle/nurturing).
GROK_VOICE = os.getenv("GROK_VOICE", "naksh")

IST = ZoneInfo("Asia/Kolkata")

_repository: SyntheticPatientRepository | None = None


def repository() -> PatientRepository:
    """The patient repository. Synthetic now; an HIS client later."""
    global _repository
    if _repository is None:
        _repository = SyntheticPatientRepository.from_csv()
    return _repository


def resolve_ani(
    participant: rtc.RemoteParticipant,
    clinic: ClinicConfig,
    room_name: str,
    repo: PatientRepository,
) -> str | None:
    """Resolve the caller's number.

    Production: the SIP participant's ``sip.phoneNumber``. Web/console testing:
    a person selected in the frontend, carried in a ``dev-<patient_id>`` room
    name, or a configured fallback number. Downstream code is identical.
    """
    if participant.kind == rtc.ParticipantKind.PARTICIPANT_KIND_SIP:
        return participant.attributes.get("sip.phoneNumber")
    if (patient_id := dev_patient_id(room_name)) is not None:
        chart = repo.get_chart(patient_id)
        if chart is not None:
            return chart.patient.phone
    return clinic.dev_ani or os.getenv("DEV_CALLER_NUMBER")


class Assistant(Agent):
    def __init__(self, call: CallContext) -> None:
        super().__init__(instructions=assistant_instructions(call))

    async def on_enter(self) -> None:
        call: CallContext = self.session.userdata
        await self.session.generate_reply(
            instructions=greeting_instructions(has_chart=call.chart is not None)
        )


server = AgentServer()


@server.rtc_session(agent_name="agent-ortho")
async def my_agent(ctx: JobContext) -> None:
    ctx.log_context_fields = {"room": ctx.room.name}

    # Static config arrives as agent dispatch metadata; the caller's number is a
    # SIP participant attribute. Together they resolve the chart before the
    # agent speaks, so there is no identity-verification step.
    clinic = ClinicConfig.from_metadata(ctx.job.metadata)
    participant = await ctx.wait_for_participant()
    repo = repository()
    ani = resolve_ani(participant, clinic, ctx.room.name, repo)
    # A simulation has no SIP participant. If the scenario supplies a caller
    # number, use it so the chart-injection and no-match paths are exercised
    # deterministically. Absent in production, so this is a no-op there.
    if (sim := ctx.simulation_context()) is not None:
        ani = simulated_ani(sim.userdata()) or ani

    call = CallContext(
        clinic=clinic,
        ani=ani,
        now=datetime.now(IST),
        repo=repo,
        candidate_ids=repo.find_patient_ids_by_phone(ani) if ani else [],
    )
    logger.info(
        "caller identified",
        extra={"identified": call.identified, "candidates": len(call.candidate_ids)},
    )

    session = AgentSession[CallContext](
        userdata=call,
        llm=inference.RealtimeModel(
            model=GROK_MODEL,
            voice=GROK_VOICE,
            # Grok's built-in server VAD. threshold 0.7 is less sensitive, which
            # suits noisy phone audio better than the 0.5 default; a 500 ms
            # silence window gives elderly patients room to pause mid-sentence
            # instead of being cut off at the 200 ms default.
            turn_detection=ServerVad(
                type="server_vad",
                threshold=0.7,
                prefix_padding_ms=300,
                silence_duration_ms=500,
                create_response=True,
                interrupt_response=True,
            ),
        ),
        # Realtime models use their own server-side turn detection. "realtime_llm"
        # is the documented mode for this; None would disable turn detection
        # instead of using the model's.
        turn_handling=TurnHandlingOptions(turn_detection="realtime_llm"),
    )

    await session.start(
        room=ctx.room,
        agent=Assistant(call),
        room_options=room_io.RoomOptions(
            audio_input=room_io.AudioInputOptions(
                noise_cancellation=ai_coustics.audio_enhancement(
                    model=ai_coustics.EnhancerModel.QUAIL_VF_S
                ),
            ),
        ),
    )


if __name__ == "__main__":
    cli.run_app(server)
