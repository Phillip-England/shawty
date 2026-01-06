"""Initialize a movie project with example scenes."""

import json
import subprocess
from pathlib import Path


def run_quiet(cmd: list[str]) -> None:
    """Run command quietly, only show errors."""
    result = subprocess.run(
        cmd,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    if result.returncode != 0:
        print(f"Error: {result.stderr}")
        raise subprocess.CalledProcessError(result.returncode, cmd)


def run_init(directory: str = "example_movie") -> None:
    """Initialize a movie project with example scenes."""
    root = Path(directory).resolve()
    (root / "img").mkdir(parents=True, exist_ok=True)
    (root / "audio").mkdir(parents=True, exist_ok=True)

    print(f"Creating example project: {root}")

    # Generate colored images
    print("  Creating images...", end=" ", flush=True)
    colors = ["red", "green", "blue"]
    for i, c in enumerate(colors, start=1):
        out_img = root / "img" / f"img{i}.jpeg"
        run_quiet([
            "ffmpeg", "-y",
            "-f", "lavfi",
            "-i", f"color=c={c}:s=1280x720:d=1",
            "-frames:v", "1",
            str(out_img)
        ])
    print("done")

    # Generate test audio
    print("  Creating audio...", end=" ", flush=True)
    out_audio = root / "audio" / "intro.mp3"
    run_quiet([
        "ffmpeg", "-y",
        "-f", "lavfi",
        "-i", "sine=frequency=440:duration=3",
        "-c:a", "libmp3lame",
        "-b:a", "192k",
        str(out_audio)
    ])
    print("done")

    # Create script.json with good example
    script_data = {
        "format": "full",  # "full" = 1920x1080, "short" = 1080x1920
        "subtitles": {
            "burn": True,
            "position": "center",
            "size": 32
        },
        "scenes": [
            {
                "text": "Welcome to Shawty!",
                "images": ["img/img1.jpeg"]
            },
            {
                "text": "Each scene can have text spoken by TTS.",
                "images": ["img/img2.jpeg", "img/img3.jpeg"]
            },
            {
                "text": "Images cycle evenly during the audio.",
                "images": ["img/img1.jpeg", "img/img2.jpeg", "img/img3.jpeg"]
            },
            {
                "audio": "audio/intro.mp3",
                "images": ["img/img3.jpeg"]
            }
        ]
    }

    script = root / "script.json"
    script.write_text(json.dumps(script_data, indent=2), encoding="utf-8")

    print(f"\nCreated: {root}")
    print(f"\nscript.json format:")
    print('  "format": "full" or "short"')
    print('  "subtitles": {"burn": true, "position": "center", "size": 32}')
    print('  "scenes": [{"text": "...", "images": [...]}]')
    print('  For audio files: {"audio": "path/to/file.mp3", "images": [...]}')
    print(f"\nGenerate movie:")
    print(f"  shawty movie {directory} output.mp4")


if __name__ == "__main__":
    import sys
    directory = sys.argv[1] if len(sys.argv) > 1 else "example_movie"
    run_init(directory)
