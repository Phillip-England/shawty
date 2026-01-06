"""Generate a movie from a script with scenes, images, and audio/TTS."""

import argparse
import asyncio
import json
import shutil
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

import edge_tts


@dataclass
class Scene:
    """A single scene with audio/text and images."""
    index: int
    content: str  # Text to speak OR path to audio file
    is_tts: bool
    images: list[Path]
    voice: Optional[str] = None
    speed: str = "+0%"


@dataclass
class SubtitleConfig:
    """Subtitle configuration."""
    burn: bool = False
    position: str = "center"  # bottom, top, center
    size: int = 24


@dataclass
class ProjectConfig:
    """Project configuration parsed from script.json."""
    scenes: list[Scene]
    width: int = 1920
    height: int = 1080
    bg_music: Optional[Path] = None
    bg_volume: float = 0.1
    subs: SubtitleConfig = field(default_factory=SubtitleConfig)


def run_cmd(cmd: list[str], check: bool = True) -> subprocess.CompletedProcess:
    """Run a command, suppressing output unless there's an error."""
    result = subprocess.run(
        cmd,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    if check and result.returncode != 0:
        print(f"\nCommand failed: {' '.join(cmd[:5])}...")
        print(result.stderr)
        raise subprocess.CalledProcessError(result.returncode, cmd)
    return result


def get_duration(path: Path) -> float:
    """Get duration of an audio/video file in seconds."""
    result = run_cmd([
        "ffprobe", "-v", "error",
        "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1",
        str(path)
    ])
    return float(result.stdout.strip())


def parse_script(script_path: Path, movie_dir: Path, default_voice: str) -> ProjectConfig:
    """Parse script.json into ProjectConfig."""
    data = json.loads(script_path.read_text(encoding="utf-8"))

    # Handle both list and object formats
    if isinstance(data, list):
        scene_list = data
        config_data = {}
    else:
        scene_list = data.get("scenes", [])
        config_data = data

    # Parse format (short = vertical, full = horizontal)
    fmt = config_data.get("format", "full").lower()
    if fmt == "short":
        width, height = 1080, 1920
    else:
        width, height = 1920, 1080

    # Parse background music
    bg_music = None
    if "background_track" in config_data:
        bg_music = (movie_dir / config_data["background_track"]).resolve()
        if not bg_music.exists():
            raise FileNotFoundError(f"Background music not found: {bg_music}")
    bg_volume = config_data.get("background_volume", 0.1)

    # Parse subtitles
    subs = SubtitleConfig()
    if "subtitles" in config_data:
        s = config_data["subtitles"]
        subs.burn = s.get("burn", False)
        subs.position = s.get("position", "center")
        subs.size = s.get("size", 24)

    # Parse scenes
    scenes: list[Scene] = []
    for i, item in enumerate(scene_list):
        # Determine if TTS or audio file
        if "text" in item:
            content = item["text"]
            is_tts = True
        elif "audio" in item:
            content = item["audio"]
            is_tts = False
        else:
            raise ValueError(f"Scene {i} must have 'text' or 'audio' field")

        # Parse images
        img_raw = item.get("images", [])
        if isinstance(img_raw, str):
            img_raw = [img_raw]

        images: list[Path] = []
        for img in img_raw:
            p = (movie_dir / img).resolve()
            if not p.exists():
                raise FileNotFoundError(f"Image not found: {p}")
            images.append(p)

        if not images:
            raise ValueError(f"Scene {i} has no images")

        voice = item.get("voice", default_voice)
        speed = item.get("speed", "+0%")

        scenes.append(Scene(i, content, is_tts, images, voice, speed))

    return ProjectConfig(scenes, width, height, bg_music, bg_volume, subs)


async def generate_tts(text: str, output: Path, voice: str, speed: str) -> None:
    """Generate TTS audio using edge-tts."""
    tts = edge_tts.Communicate(text=text, voice=voice, rate=speed)
    await tts.save(str(output))


def build_scene_video(
    images: list[Path],
    audio: Path,
    output: Path,
    width: int,
    height: int,
) -> None:
    """Build a video segment for a scene with cycling images and audio."""
    duration = get_duration(audio)
    per_image = duration / len(images)

    # Build inputs and filter
    inputs = []
    filter_parts = []

    for i, img in enumerate(images):
        inputs.extend(["-loop", "1", "-t", str(per_image), "-i", str(img)])
        filter_parts.append(
            f"[{i}:v]scale={width}:{height}:force_original_aspect_ratio=decrease,"
            f"pad={width}:{height}:(ow-iw)/2:(oh-ih)/2,setsar=1[v{i}]"
        )

    # Add audio input
    audio_idx = len(images)
    inputs.extend(["-i", str(audio)])

    # Concat video streams
    concat_inputs = "".join(f"[v{i}]" for i in range(len(images)))
    filter_parts.append(f"{concat_inputs}concat=n={len(images)}:v=1:a=0[outv]")

    filter_complex = ";".join(filter_parts)

    cmd = [
        "ffmpeg", "-y",
        *inputs,
        "-filter_complex", filter_complex,
        "-map", "[outv]",
        "-map", f"{audio_idx}:a",
        "-c:v", "libx264", "-preset", "fast", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "192k",
        "-shortest",
        str(output)
    ]
    run_cmd(cmd)


def concatenate_videos(segments: list[Path], output: Path) -> None:
    """Concatenate video segments using filter_complex (re-encodes to fix timestamps)."""
    if len(segments) == 1:
        shutil.copy(segments[0], output)
        return

    # Build inputs and filter
    inputs = []
    filter_parts = []

    for i, seg in enumerate(segments):
        inputs.extend(["-i", str(seg)])
        filter_parts.append(f"[{i}:v][{i}:a]")

    concat_filter = "".join(filter_parts) + f"concat=n={len(segments)}:v=1:a=1[outv][outa]"

    cmd = [
        "ffmpeg", "-y",
        *inputs,
        "-filter_complex", concat_filter,
        "-map", "[outv]",
        "-map", "[outa]",
        "-c:v", "libx264", "-preset", "fast", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "192k",
        str(output)
    ]
    run_cmd(cmd)


def format_srt_time(seconds: float) -> str:
    """Format seconds as SRT timestamp (HH:MM:SS,mmm)."""
    hours = int(seconds // 3600)
    minutes = int((seconds % 3600) // 60)
    secs = int(seconds % 60)
    millis = int((seconds % 1) * 1000)
    return f"{hours:02}:{minutes:02}:{secs:02},{millis:03}"


def create_srt(subtitles: list[dict], output: Path) -> None:
    """Create an SRT subtitle file."""
    with output.open("w", encoding="utf-8") as f:
        for i, sub in enumerate(subtitles, 1):
            f.write(f"{i}\n")
            f.write(f"{format_srt_time(sub['start'])} --> {format_srt_time(sub['end'])}\n")
            f.write(f"{sub['text']}\n\n")


def escape_ffmpeg_path(path: Path) -> str:
    """Escape a path for use in ffmpeg filter strings."""
    s = str(path.resolve()).replace("\\", "/")
    s = s.replace(":", "\\:")
    s = s.replace("'", "'\\''")
    return s


def burn_subtitles(video: Path, srt: Path, output: Path, config: SubtitleConfig) -> None:
    """Burn subtitles into video."""
    align_map = {"bottom": 2, "center": 5, "top": 8}
    alignment = align_map.get(config.position, 5)

    style = (
        f"Alignment={alignment},"
        f"FontSize={config.size},"
        f"MarginV=40,MarginL=20,MarginR=20,"
        f"Outline=2,Shadow=1"
    )

    srt_escaped = escape_ffmpeg_path(srt)

    cmd = [
        "ffmpeg", "-y",
        "-i", str(video),
        "-vf", f"subtitles='{srt_escaped}':force_style='{style}'",
        "-c:a", "copy",
        "-c:v", "libx264", "-preset", "fast",
        str(output)
    ]
    run_cmd(cmd)


def mix_background_audio(video: Path, audio: Path, volume: float, output: Path) -> None:
    """Mix background audio into video."""
    filter_complex = (
        f"[1:a]volume={volume}[bg];"
        f"[0:a][bg]amix=inputs=2:duration=first:normalize=0[outa]"
    )

    cmd = [
        "ffmpeg", "-y",
        "-i", str(video),
        "-stream_loop", "-1",
        "-i", str(audio),
        "-filter_complex", filter_complex,
        "-map", "0:v",
        "-map", "[outa]",
        "-c:v", "copy",
        "-c:a", "aac", "-b:a", "192k",
        "-shortest",
        str(output)
    ]
    run_cmd(cmd)


def run_movie(
    movie_dir: str,
    output: str,
    script: str = "script.json",
    voice: str = "en-US-JennyNeural",
) -> None:
    """Generate a movie from a script directory."""
    movie_path = Path(movie_dir).resolve()
    script_path = movie_path / script
    build_dir = movie_path / ".build"
    build_dir.mkdir(exist_ok=True)
    output_path = Path(output).resolve()

    if not script_path.exists():
        raise FileNotFoundError(f"Script not found: {script_path}")

    print(f"Processing: {movie_path.name}")

    # Parse script
    config = parse_script(script_path, movie_path, voice)
    fmt = "SHORT (1080x1920)" if config.width == 1080 else "FULL (1920x1080)"
    print(f"Format: {fmt}")
    print(f"Scenes: {len(config.scenes)}")

    # Process each scene
    segments: list[Path] = []
    subtitles: list[dict] = []
    current_time = 0.0

    for scene in config.scenes:
        idx = scene.index
        sys.stdout.write(f"  Scene {idx + 1}/{len(config.scenes)}...")
        sys.stdout.flush()

        # Generate or convert audio
        audio_path = build_dir / f"scene_{idx:03d}.mp3"
        if scene.is_tts:
            asyncio.run(generate_tts(scene.content, audio_path, scene.voice, scene.speed))
        else:
            src_audio = (movie_path / scene.content).resolve()
            if not src_audio.exists():
                raise FileNotFoundError(f"Audio not found: {src_audio}")
            run_cmd([
                "ffmpeg", "-y", "-i", str(src_audio),
                "-c:a", "libmp3lame", "-b:a", "192k",
                str(audio_path)
            ])

        # Build scene video
        segment_path = build_dir / f"scene_{idx:03d}.mp4"
        build_scene_video(
            scene.images,
            audio_path,
            segment_path,
            config.width,
            config.height,
        )
        segments.append(segment_path)

        # Track subtitle timing
        duration = get_duration(audio_path)
        text = scene.content if scene.is_tts else ""
        subtitles.append({
            "start": current_time,
            "end": current_time + duration,
            "text": text,
        })
        current_time += duration

        print(" done")

    # Concatenate all segments
    sys.stdout.write("Concatenating...")
    sys.stdout.flush()
    concat_path = build_dir / "concatenated.mp4"
    concatenate_videos(segments, concat_path)
    print(" done")

    # Generate subtitles
    srt_path = build_dir / "subtitles.srt"
    create_srt(subtitles, srt_path)

    current_video = concat_path

    # Burn subtitles if requested
    if config.subs.burn:
        sys.stdout.write("Burning subtitles...")
        sys.stdout.flush()
        burnt_path = build_dir / "with_subs.mp4"
        burn_subtitles(current_video, srt_path, burnt_path, config.subs)
        current_video = burnt_path
        print(" done")

    # Mix background audio if present
    if config.bg_music:
        sys.stdout.write("Mixing background audio...")
        sys.stdout.flush()
        mixed_path = build_dir / "with_bg.mp4"
        mix_background_audio(current_video, config.bg_music, config.bg_volume, mixed_path)
        current_video = mixed_path
        print(" done")

    # Copy final output
    shutil.copy(current_video, output_path)

    # Copy subtitles if not burned
    if not config.subs.burn:
        srt_output = output_path.with_suffix(".srt")
        shutil.copy(srt_path, srt_output)
        print(f"\nDone!")
        print(f"  Video: {output_path}")
        print(f"  Subtitles: {srt_output}")
    else:
        print(f"\nDone!")
        print(f"  Video: {output_path}")
        print("  Subtitles: burned into video")


def main():
    """CLI entry point."""
    ap = argparse.ArgumentParser(description="Generate a movie from a script")
    ap.add_argument("movie_dir", help="Directory containing script.json and assets")
    ap.add_argument("output", help="Output MP4 file path")
    ap.add_argument("--script", default="script.json", help="Script filename")
    ap.add_argument("--voice", default="en-US-JennyNeural", help="Default TTS voice")
    args = ap.parse_args()

    run_movie(args.movie_dir, args.output, args.script, args.voice)


if __name__ == "__main__":
    main()
