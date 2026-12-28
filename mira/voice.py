"""Gemini Live voice mode. It uses the same tools and safety as text mode."""

import asyncio
import logging

from . import config

log = logging.getLogger(__name__)

INPUT_SAMPLE_RATE = 16000    # microphone: samples per second
OUTPUT_SAMPLE_RATE = 24000   # Gemini's voice: samples per second
CHANNELS = 1
INPUT_BLOCK_SIZE = 1600      # 100 ms of microphone audio


def build_live_config(registry, system_prompt):
    """Settings for the live session: voice, transcripts, tools, instructions."""
    return {
        "response_modalities": ["AUDIO"],
        "speech_config": {
            "voice_config": {"prebuilt_voice_config": {"voice_name": config.VOICE_NAME}}
        },
        "input_audio_transcription": {},
        "output_audio_transcription": {},
        "tools": [
            {"function_declarations": [item["function"] for item in registry.schema()]}
        ],
        "system_instruction": system_prompt,
    }


def _drain(queue):
    while not queue.empty():
        try:
            queue.get_nowait()
        except asyncio.QueueEmpty:
            break


async def run_voice(registry, system_prompt, confirm):
    # Imported here so text mode and the tests never need these libraries.
    import sounddevice as sd
    from google import genai
    from google.genai import types

    client = genai.Client(api_key=config.get_key("GEMINI_API_KEY"))
    live_config = build_live_config(registry, system_prompt)

    print("Starting Mira voice mode...")

    async with client.aio.live.connect(
        model=config.LIVE_MODEL, config=live_config
    ) as session:

        microphone_queue = asyncio.Queue()
        speaker_queue = asyncio.Queue()

        microphone_stream = sd.RawInputStream(
            samplerate=INPUT_SAMPLE_RATE,
            blocksize=INPUT_BLOCK_SIZE,
            channels=CHANNELS,
            dtype="int16",
        )
        speaker_stream = sd.RawOutputStream(
            samplerate=OUTPUT_SAMPLE_RATE,
            channels=CHANNELS,
            dtype="int16",
            blocksize=0,
        )

        microphone_stream.start()
        speaker_stream.start()
        print("Mira voice mode started. Speak now (Ctrl+C to stop).")

        async def microphone():
            while True:
                try:
                    audio, overflowed = await asyncio.to_thread(
                        microphone_stream.read, INPUT_BLOCK_SIZE
                    )
                    if overflowed:
                        log.warning("microphone overflow")
                    await microphone_queue.put(bytes(audio))
                except asyncio.CancelledError:
                    break
                except Exception as error:
                    log.warning("microphone error: %s", error)
                    await asyncio.sleep(0.1)

        async def send_audio():
            while True:
                try:
                    audio = await microphone_queue.get()
                    await session.send_realtime_input(
                        audio=types.Blob(data=audio, mime_type="audio/pcm;rate=16000")
                    )
                except asyncio.CancelledError:
                    break
                except Exception as error:
                    log.warning("send audio error: %s", error)
                    await asyncio.sleep(0.1)

        async def handle_tool_calls(tool_call):
            responses = []

            for call in tool_call.function_calls:
                print(f"[Mira is using: {call.name}]")

                # registry.run never raises, and it asks for approval on risky
                # tools. It runs in a thread so audio keeps flowing meanwhile.
                result = await asyncio.to_thread(
                    registry.run, call.name, dict(call.args or {}), confirm
                )

                responses.append(
                    types.FunctionResponse(
                        id=call.id, name=call.name, response={"result": result}
                    )
                )

            await session.send_tool_response(function_responses=responses)

        async def receive_response():
            while True:
                try:
                    async for response in session.receive():
                        if response.tool_call:
                            await handle_tool_calls(response.tool_call)
                            continue

                        content = response.server_content

                        if content is None:
                            continue

                        # The user spoke over Mira: throw away audio not yet played.
                        if getattr(content, "interrupted", False):
                            _drain(speaker_queue)

                        if content.input_transcription and content.input_transcription.text:
                            print(f"YOU: {content.input_transcription.text}")

                        if content.output_transcription and content.output_transcription.text:
                            print(f"MIRA: {content.output_transcription.text}")

                        if content.model_turn:
                            for part in content.model_turn.parts:
                                data = part.inline_data.data if part.inline_data else None
                                if data and len(data) >= 100:
                                    await speaker_queue.put(data)

                except asyncio.CancelledError:
                    break
                except Exception as error:
                    log.warning("receive error: %s", error)
                    await asyncio.sleep(0.5)

        async def speaker():
            while True:
                try:
                    data = await speaker_queue.get()
                    await asyncio.to_thread(speaker_stream.write, data)
                except asyncio.CancelledError:
                    break
                except Exception as error:
                    log.warning("speaker error: %s", error)
                    await asyncio.sleep(0.1)

        tasks = [
            asyncio.create_task(microphone()),
            asyncio.create_task(send_audio()),
            asyncio.create_task(receive_response()),
            asyncio.create_task(speaker()),
        ]

        try:
            await asyncio.gather(*tasks)
        finally:
            for task in tasks:
                task.cancel()

            await asyncio.gather(*tasks, return_exceptions=True)

            for stream in (microphone_stream, speaker_stream):
                try:
                    stream.stop()
                    stream.close()
                except Exception:
                    pass

            print("Mira voice mode stopped.")
