"""CLI commands for shawty."""

import shutil
import subprocess
import sys
import tempfile
import webbrowser
from pathlib import Path

import typer


def check_ffmpeg() -> None:
    """Check if ffmpeg is installed and provide installation instructions if not."""
    if shutil.which("ffmpeg") is None or shutil.which("ffprobe") is None:
        typer.echo("Error: ffmpeg is not installed or not in PATH.", err=True)
        typer.echo("", err=True)
        typer.echo("Please install ffmpeg:", err=True)
        typer.echo("", err=True)

        # Detect OS and provide specific instructions
        if sys.platform == "darwin":
            typer.echo("  macOS (Homebrew):", err=True)
            typer.echo("    brew install ffmpeg", err=True)
        elif sys.platform == "linux":
            typer.echo("  Ubuntu/Debian:", err=True)
            typer.echo("    sudo apt install ffmpeg", err=True)
            typer.echo("", err=True)
            typer.echo("  Fedora:", err=True)
            typer.echo("    sudo dnf install ffmpeg", err=True)
            typer.echo("", err=True)
            typer.echo("  Arch:", err=True)
            typer.echo("    sudo pacman -S ffmpeg", err=True)
        else:
            typer.echo("  Download from: https://ffmpeg.org/download.html", err=True)

        typer.echo("", err=True)
        raise typer.Exit(1)

from shawty.core import (
    DEFAULT_HEIGHT,
    DEFAULT_SUBTITLE_POSITION,
    DEFAULT_VOICE,
    DEFAULT_WIDTH,
    SUBTITLE_POSITIONS,
    add_background_music,
    add_background_music_with_ducking,
    concatenate_videos,
    create_scene_video_from_items,
    find_background_audio,
    generate_audio,
    get_audio_duration,
    get_scene_items,
    get_scene_directories,
)
from shawty.paths import ensure_movies_directory

app = typer.Typer(help="CLI tool to generate videos using edge-tts and ffmpeg")


@app.command()
def audio(
    text: str = typer.Argument(..., help="Text to convert to speech"),
    output: str = typer.Argument(..., help="Output audio file path"),
    voice: str = typer.Option(DEFAULT_VOICE, "--voice", "-v", help="Edge TTS voice to use"),
) -> None:
    """Generate audio from text using edge-tts."""
    check_ffmpeg()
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
    duck_db: float = typer.Option(12, "--duck-db", help="Background ducking (dB) for video audio"),
    default_frame_length: float = typer.Option(
        2.5,
        "--default-frame-length",
        help="Default image duration when no narration (seconds)",
    ),
    subtitles: str = typer.Option(
        DEFAULT_SUBTITLE_POSITION,
        "--subtitles",
        "-s",
        help="Subtitle position: none, bottom, middle, or top",
    ),
) -> None:
    """Generate a movie from a directory structure."""
    check_ffmpeg()
    if not input_dir.exists():
        typer.echo(f"Error: Input directory does not exist: {input_dir}", err=True)
        raise typer.Exit(1)

    if subtitles not in SUBTITLE_POSITIONS:
        typer.echo(f"Error: Invalid subtitle position '{subtitles}'. Use: {', '.join(sorted(SUBTITLE_POSITIONS))}", err=True)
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
        duck_intervals: list[tuple[float, float, float]] = []
        movie_time_offset = 0.0

        for i, scene_dir in enumerate(scenes):
            typer.echo(f"Processing scene {scene_dir.name}...")

            script_file = scene_dir / "script.txt"
            script_text = script_file.read_text().strip() if script_file.exists() else ""

            items = get_scene_items(scene_dir)
            if not items:
                typer.echo(f"Warning: No media in scene {scene_dir.name}, skipping", err=True)
                continue

            typer.echo(f"  - Found {len(items)} media items")

            audio_file = None
            if script_text:
                # Generate audio from script
                audio_file = str(temp_path / f"scene_{i}_audio.mp3")
                typer.echo("  - Generating audio from script...")
                generate_audio(script_text, audio_file, voice)

                # Get audio duration
                audio_duration = get_audio_duration(audio_file)
                typer.echo(f"  - Audio duration: {audio_duration:.2f}s")

            # Create scene video
            scene_video = str(temp_path / f"scene_{i}.mp4")
            typer.echo("  - Creating scene video...")
            scene_duration, scene_duck_intervals = create_scene_video_from_items(
                scene_dir,
                items,
                audio_file,
                scene_video,
                width,
                height,
                subtitle_text=script_text, subtitle_position=subtitles,
                default_duck_db=duck_db,
                default_frame_length=default_frame_length,
            )
            scene_videos.append(scene_video)
            for start, end, duck_db in scene_duck_intervals:
                duck_intervals.append(
                    (start + movie_time_offset, end + movie_time_offset, duck_db)
                )
            movie_time_offset += scene_duration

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
            if duck_intervals:
                add_background_music_with_ducking(
                    concat_video,
                    str(background_audio),
                    str(output),
                    bg_volume,
                    duck_intervals,
                )
            else:
                add_background_music(concat_video, str(background_audio), str(output), bg_volume)
        else:
            # Just copy the concatenated video to output
            subprocess.run(
                ["ffmpeg", "-y", "-i", concat_video, "-c", "copy", str(output)],
                check=True,
                capture_output=True,
            )

    typer.echo(f"Movie saved to: {output}")


@app.command()
def web(
    port: int = typer.Option(8765, "--port", "-p", help="Port to run web server on"),
    no_browser: bool = typer.Option(False, "--no-browser", "-n", help="Don't auto-open browser"),
    movies_dir: Path = typer.Option(None, "--movies-dir", "-d", help="Custom movies directory"),
) -> None:
    """Start the web UI for managing movies."""
    check_ffmpeg()
    from shawty.web.app import create_app

    directory = movies_dir if movies_dir else ensure_movies_directory()
    directory.mkdir(parents=True, exist_ok=True)

    typer.echo(f"Movies directory: {directory}")
    typer.echo(f"Starting web server at http://localhost:{port}")

    if not no_browser:
        webbrowser.open(f"http://localhost:{port}")

    flask_app = create_app(movies_directory=directory)
    flask_app.run(host="127.0.0.1", port=port, debug=False, threaded=True)
