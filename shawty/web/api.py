"""REST API endpoints for shawty web UI."""

import re
import shutil
from pathlib import Path

from flask import Blueprint, current_app, jsonify, request

from shawty.core import (
    AUDIO_EXTENSIONS,
    IMAGE_EXTENSIONS,
    SUBTITLE_POSITIONS,
    find_background_audio,
    get_images_in_scene,
    get_movie_settings,
    get_scene_directories,
    normalize_scene_directories,
    reorder_scene_directories,
    save_movie_settings,
)
from shawty.web.generator import (
    get_active_job_for_movie,
    get_job,
    start_generation,
    validate_movie_for_generation,
)

api_bp = Blueprint("api", __name__)


def get_movies_dir() -> Path:
    """Get the movies directory from app config."""
    return current_app.config["MOVIES_DIRECTORY"]


def validate_movie_name(name: str) -> bool:
    """Ensure movie name is safe for filesystem."""
    if not name or len(name) > 100:
        return False
    # Allow alphanumeric, spaces, hyphens, underscores
    return bool(re.match(r"^[\w\s-]+$", name))


def secure_filename(filename: str) -> str:
    """Return a secure version of the filename."""
    # Remove path separators and null bytes
    filename = filename.replace("/", "_").replace("\\", "_").replace("\x00", "")
    # Keep only safe characters
    filename = re.sub(r"[^\w\s.-]", "_", filename)
    return filename


# ===== Movies Endpoints =====


@api_bp.route("/movies", methods=["GET"])
def list_movies():
    """List all movies."""
    movies_dir = get_movies_dir()
    movies = []

    if movies_dir.exists():
        for item in sorted(movies_dir.iterdir()):
            if item.is_dir() and not item.name.startswith("."):
                scenes = get_scene_directories(item)
                background = find_background_audio(item)
                settings = get_movie_settings(item)

                movies.append({
                    "name": item.name,
                    "sceneCount": len(scenes),
                    "hasBackground": background is not None,
                    "backgroundFile": background.name if background else None,
                    "settings": settings,
                })

    return jsonify({"movies": movies})


@api_bp.route("/movies", methods=["POST"])
def create_movie():
    """Create a new movie."""
    data = request.get_json()
    name = data.get("name", "").strip()

    if not validate_movie_name(name):
        return jsonify({"error": "Invalid movie name"}), 400

    movies_dir = get_movies_dir()
    movie_path = movies_dir / name

    if movie_path.exists():
        return jsonify({"error": "Movie already exists"}), 409

    movie_path.mkdir(parents=True)
    # Create first scene directory
    (movie_path / "0").mkdir()

    # Save default settings
    save_movie_settings(movie_path, {})

    return jsonify({"name": name, "path": str(movie_path)}), 201


@api_bp.route("/movies/<name>", methods=["GET"])
def get_movie(name: str):
    """Get movie details with all scenes."""
    if not validate_movie_name(name):
        return jsonify({"error": "Invalid movie name"}), 400

    movies_dir = get_movies_dir()
    movie_path = movies_dir / name

    if not movie_path.exists():
        return jsonify({"error": "Movie not found"}), 404

    scenes = get_scene_directories(movie_path)
    background = find_background_audio(movie_path)
    settings = get_movie_settings(movie_path)

    scene_list = []
    for scene_dir in scenes:
        script_file = scene_dir / "script.txt"
        script_text = script_file.read_text().strip() if script_file.exists() else ""
        images = get_images_in_scene(scene_dir)

        scene_list.append({
            "number": int(scene_dir.name),
            "script": script_text,
            "images": [
                {"name": img.name, "url": f"/media/{name}/{scene_dir.name}/{img.name}"}
                for img in images
            ],
        })

    return jsonify({
        "name": name,
        "path": str(movie_path),
        "scenes": scene_list,
        "sceneCount": len(scenes),
        "hasBackground": background is not None,
        "backgroundFile": background.name if background else None,
        "backgroundUrl": f"/media/{name}/{background.name}" if background else None,
        "settings": settings,
    })


@api_bp.route("/movies/<name>", methods=["DELETE"])
def delete_movie(name: str):
    """Delete a movie and all its contents."""
    if not validate_movie_name(name):
        return jsonify({"error": "Invalid movie name"}), 400

    movies_dir = get_movies_dir()
    movie_path = movies_dir / name

    if not movie_path.exists():
        return jsonify({"error": "Movie not found"}), 404

    shutil.rmtree(movie_path)
    return jsonify({"deleted": name})


