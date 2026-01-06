"""Generate audio from text using edge-tts."""

import asyncio
from pathlib import Path

import edge_tts


async def _generate_audio(text: str, output: str, voice: str) -> None:
    """Generate audio from text and save to output file."""
    if not text.strip():
        raise ValueError("Input text is empty")

    tts = edge_tts.Communicate(text=text, voice=voice)
    await tts.save(output)
    print(f"Saved speech to {output}")


def run_audio(text: str, output: str, voice: str = "en-US-JennyNeural") -> None:
    """Generate audio from text.

    Args:
        text: Text to convert to speech
        output: Output MP3 file path
        voice: TTS voice to use
    """
    output_path = Path(output)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    asyncio.run(_generate_audio(text, str(output_path), voice))


if __name__ == "__main__":
    import sys
    if len(sys.argv) < 3:
        print("Usage: python -m cmd.audio <text> <output.mp3> [voice]")
        sys.exit(1)

    text = sys.argv[1]
    output = sys.argv[2]
    voice = sys.argv[3] if len(sys.argv) > 3 else "en-US-JennyNeural"
    run_audio(text, output, voice)
