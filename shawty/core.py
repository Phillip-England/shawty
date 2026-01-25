"""Core movie processing logic for shawty."""

import asyncio
import json
import subprocess
import tempfile
import uuid
from pathlib import Path

import edge_tts

DEFAULT_VOICE = "en-US-ChristopherNeural"
DEFAULT_WIDTH = 1080
DEFAULT_HEIGHT = 1920
DEFAULT_SUBTITLE_POSITION = "none"
SETTINGS_FILE = ".shawty.json"

IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".gif", ".bmp", ".webp"}
AUDIO_EXTENSIONS = {".mp3", ".wav", ".m4a", ".aac", ".ogg"}
SUBTITLE_POSITIONS = {"none", "bottom", "middle", "top"}


def get_default_settings() -> dict:
    """Return default movie settings."""
    return {
        "version": 1,
        "background_volume": 0.3,
        "voice": DEFAULT_VOICE,
        "width": DEFAULT_WIDTH,
        "height": DEFAULT_HEIGHT,
        "subtitle_position": DEFAULT_SUBTITLE_POSITION,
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


def renumber_scene_directories(scene_dirs_in_order: list[Path]) -> None:
    """Rename scene directories to 0..N-1 in the provided order."""
    if not scene_dirs_in_order:
        return

    parent = scene_dirs_in_order[0].parent
    temp_dirs = []

    for scene_dir in scene_dirs_in_order:
        temp_name = f".reorder_tmp_{uuid.uuid4().hex}"
        temp_path = parent / temp_name
        scene_dir.rename(temp_path)
        temp_dirs.append(temp_path)

    for index, temp_dir in enumerate(temp_dirs):
        temp_dir.rename(parent / str(index))


def normalize_scene_directories(movie_path: Path) -> None:
    """Normalize scene directories to contiguous numbering."""
    scenes = get_scene_directories(movie_path)
    renumber_scene_directories(scenes)


def reorder_scene_directories(movie_path: Path, ordered_numbers: list[int]) -> None:
    """Reorder scene directories by the provided numeric order."""
    scenes = {int(scene.name): scene for scene in get_scene_directories(movie_path)}
    if set(ordered_numbers) != set(scenes.keys()):
        raise ValueError("Scene order does not match existing scenes")

    ordered_dirs = [scenes[num] for num in ordered_numbers]
    renumber_scene_directories(ordered_dirs)


def get_images_in_scene(scene_dir: Path) -> list[Path]:
    """Get all images in a scene directory, sorted by name."""
    images = []
    for item in scene_dir.iterdir():
        if item.is_file() and item.suffix.lower() in IMAGE_EXTENSIONS:
            images.append(item)
    return sorted(images, key=lambda x: x.name)


def wrap_text(text: str, max_chars_per_line: int) -> str:
    """Wrap text to fit within max characters per line."""
    # Normalize whitespace
    text = " ".join(text.split())

    if len(text) <= max_chars_per_line:
        return text

    words = text.split()
    lines = []
    current_line = []
    current_length = 0

    for word in words:
        word_len = len(word)
        # +1 for space between words
        if current_length + word_len + (1 if current_line else 0) <= max_chars_per_line:
            current_line.append(word)
            current_length += word_len + (1 if len(current_line) > 1 else 0)
        else:
            if current_line:
                lines.append(" ".join(current_line))
            current_line = [word]
            current_length = word_len

    if current_line:
        lines.append(" ".join(current_line))

    return "\n".join(lines)


def escape_drawtext(text: str) -> str:
    """Escape special characters for ffmpeg drawtext filter."""
    # Escape backslashes first, then other special chars
    text = text.replace("\\", "\\\\")
    text = text.replace("'", "\\'")
    text = text.replace(":", "\\:")
    text = text.replace("%", "\\%")
    return text


def calculate_subtitle_params(
    text: str,
    position: str,
    width: int,
    height: int,
) -> dict | None:
    """Calculate subtitle parameters based on video dimensions.

    Returns dict with: wrapped_text, fontsize, y_pos, line_spacing
    or None if subtitles are disabled.
    """
    if position == "none" or not text.strip():
        return None

    # Calculate font size based on video WIDTH to ensure text fits horizontally
    # Use smaller percentage for portrait videos (width < height)
    aspect_ratio = width / height

    if aspect_ratio < 1:  # Portrait (e.g., 1080x1920 = 0.56)
        # Portrait: font is ~4% of width
        fontsize = max(20, int(width * 0.04))
        # Estimate chars per line: 85% of width / (fontsize * avg char width ratio)
        chars_per_line = int((width * 0.85) / (fontsize * 0.55))
    else:  # Landscape or square
        # Landscape: font is ~3.5% of height
        fontsize = max(24, int(height * 0.035))
        chars_per_line = int((width * 0.85) / (fontsize * 0.55))

    # Ensure reasonable bounds
    chars_per_line = max(20, min(chars_per_line, 60))

    # Wrap text to fit
    wrapped_text = wrap_text(text.strip(), chars_per_line)

    # Count lines for positioning
    num_lines = wrapped_text.count("\n") + 1
    line_spacing = int(fontsize * 0.3)
    line_height = fontsize + line_spacing
    total_text_height = num_lines * line_height

    # Calculate margins based on video dimensions
    margin_y = int(height * 0.05)  # 5% margin from edges

    # Calculate Y position based on setting
    if position == "top":
        y_pos = margin_y
    elif position == "middle":
        y_pos = int((height - total_text_height) / 2)
    else:  # bottom (default)
        y_pos = int(height - total_text_height - margin_y)

    return {
        "wrapped_text": wrapped_text,
        "fontsize": fontsize,
        "y_pos": y_pos,
        "line_spacing": line_spacing,
    }


def build_subtitle_filter_with_textfile(
    text: str,
    position: str,
    width: int,
    height: int,
) -> tuple[str, list[str]]:
    """Build ffmpeg drawtext filter for subtitles.

    Uses multiple drawtext filters (one per line) with black background boxes
    for reliable multi-line rendering.

    Returns (filter_string, list_of_temp_files_to_cleanup).
    """
    params = calculate_subtitle_params(text, position, width, height)
    if params is None:
        return "", []

    wrapped_text = params["wrapped_text"]
    fontsize = params["fontsize"]
    base_y = params["y_pos"]
    line_spacing = params["line_spacing"]
    line_height = fontsize + line_spacing

    # Split into lines and create a drawtext filter for each
    lines = wrapped_text.split("\n")
    filters = []
    box_padding = int(fontsize * 0.3)  # Padding around text in the box

    for i, line in enumerate(lines):
        if not line.strip():
            continue

        escaped_line = escape_drawtext(line)
        y_pos = base_y + (i * line_height)

        # Each line gets its own drawtext with a black background box
        drawtext = (
            f"drawtext=text='{escaped_line}'"
            f":fontsize={fontsize}"
            f":fontcolor=white"
            f":box=1"
            f":boxcolor=black@0.75"
            f":boxborderw={box_padding}"
            f":x=(w-text_w)/2"
            f":y={y_pos}"
        )
        filters.append(drawtext)

    if not filters:
        return "", []

    # Chain all drawtext filters together
    return ",".join(filters), []


# Keep this for backwards compatibility / simple cases
def build_subtitle_filter(
    text: str,
    position: str,
    width: int,
    height: int,
) -> str:
    """Build ffmpeg drawtext filter for subtitles (single line only)."""
    params = calculate_subtitle_params(text, position, width, height)
    if params is None:
        return ""

    # For single-line, just escape and use text parameter
    single_line = " ".join(params["wrapped_text"].split())
    escaped_text = escape_drawtext(single_line)
    box_padding = int(params["fontsize"] * 0.3)

    drawtext = (
        f"drawtext=text='{escaped_text}'"
        f":fontsize={params['fontsize']}"
        f":fontcolor=white"
        f":box=1"
        f":boxcolor=black@0.75"
        f":boxborderw={box_padding}"
        f":x=(w-text_w)/2"
        f":y={params['y_pos']}"
    )

    return drawtext


def create_scene_video(
    images: list[Path],
    audio_path: str,
    output_path: str,
    audio_duration: float,
    width: int,
    height: int,
    subtitle_text: str = "",
    subtitle_position: str = "none",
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

    # Build video filter chain
    video_filter = (
        f"fps=25,scale={width}:{height}:force_original_aspect_ratio=increase,"
        f"crop={width}:{height},setsar=1"
    )

    # Add subtitle filter if enabled (using multiple drawtext filters for multi-line)
    subtitle_filter, temp_files = build_subtitle_filter_with_textfile(
        subtitle_text, subtitle_position, width, height
    )
    if subtitle_filter:
        video_filter = f"{video_filter},{subtitle_filter}"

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
    finally:
        # Clean up temp files
        Path(concat_file).unlink(missing_ok=True)
        for temp_file in temp_files:
            Path(temp_file).unlink(missing_ok=True)


def concatenate_videos(video_paths: list[str], output_path: str) -> None:
    """Concatenate multiple videos into one.

    Re-encodes audio to prevent skipping/glitches at scene boundaries.
    Video is copied without re-encoding for speed.
    """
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
            "-c:v", "copy",      # Copy video (fast, no quality loss)
            "-c:a", "aac",       # Re-encode audio (fixes boundary glitches)
            "-b:a", "192k",      # Good audio quality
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