@api_bp.route("/movies/<name>/settings", methods=["PUT"])
def update_movie_settings(name: str):
    """Update movie settings."""
    if not validate_movie_name(name):
        return jsonify({"error": "Invalid movie name"}), 400

    movies_dir = get_movies_dir()
    movie_path = movies_dir / name

    if not movie_path.exists():
        return jsonify({"error": "Movie not found"}), 404

    data = request.get_json()
    current_settings = get_movie_settings(movie_path)

    # Update only provided fields
    if "background_volume" in data:
        vol = data["background_volume"]
        if isinstance(vol, (int, float)) and 0.0 <= vol <= 1.0:
            current_settings["background_volume"] = vol

    if "voice" in data:
        current_settings["voice"] = str(data["voice"])

    if "width" in data:
        current_settings["width"] = int(data["width"])

    if "height" in data:
        current_settings["height"] = int(data["height"])

    if "subtitle_position" in data:
        pos = str(data["subtitle_position"])
        if pos in SUBTITLE_POSITIONS:
            current_settings["subtitle_position"] = pos

    save_movie_settings(movie_path, current_settings)
    return jsonify({"settings": current_settings})


# ===== Scenes Endpoints =====


@api_bp.route("/movies/<name>/scenes", methods=["POST"])
def create_scene(name: str):
    """Create a new scene (auto-numbered)."""
    if not validate_movie_name(name):
        return jsonify({"error": "Invalid movie name"}), 400

    movies_dir = get_movies_dir()
    movie_path = movies_dir / name

    if not movie_path.exists():
        return jsonify({"error": "Movie not found"}), 404

    # Find the next scene number
    scenes = get_scene_directories(movie_path)
    next_num = 0
    if scenes:
        next_num = int(scenes[-1].name) + 1

    scene_path = movie_path / str(next_num)
    scene_path.mkdir()

    return jsonify({"number": next_num}), 201


@api_bp.route("/movies/<name>/scenes/<int:num>", methods=["DELETE"])
def delete_scene(name: str, num: int):
    """Delete a scene."""
    if not validate_movie_name(name):
        return jsonify({"error": "Invalid movie name"}), 400

    movies_dir = get_movies_dir()
    movie_path = movies_dir / name
    scene_path = movie_path / str(num)

    if not scene_path.exists():
        return jsonify({"error": "Scene not found"}), 404

    shutil.rmtree(scene_path)
    normalize_scene_directories(movie_path)
    return jsonify({"deleted": num})


@api_bp.route("/movies/<name>/scenes/reorder", methods=["POST"])
def reorder_scenes(name: str):
    """Reorder scenes using an explicit list of scene numbers."""
    if not validate_movie_name(name):
        return jsonify({"error": "Invalid movie name"}), 400

    movies_dir = get_movies_dir()
    movie_path = movies_dir / name

    if not movie_path.exists():
        return jsonify({"error": "Movie not found"}), 404

    data = request.get_json() or {}
    order = data.get("order")
    if not isinstance(order, list) or not order:
        return jsonify({"error": "Order must be a non-empty list"}), 400

    try:
        ordered_numbers = [int(num) for num in order]
    except (TypeError, ValueError):
        return jsonify({"error": "Order must be a list of integers"}), 400

    scenes = get_scene_directories(movie_path)
    if len(ordered_numbers) != len(scenes):
        return jsonify({"error": "Order length does not match scene count"}), 400

    try:
        reorder_scene_directories(movie_path, ordered_numbers)
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400

    return jsonify({"reordered": True})


# ===== Scene Content Endpoints =====


@api_bp.route("/movies/<name>/scenes/<int:num>/script", methods=["GET"])
def get_script(name: str, num: int):
    """Get scene script text."""
    if not validate_movie_name(name):
        return jsonify({"error": "Invalid movie name"}), 400

    movies_dir = get_movies_dir()
    script_path = movies_dir / name / str(num) / "script.txt"

    if not script_path.parent.exists():
        return jsonify({"error": "Scene not found"}), 404

    text = script_path.read_text().strip() if script_path.exists() else ""
    return jsonify({"text": text})


@api_bp.route("/movies/<name>/scenes/<int:num>/script", methods=["PUT"])
def update_script(name: str, num: int):
    """Update scene script text."""
    if not validate_movie_name(name):
        return jsonify({"error": "Invalid movie name"}), 400

    movies_dir = get_movies_dir()
    scene_path = movies_dir / name / str(num)

    if not scene_path.exists():
        return jsonify({"error": "Scene not found"}), 404

    data = request.get_json()
    text = data.get("text", "")

    script_path = scene_path / "script.txt"
    script_path.write_text(text)

    return jsonify({"saved": True})


@api_bp.route("/movies/<name>/scenes/<int:num>/images", methods=["POST"])
def upload_images(name: str, num: int):
    """Upload images to a scene."""
    if not validate_movie_name(name):
        return jsonify({"error": "Invalid movie name"}), 400

    movies_dir = get_movies_dir()
    scene_path = movies_dir / name / str(num)

    if not scene_path.exists():
        return jsonify({"error": "Scene not found"}), 404

    uploaded = []
    for file in request.files.getlist("images"):
        if file.filename:
            ext = Path(file.filename).suffix.lower()
            if ext in IMAGE_EXTENSIONS:
                # Find next available number
                existing = list(scene_path.glob("*"))
                existing_images = [f for f in existing if f.suffix.lower() in IMAGE_EXTENSIONS]
                next_num = len(existing_images)
                filename = f"{next_num}{ext}"
                file.save(scene_path / filename)
                uploaded.append(filename)

    return jsonify({"uploaded": uploaded})


