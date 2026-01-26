"""Movie generation logic for web UI with job tracking."""

import subprocess
import tempfile
import threading
import uuid
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from pathlib import Path

from shawty.core import (
    add_background_music,
    add_background_music_with_ducking,
    concatenate_videos,
    create_scene_video_from_items,
    extend_video_to_duration,
    find_background_audio,
    generate_audio,
    get_audio_duration,
    get_media_duration,
    get_movie_settings,
    get_scene_items,
    get_scene_directories,
)


class JobStatus(Enum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"


@dataclass
class GenerationJob:
    job_id: str
    movie_name: str
    movie_path: Path
    status: JobStatus = JobStatus.PENDING
    progress: int = 0
    message: str = "Waiting to start..."
    output_path: Path | None = None
    error: str | None = None
    created_at: datetime = field(default_factory=datetime.now)


# In-memory job storage
_jobs: dict[str, GenerationJob] = {}
_movie_jobs: dict[str, str] = {}  # movie_name -> job_id for active jobs


def get_job(job_id: str) -> GenerationJob | None:
    """Get a job by ID."""
    return _jobs.get(job_id)


def get_active_job_for_movie(movie_name: str) -> GenerationJob | None:
    """Get the active job for a movie, if any."""
    job_id = _movie_jobs.get(movie_name)
    if job_id:
        job = _jobs.get(job_id)
        if job and job.status in (JobStatus.PENDING, JobStatus.RUNNING):
            return job
    return None


def validate_movie_for_generation(movie_path: Path) -> tuple[bool, str]:
    """Validate that a movie is ready for generation."""
    scenes = get_scene_directories(movie_path)

    if not scenes:
        return False, "No scenes found. Add at least one scene with images and a script."

    for scene_dir in scenes:
        script_file = scene_dir / "script.txt"
        if script_file.exists():
            script_file.read_text()

        items = get_scene_items(scene_dir)
        if not items:
            return False, f"Scene {scene_dir.name} has no media items"

        for item in items:
            filename = item.get("filename")
            if filename and not (scene_dir / filename).exists():
                return False, f"Scene {scene_dir.name} is missing media file {filename}"

    return True, "Ready to generate"


def start_generation(movie_name: str, movie_path: Path) -> GenerationJob:
    """Start a new generation job for a movie."""
    # Check if there's already an active job
    existing = get_active_job_for_movie(movie_name)
    if existing:
        return existing

    # Create new job
    job_id = str(uuid.uuid4())[:8]
    job = GenerationJob(
        job_id=job_id,
        movie_name=movie_name,
        movie_path=movie_path,
    )
    _jobs[job_id] = job
    _movie_jobs[movie_name] = job_id

    # Start generation in background thread
    thread = threading.Thread(target=_run_generation, args=(job,), daemon=True)
    thread.start()

    return job


def _run_generation(job: GenerationJob) -> None:
    """Run the movie generation process."""
    try:
        job.status = JobStatus.RUNNING
        job.message = "Starting generation..."

        movie_path = job.movie_path
        settings = get_movie_settings(movie_path)
        voice = settings.get("voice", "en-US-ChristopherNeural")
        width = settings.get("width", 1080)
        height = settings.get("height", 1920)
        bg_volume = settings.get("background_volume", 0.3)
        default_duck_db = settings.get("background_duck_db", 12)
        default_frame_length = settings.get("default_frame_length", 2.5)
        subtitle_position = settings.get("subtitle_position", "none")
        finish_loop = settings.get("finish_loop", False)

        scenes = get_scene_directories(movie_path)
        total_scenes = len(scenes)
        background_audio = find_background_audio(movie_path)

        with tempfile.TemporaryDirectory() as temp_dir:
            temp_path = Path(temp_dir)
            scene_videos: list[str] = []
            duck_intervals: list[tuple[float, float, float]] = []
            movie_time_offset = 0.0

            for i, scene_dir in enumerate(scenes):
                scene_num = scene_dir.name
                job.message = f"Processing scene {scene_num}..."
                job.progress = int((i / total_scenes) * 80)

                script_file = scene_dir / "script.txt"
                script_text = script_file.read_text().strip() if script_file.exists() else ""
                items = get_scene_items(scene_dir)

                audio_file = None
                if script_text:
                    # Generate audio from script
                    job.message = f"Scene {scene_num}: Generating audio..."
                    audio_file = str(temp_path / f"scene_{i}_audio.mp3")
                    generate_audio(script_text, audio_file, voice)

                # Create scene video
                job.message = f"Scene {scene_num}: Creating video..."
                scene_video = str(temp_path / f"scene_{i}.mp4")
                scene_duration, scene_duck_intervals = create_scene_video_from_items(
                    scene_dir,
                    items,
                    audio_file,
                    scene_video,
                    width,
                    height,
                    subtitle_text=script_text, subtitle_position=subtitle_position,
                    default_duck_db=default_duck_db,
                    default_frame_length=default_frame_length,
                )
                scene_videos.append(scene_video)
                for start, end, duck_db in scene_duck_intervals:
                    duck_intervals.append(
                        (start + movie_time_offset, end + movie_time_offset, duck_db)
                    )
                movie_time_offset += scene_duration

            # Concatenate all scene videos
            job.message = "Concatenating scenes..."
            job.progress = 85

            if len(scene_videos) == 1:
                concat_video = scene_videos[0]
            else:
                concat_video = str(temp_path / "concat.mp4")
                concatenate_videos(scene_videos, concat_video)

            # Extend video to match background audio if finish_loop is enabled
            if finish_loop and background_audio:
                job.message = "Finishing loop..."
                job.progress = 87
                bg_duration = get_audio_duration(str(background_audio))
                video_duration = get_media_duration(concat_video)
                if video_duration < bg_duration:
                    extended_video = str(temp_path / "extended.mp4")
                    extend_video_to_duration(concat_video, extended_video, bg_duration)
                    concat_video = extended_video

            # Determine output path
            output_filename = f"{job.movie_name}.mp4"
            output_path = movie_path / output_filename

            # Add background music if available
            if background_audio:
                job.message = "Adding background music..."
                job.progress = 90
                if duck_intervals:
                    add_background_music_with_ducking(
                        concat_video,
                        str(background_audio),
                        str(output_path),
                        bg_volume,
                        duck_intervals,
                    )
                else:
                    add_background_music(
                        concat_video,
                        str(background_audio),
                        str(output_path),
                        bg_volume,
                    )
            else:
                job.message = "Finalizing..."
                job.progress = 90
                subprocess.run(
                    ["ffmpeg", "-y", "-i", concat_video, "-c", "copy", str(output_path)],
                    check=True,
                    capture_output=True,
                )

        job.output_path = output_path
        job.status = JobStatus.COMPLETED
        job.progress = 100
        job.message = "Generation complete!"

    except Exception as e:
        job.status = JobStatus.FAILED
        job.error = str(e)
        job.message = f"Failed: {e}"

    finally:
        # Clean up movie job mapping for failed/completed jobs
        if job.movie_name in _movie_jobs and _movie_jobs[job.movie_name] == job.job_id:
            if job.status in (JobStatus.COMPLETED, JobStatus.FAILED):
                del _movie_jobs[job.movie_name]
