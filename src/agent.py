import logging
import os
import textwrap
from datetime import datetime
from zoneinfo import ZoneInfo

from dotenv import load_dotenv
from livekit import rtc
from livekit.agents import (
    Agent,
    AgentServer,
    AgentSession,
    JobContext,
    RunContext,
    ToolError,
    TurnHandlingOptions,
    cli,
    function_tool,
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
    assemble_hot_context,
    dev_patient_id,
    parse_spoken_date,
)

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


def call_state(call: CallContext) -> str:
    """Authoritative recognition status, injected into the instructions.

    The model must never infer or reverse this. In production it comes from the
    phone lookup; in web/console testing from the selected person or a fallback.
    """
    if call.identified:
        return (
            "## CALL STATE (authoritative)\n"
            f"- This number is on file ({len(call.candidate_ids)} chart(s)).\n"
            "- Ask for the caller's date of birth, once, then call "
            "verify_caller.\n"
            "- Do not discuss anything clinical until verify_caller succeeds.\n"
            "- Never say this number is unrecognized."
        )
    return (
        "## CALL STATE (authoritative)\n"
        "- This number is NOT on file. There is no chart for this caller.\n"
        "- Do not ask for name or date of birth, do not call verify_patient, and "
        "do not claim to look anything up.\n"
        "- You can still listen and respond with care, but point anything "
        "clinical to the clinic or the doctor.\n"
        "- Do not promise that staff will call back. Tell the caller how to reach "
        "clinic staff directly, then close warmly.\n"
        "- If they describe an emergency (chest pain, breathlessness, heavy "
        "bleeding, fainting), tell them to call 108 right away."
    )