@api_bp.route("/movies/<name>/scenes/<int:num>/images/<filename>", methods=["DELETE"])
def delete_image(name: str, num: int, filename: str):
    """Delete an image from a scene."""
    if not validate_movie_name(name):
        return jsonify({"error": "Invalid movie name"}), 400

    filename = secure_filename(filename)
    movies_dir = get_movies_dir()
    image_path = movies_dir / name / str(num) / filename

    if not image_path.exists():
        return jsonify({"error": "Image not found"}), 404

    image_path.unlink()
    return jsonify({"deleted": filename})


# ===== Background Music Endpoints =====


@api_bp.route("/movies/<name>/background", methods=["POST"])
def upload_background(name: str):
    """Upload background audio."""
    if not validate_movie_name(name):
        return jsonify({"error": "Invalid movie name"}), 400

    movies_dir = get_movies_dir()
    movie_path = movies_dir / name

    if not movie_path.exists():
        return jsonify({"error": "Movie not found"}), 404

    file = request.files.get("audio")
    if not file or not file.filename:
        return jsonify({"error": "No audio file provided"}), 400

    ext = Path(file.filename).suffix.lower()
    if ext not in AUDIO_EXTENSIONS:
        return jsonify({"error": f"Invalid audio format. Allowed: {', '.join(AUDIO_EXTENSIONS)}"}), 400

    # Remove any existing background audio
    for old_ext in AUDIO_EXTENSIONS:
        for pattern in [f"background{old_ext}", f"Background{old_ext}", f"BACKGROUND{old_ext}"]:
            old_file = movie_path / pattern
            if old_file.exists():
                old_file.unlink()

    # Save new background audio
    filename = f"background{ext}"
    file.save(movie_path / filename)

    return jsonify({"filename": filename, "url": f"/media/{name}/{filename}"})


@api_bp.route("/movies/<name>/background", methods=["DELETE"])
def delete_background(name: str):
    """Remove background audio."""
    if not validate_movie_name(name):
        return jsonify({"error": "Invalid movie name"}), 400

    movies_dir = get_movies_dir()
    movie_path = movies_dir / name

    if not movie_path.exists():
        return jsonify({"error": "Movie not found"}), 404

    deleted = False
    for ext in AUDIO_EXTENSIONS:
        for pattern in [f"background{ext}", f"Background{ext}", f"BACKGROUND{ext}"]:
            audio_file = movie_path / pattern
            if audio_file.exists():
                audio_file.unlink()
                deleted = True

    return jsonify({"deleted": deleted})


# ===== Movie Generation Endpoints =====


@api_bp.route("/movies/<name>/generate", methods=["POST"])
def generate_movie(name: str):
    """Start movie generation."""
    if not validate_movie_name(name):
        return jsonify({"error": "Invalid movie name"}), 400

    movies_dir = get_movies_dir()
    movie_path = movies_dir / name

    if not movie_path.exists():
        return jsonify({"error": "Movie not found"}), 404

    # Check if already generating
    active_job = get_active_job_for_movie(name)
    if active_job:
        return jsonify({
            "job_id": active_job.job_id,
            "status": active_job.status.value,
            "progress": active_job.progress,
            "message": active_job.message,
        })

    # Validate movie is ready
    valid, message = validate_movie_for_generation(movie_path)
    if not valid:
        return jsonify({"error": message}), 400

    # Start generation
    job = start_generation(name, movie_path)
    return jsonify({
        "job_id": job.job_id,
        "status": job.status.value,
        "progress": job.progress,
        "message": job.message,
    }), 202


@api_bp.route("/movies/<name>/generation-status", methods=["GET"])
def generation_status(name: str):
    """Get generation status for a movie."""
    if not validate_movie_name(name):
        return jsonify({"error": "Invalid movie name"}), 400

    # Check for active job
    active_job = get_active_job_for_movie(name)
    if active_job:
        return jsonify({
            "job_id": active_job.job_id,
            "status": active_job.status.value,
            "progress": active_job.progress,
            "message": active_job.message,
        })

    # Check by job_id query param
    job_id = request.args.get("job_id")
    if job_id:
        job = get_job(job_id)
        if job and job.movie_name == name:
            result = {
                "job_id": job.job_id,
                "status": job.status.value,
                "progress": job.progress,
                "message": job.message,
            }
            if job.output_path and job.output_path.exists():
                result["output_url"] = f"/media/{name}/{job.output_path.name}"
            if job.error:
                result["error"] = job.error
            return jsonify(result)

    return jsonify({"status": "idle", "message": "No generation in progress"})
