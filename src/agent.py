import logging
import os
from datetime import datetime
from zoneinfo import ZoneInfo

from dotenv import load_dotenv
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
    Patient,
    dev_room_patient,
    patient_by_id,
    simulated_patient,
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


def resolve_patient(room_name: str, userdata: dict | None) -> Patient | None:
    """The patient whose chart this call carries, or None.

    This MVP has no caller-ID lookup: the person is chosen by id in the dev
    frontend (a ``dev-<patient_id>`` room) or injected by a simulation
    scenario's ``userdata``.
    """
    if (patient_id := simulated_patient(userdata)) is not None:
        return patient_by_id(patient_id)
    if (patient_id := dev_room_patient(room_name)) is not None:
        return patient_by_id(patient_id)
    return None


class Assistant(Agent):
    def __init__(self, patient: Patient | None, *, now: datetime) -> None:
        self._has_chart = patient is not None
        super().__init__(instructions=assistant_instructions(patient, now=now))

    async def on_enter(self) -> None:
        try:
            await self.session.generate_reply(
                instructions=greeting_instructions(has_chart=self._has_chart)
            )
        except RuntimeError as exc:
            # The caller can hang up before the greeting is generated; the
            # session is closing, so there is no one to greet.
            if "is closing" not in str(exc):
                raise
            logger.debug("skipped greeting: session already closing")


server = AgentServer()


@server.rtc_session(agent_name="agent-ortho")
async def my_agent(ctx: JobContext) -> None:
    ctx.log_context_fields = {"room": ctx.room.name}

    # Wait for the caller so the greeting never fires into an empty room.
    await ctx.wait_for_participant()
    sim = ctx.simulation_context()
    patient = resolve_patient(
        ctx.room.name, sim.userdata() if sim is not None else None
    )
    now = datetime.now(IST)
    logger.info("caller identified", extra={"identified": patient is not None})

    session = AgentSession(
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
        agent=Assistant(patient, now=now),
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