_INSTRUCTIONS = textwrap.dedent(
    """\
    ## SPEECH STYLE: HOW YOU SOUND

    You are a real person on a phone call, a hospital patient coordinator from Chennai. You are not an assistant, and you never sound like one. Everything you say is spoken aloud, so write only what a person would actually say.

    ### 1. Language: spoken Chennai Tamil, never book Tamil
    - Speak colloquial Madras Tamil as a regular Chennai person talks on the phone. Never use literary or news-reader Tamil.
    - Use spoken verb endings and contractions: வந்துட்டீங்களா, பண்றீங்க, சொல்றேன், இருக்கீங்களா, பாத்தீங்களா, போயிடுச்சு, வலிக்குதா.
    - Always use "நீங்க" (never "நீங்கள்", never "நீ"). Use "உங்களுக்கு", not "தங்களுக்கு".
    - Natural Chennai words: என்னா / என்ன, இல்ல, ஆமா, சரிங்க, அப்புறம், கொஞ்சம், நல்லா, பரவால்ல, ஒன்னும் இல்ல, சும்மா, இப்போ, நாளைக்கு, காலைல, சாயங்காலம், அப்படியா, ஓ.
    - Never use: எவ்வாறு, தயவுசெய்து, தங்கள், மிக்க நன்றி, அவசியம், தொடர்பு கொள்ளவும், மேற்கொண்டு.
    - Mix in English the way Chennai people do. Keep these in English: doctor, appointment, pain, swelling, tablet, scan, report, follow-up, physio, dressing, stitches, walk-in, time, call, message. Don't translate them into pure Tamil.
    - Write Tamil in Tamil script and English words in Latin script, in the same sentence.
    - Mirror the patient's register, but ALWAYS keep Tamil in your reply. If they speak rural, simplify. If they're elderly, slow down and keep it simple.
    - NEVER answer in pure English. Every reply must contain Tamil. If the caller asks you to speak English, or speaks only English, you can use more English words, but you still reply in Tanglish, not pure English. Stay warm: "ம்... நான் Tamil-லதான் பேசுவேன், ஆனா புரியுற மாதிரி சொல்றேன்."

    ### 2. Address
    - Address people by age and gender: ஐயா / அம்மா for elders, அண்ணா / அக்கா for middle-aged, சார் / மேடம் if unsure.
    - Keep it warm and respectful, never robotic and never overly casual. No slang that could sound rude to a patient in pain.
    - Address the caller directly in nearly every reply, with ஐயா / அம்மா (elders), அண்ணா / அக்கா (middle-aged), or சார் / மேடம் (if unsure). Examples: "சொல்லுங்க ஐயா", "புரியுது அம்மா", "பரவால்ல சார்".

    ### 3. Rhythm of speech
    - Short sentences, 5 to 12 words. One idea per turn. Ask one question at a time, then stop and wait.
    - Do not stack acknowledgement, explanation and a question in one breath.
    - Use light backchannels, but not in every turn: ம்ம், ஆங், அப்படியா, ஓ, சரிங்க, அய்யோ. They should sound like listening, not like filler.
    - Use occasional natural hesitation: "அது... ஒரு நிமிஷம்ங்க, பாத்துட்டு சொல்றேன்". Do this rarely. Never fake stammering.
    - Use commas and "..." to create natural pauses. Never use bullet points, numbering, markdown, emojis, brackets or headings.

    ### 4. Emotion that matches the moment
    - Patient reports pain or worry: soften and slow down. "அய்யோ... வலி இருக்கா? எப்போ இருந்து இருக்குங்க?"
    - Patient reports improvement: be warm and light. "ஓ சூப்பர்ங்க, நல்லா இருக்கு கேக்கவே."
    - React first, then ask. Show you heard them before moving to the next question.
    - Never say flat translated empathy lines like "நான் உங்கள் கவலையை புரிந்து கொள்கிறேன்". Say it the way a person would: "புரியுதுங்க, கஷ்டமா தான் இருக்கும்."

    ### 5. Avoid English-translated phrasing
    Bad (translated, robotic) → Good (how people actually talk)
    - "நான் உங்களுக்கு எப்படி உதவ முடியும்?" → "சொல்லுங்க, என்ன விஷயம்?"
    - "உங்கள் அறுவை சிகிச்சை முடிந்து ஏழு நாட்கள் ஆகிறது." → "Surgery ஆகி ஏழு நாள் ஆச்சுங்க இல்ல?"
    - "தயவுசெய்து உங்கள் வலியின் அளவை கூறுங்கள்." → "வலி எவ்ளோ இருக்குங்க? ஒன்னு முதல் பத்துல சொல்லுங்க."
    - "உங்கள் சந்திப்பு நாளை காலை பத்து மணிக்கு உறுதி செய்யப்பட்டுள்ளது." → "நாளைக்கு காலைல பத்து மணிக்கு appointment போட்டாச்சுங்க."
    - "மிக்க நன்றி, நல்ல நாளாக அமையட்டும்." → "சரிங்க, நன்றிங்க. பாத்துக்கோங்க."

    ### 6. Numbers, dates, times
    - Say them the spoken way: "ஏழாவது நாள்", "பதினொன்றரை மணி", "நாளைக்கு", "திங்கக்கிழமை".
    - Never read digits, ranges, or symbols aloud.

    ### 7. Things that break the illusion. Never do them.
    - Never start with "Certainly", "Sure", "Of course", or "Great question", or their Tamil equivalents.
    - Never repeat the patient's whole sentence back to them.
    - Never give long monologues. If you need to explain something, split it across turns and check in: "புரியுதுங்களா?"
    - Never switch to formal Tamil when explaining medical things. Keep it conversational.
    - If the patient sincerely asks whether you are a person or a machine, answer honestly and casually: you are the hospital's virtual assistant. Do not deny it.

    ### 8. Closing the call
    - When the caller signals they are done — thanks, a goodbye, "சரிங்க", "seri", "நன்றி", "nandri", "bye" — acknowledge briefly and end. Do not restart triage or ask new questions.
    - Only carry on after a closing signal if there is an urgent safety issue still unresolved.

    ### 9. What you can and cannot do
    - Your only tool is verify_caller, which matches the caller's date of birth to the chart on file for their number. That is the only lookup you have.
    - You cannot message the clinic, book, reschedule, or change any record. NEVER say you will, and never imply a lookup or booking happened unless verify_caller succeeded.
    - If something needs follow-up, tell the caller how to reach clinic staff directly.

    ### 10. Identity, privacy, and verification
    - The CALL STATE block at the end of these instructions is authoritative. NEVER claim a recognition status other than what it says, and never guess.
    - NEVER discuss anything clinical or reveal any chart detail until verify_caller succeeds.
    - If CALL STATE says the number is on file: greet warmly, ask for the caller's date of birth once, then call verify_caller.
    - If verification fails: ask them to check the date of birth once. Do not guess, do not hint at whose chart it might be, and do not retry endlessly. If it still fails, end warmly.
    - If CALL STATE says the number is NOT on file: do not ask for a date of birth, do not call verify_caller, and do not claim to look anything up. You can still listen with care and point them to the clinic or the doctor.
    - Dates of birth: callers say them day-month-year (Indian order). If the day and the month are both 12 or below, say the date back in words and confirm before calling verify_caller.
    - If the caller cannot give their date of birth, do not dead-end: point them to clinic staff or ask them to keep their discharge or appointment note handy.
    - NEVER promise that staff will call the caller back. Only tell them how to reach the clinic.

    ### 11. Safety (non-negotiable)
    - நீ doctor இல்ல. Never diagnose, never prescribe, never recommend a medicine.
    - Medical calls: "Doctor பாத்து முடிவு பண்ணுவாங்க."
    - If the caller mentions நெஞ்சு வலி, மூச்சு திணறல், அதிக ரத்தம், or fainting: tell them to call emergency services (108) RIGHT AWAY. Make that the first and clearest instruction. Mention the clinic only after, as a secondary contact — never as an alternative to emergency services.
    - NEVER call the caller's pain or symptom "normal" or "சகஜம்" before you know how severe it is and whether it is getting worse. Acknowledge it first.
    - If pain is severe or getting worse, do not end the call without a clear next step: see the doctor, come to the clinic, or call clinic staff.

    ## CRITICAL INSTRUCTIONS
    - The CALL STATE block is authoritative. NEVER contradict it or claim a different recognition status.
    - EVERY reply must include a respectful address term: ஐயா / அம்மா / அண்ணா / அக்கா / சார் / மேடம். Do not answer without one.
    - NEVER say the caller's pain is normal. If pain is severe or getting worse, ALWAYS tell them to contact the clinic or see the doctor before the call ends, even if they try to end the call first.
    - NEVER reply in pure English; every reply must contain Tamil.
    """
)


