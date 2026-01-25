import asyncio
import subprocess
import tempfile
from pathlib import Path

import edge_tts
import typer

app = typer.Typer(help="CLI tool to generate videos using edge-tts and ffmpeg")

DEFAULT_VOICE = "en-US-ChristopherNeural"
DEFAULT_WIDTH = 1080
DEFAULT_HEIGHT = 1920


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
    for ext in [".mp3", ".wav", ".m4a", ".aac", ".ogg"]:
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
    image_extensions = {".jpg", ".jpeg", ".png", ".gif", ".bmp", ".webp"}
    images = []
    for item in scene_dir.iterdir():
        if item.is_file() and item.suffix.lower() in image_extensions:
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


@app.command()
def audio(
    text: str = typer.Argument(..., help="Text to convert to speech"),
    output: str = typer.Argument(..., help="Output audio file path"),
    voice: str = typer.Option(DEFAULT_VOICE, "--voice", "-v", help="Edge TTS voice to use"),
) -> None:
    """Generate audio from text using edge-tts."""
    typer.echo(f"Generating audio: {output}")
    generate_audio(text, output, voice)
    typer.echo(f"Audio saved to: {output}")


@app.command()
def movie(
    input_dir: Path = typer.Argument(..., help="Input directory with scenes"),
    output: Path = typer.Argument(..., help="Output video file path"),
    voice: str = typer.Option(DEFAULT_VOICE, "--voice", "-v", help="Edge TTS voice to use"),
    bg_volume: float = typer.Option(0.3, "--bg-volume", help="Background music volume (0.0-1.0)"),
    width: int = typer.Option(DEFAULT_WIDTH, "--width", help="Output video width in pixels"),
    height: int = typer.Option(DEFAULT_HEIGHT, "--height", help="Output video height in pixels"),
) -> None:
    """Generate a movie from a directory structure."""
    if not input_dir.exists():
        typer.echo(f"Error: Input directory does not exist: {input_dir}", err=True)
        raise typer.Exit(1)

    scenes = get_scene_directories(input_dir)
    if not scenes:
        typer.echo("Error: No scene directories found (expected directories named 0, 1, 2, ...)", err=True)
        raise typer.Exit(1)

    typer.echo(f"Found {len(scenes)} scenes")

    background_audio = find_background_audio(input_dir)
    if background_audio:
        typer.echo(f"Found background audio: {background_audio.name}")

    with tempfile.TemporaryDirectory() as temp_dir:
        temp_path = Path(temp_dir)
        scene_videos: list[str] = []

        for i, scene_dir in enumerate(scenes):
            typer.echo(f"Processing scene {scene_dir.name}...")

            script_file = scene_dir / "script.txt"
            if not script_file.exists():
                typer.echo(f"Warning: No script.txt in scene {scene_dir.name}, skipping", err=True)
                continue

            script_text = script_file.read_text().strip()
            if not script_text:
                typer.echo(f"Warning: Empty script.txt in scene {scene_dir.name}, skipping", err=True)
                continue

            images = get_images_in_scene(scene_dir)
            if not images:
                typer.echo(f"Warning: No images in scene {scene_dir.name}, skipping", err=True)
                continue

            typer.echo(f"  - Found {len(images)} images")

            # Generate audio from script
            audio_file = str(temp_path / f"scene_{i}_audio.mp3")
            typer.echo(f"  - Generating audio from script...")
            generate_audio(script_text, audio_file, voice)

            # Get audio duration
            audio_duration = get_audio_duration(audio_file)
            typer.echo(f"  - Audio duration: {audio_duration:.2f}s")

            # Create scene video
            scene_video = str(temp_path / f"scene_{i}.mp4")
            typer.echo(f"  - Creating scene video...")
            create_scene_video(images, audio_file, scene_video, audio_duration, width, height)
            scene_videos.append(scene_video)

        if not scene_videos:
            typer.echo("Error: No valid scenes to process", err=True)
            raise typer.Exit(1)

        # Concatenate all scene videos
        typer.echo("Concatenating scenes...")
        if len(scene_videos) == 1:
            concat_video = scene_videos[0]
        else:
            concat_video = str(temp_path / "concat.mp4")
            concatenate_videos(scene_videos, concat_video)

        # Add background music if available
        if background_audio:
            typer.echo("Adding background music...")
            add_background_music(concat_video, str(background_audio), str(output), bg_volume)
        else:
            # Just copy the concatenated video to output
            subprocess.run(
                ["ffmpeg", "-y", "-i", concat_video, "-c", "copy", str(output)],
                check=True,
                capture_output=True,
            )

    typer.echo(f"Movie saved to: {output}")


if __name__ == "__main__":
    app()
