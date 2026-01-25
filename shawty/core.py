"""Core movie processing logic for shawty."""

import asyncio
import json
import subprocess
import tempfile
from pathlib import Path

import edge_tts

DEFAULT_VOICE = "en-US-ChristopherNeural"
DEFAULT_WIDTH = 1080
DEFAULT_HEIGHT = 1920
SETTINGS_FILE = ".shawty.json"

IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".gif", ".bmp", ".webp"}
AUDIO_EXTENSIONS = {".mp3", ".wav", ".m4a", ".aac", ".ogg"}


def get_default_settings() -> dict:
    """Return default movie settings."""
    return {
        "version": 1,
        "background_volume": 0.3,
        "voice": DEFAULT_VOICE,
        "width": DEFAULT_WIDTH,
        "height": DEFAULT_HEIGHT,
    }


def get_movie_settings(movie_path: Path) -> dict:
    """Load settings from .shawty.json or return defaults."""
    settings_file = movie_path / SETTINGS_FILE
    defaults = get_default_settings()

    if settings_file.exists():
        try:
            with open(settings_file) as f:
                saved = json.load(f)
                return {**defaults, **saved}
        except (json.JSONDecodeError, IOError):
            pass

    return defaults


def save_movie_settings(movie_path: Path, settings: dict) -> None:
    """Save settings to .shawty.json."""
    settings_file = movie_path / SETTINGS_FILE
    settings["version"] = 1
    with open(settings_file, "w") as f:
        json.dump(settings, f, indent=2)


async def generate_audio_async(text: str, output_path: str, voice: str = DEFAULT_VOICE) -> None:
    """Generate audio from text using edge-tts."""
    communicate = edge_tts.Communicate(text, voice)
    await communicate.save(output_path)


def generate_audio(text: str, output_path: str, voice: str = DEFAULT_VOICE) -> None:
    """Sync wrapper for audio generation."""
    asyncio.run(generate_audio_async(text, output_path, voice))


def get_audio_duration(audio_path: str) -> float:
    """Get duration of audio file in seconds using ffprobe."""
    result = subprocess.run(
        [
            "ffprobe",
            "-v", "error",
            "-show_entries", "format=duration",
            "-of", "default=noprint_wrappers=1:nokey=1",
            audio_path,
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    return float(result.stdout.strip())


def find_background_audio(directory: Path) -> Path | None:
    """Find background audio file in directory."""
    for ext in AUDIO_EXTENSIONS:
        for pattern in [f"background{ext}", f"Background{ext}", f"BACKGROUND{ext}"]:
            audio_file = directory / pattern
            if audio_file.exists():
                return audio_file
    return None


def get_scene_directories(directory: Path) -> list[Path]:
    """Get scene directories sorted numerically."""
    scenes = []
    for item in directory.iterdir():
        if item.is_dir() and item.name.isdigit():
            scenes.append(item)
    return sorted(scenes, key=lambda x: int(x.name))


def get_images_in_scene(scene_dir: Path) -> list[Path]:
    """Get all images in a scene directory, sorted by name."""
    images = []
    for item in scene_dir.iterdir():
        if item.is_file() and item.suffix.lower() in IMAGE_EXTENSIONS:
            images.append(item)
    return sorted(images, key=lambda x: x.name)


def create_scene_video(
    images: list[Path],
    audio_path: str,
    output_path: str,
    audio_duration: float,
    width: int,
    height: int,
) -> None:
    """Create a video from images with audio using ffmpeg."""
    if not images:
        raise ValueError("No images provided for scene")

    duration_per_image = audio_duration / len(images)

    with tempfile.NamedTemporaryFile(mode="w", suffix=".txt", delete=False) as f:
        for img in images:
            f.write(f"file '{img.absolute()}'\n")
            f.write(f"duration {duration_per_image}\n")
        # Add last image again (ffmpeg concat demuxer quirk)
        f.write(f"file '{images[-1].absolute()}'\n")
        concat_file = f.name

    video_filter = (
        f"fps=25,scale={width}:{height}:force_original_aspect_ratio=increase,"
        f"crop={width}:{height},setsar=1"
    )

    try:
        subprocess.run(
            [
                "ffmpeg",
                "-y",
                "-f", "concat",
                "-safe", "0",
                "-i", concat_file,
                "-i", audio_path,
                "-vf", video_filter,
                "-c:v", "libx264",
                "-pix_fmt", "yuv420p",
                "-c:a", "aac",
                "-shortest",
                output_path,
            ],
            check=True,
            capture_output=True,
            text=True,
        )
    except subprocess.CalledProcessError as exc:
        stderr = exc.stderr.strip() if exc.stderr else "No ffmpeg stderr captured."
        raise RuntimeError(f"ffmpeg failed creating scene video:\n{stderr}") from exc

    Path(concat_file).unlink()


def concatenate_videos(video_paths: list[str], output_path: str) -> None:
    """Concatenate multiple videos into one."""
    with tempfile.NamedTemporaryFile(mode="w", suffix=".txt", delete=False) as f:
        for video in video_paths:
            f.write(f"file '{video}'\n")
        concat_file = f.name

    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-f", "concat",
            "-safe", "0",
            "-i", concat_file,
            "-c", "copy",
            output_path,
        ],
        check=True,
        capture_output=True,
    )

    Path(concat_file).unlink()


def add_background_music(
    video_path: str,
    audio_path: str,
    output_path: str,
    background_volume: float,
) -> None:
    """Add background music to video, mixing with existing audio."""
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-i", video_path,
            "-stream_loop", "-1",
            "-i", audio_path,
            "-filter_complex",
            (
                "[0:a]volume=1.0[voice];"
                f"[1:a]volume={background_volume}[music];"
                "[voice][music]amix=inputs=2:duration=first:dropout_transition=2[out]"
            ),
            "-map", "0:v",
            "-map", "[out]",
            "-c:v", "copy",
            "-c:a", "aac",
            "-shortest",
            output_path,
        ],
        check=True,
        capture_output=True,
    )