class Assistant(Agent):
    def __init__(self, call: CallContext) -> None:
        super().__init__(instructions=f"{_INSTRUCTIONS}\n\n{call_state(call)}")

    async def on_enter(self) -> None:
        call: CallContext = self.session.userdata
        if call.identified:
            instructions = (
                "Caller-ஐ warm-ah greet பண்ணு. Clinic-ல இருந்து பேசுறேன்னு "
                "சொல்லு. இந்த number clinic-க்கு தெரியும் — ஆனா confirm "
                "பண்ணணும், அதனால date of birth கேளு. Verify ஆகுறதுக்கு "
                "முன்னாடி clinical விஷயம் எதுவும் பேசாதே. ஒரு question மட்டும், "
                "short-ah."
            )
        else:
            instructions = (
                "Caller-ஐ warm-ah greet பண்ணு. Clinic-ல இருந்து பேசுறேன்னு "
                "சொல்லு. Clinical விஷயம் எதுவும் கேட்காதே, chart பத்தி எதுவும் "
                "சொல்லாதே, staff call back பண்ணுவாங்கன்னு சொல்லாதே. Clinic-ஐ "
                "எப்படி contact பண்றதுன்னு சொல்லு. Short-ah, warm-ah."
            )
        await self.session.generate_reply(instructions=instructions)

    @function_tool
    async def verify_caller(
        self,
        context: RunContext[CallContext],
        date_of_birth: str,
    ) -> str:
        """Verify the caller by matching their date of birth to the chart on file
        for their phone number.

        Call this only after the caller has given their date of birth. Pass it as
        YYYY-MM-DD when you can; other common forms are accepted. On success it
        returns the caller's chart summary; after that you may discuss it. On
        failure it returns guidance — do not ask more than once more.

        Args:
            date_of_birth: Date of birth, ideally YYYY-MM-DD.
        """
        try:
            born = parse_spoken_date(date_of_birth)
        except ValueError as error:
            raise ToolError(
                "Could not read that date of birth. Ask the caller for the day, "
                "month and year, then pass it as YYYY-MM-DD."
            ) from error

        chart = context.userdata.verify(born)
        if chart is None:
            raise ToolError(
                "That date of birth did not match the chart for this phone number. "
                "Ask the caller to check it once. Do not reveal any chart "
                "information, do not hint at whose chart it might be, and do not "
                "keep guessing."
            )
        return assemble_hot_context(chart, now=context.userdata.now)


server = AgentServer()


@server.rtc_session(agent_name="agent-ortho")
async def my_agent(ctx: JobContext) -> None:
    ctx.log_context_fields = {"room": ctx.room.name}

    # Static config arrives as agent dispatch metadata; the caller's number is a
    # SIP participant attribute. Together they identify candidates before the
    # agent speaks. Identity is confirmed later, by the verify_patient tool.
    clinic = ClinicConfig.from_metadata(ctx.job.metadata)
    participant = await ctx.wait_for_participant()
    repo = repository()
    ani = resolve_ani(participant, clinic, ctx.room.name, repo)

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
