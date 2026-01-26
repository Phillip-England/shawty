"""REST API endpoints for shawty web UI."""

import re
import shutil
from pathlib import Path

from flask import Blueprint, current_app, jsonify, request

from shawty.core import (
    AUDIO_EXTENSIONS,
    DEFAULT_DUCK_DB,
    DEFAULT_VIDEO_AUDIO_MODE,
    IMAGE_EXTENSIONS,
    SUBTITLE_POSITIONS,
    VIDEO_EXTENSIONS,
    ensure_scene_item_metadata,
    find_background_audio,
    get_movie_settings,
    get_scene_directories,
    get_scene_items,
    load_scene_metadata,
    normalize_scene_directories,
    reorder_scene_directories,
    save_scene_metadata,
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


def get_scene_items_with_fallback(scene_path: Path) -> list[dict]:
    """Load scene items and ensure metadata exists."""
    items = get_scene_items(scene_path)
    ensure_scene_item_metadata(scene_path, items)
    return items


def generate_unique_filename(scene_path: Path, filename: str) -> str:
    """Ensure filename is unique in the scene directory."""
    filename = secure_filename(filename)
    if not filename:
        filename = "media"

    base = Path(filename).stem
    ext = Path(filename).suffix
    candidate = f"{base}{ext}"
    counter = 1

    while (scene_path / candidate).exists():
        candidate = f"{base}_{counter}{ext}"
        counter += 1

    return candidate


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
        items = get_scene_items_with_fallback(scene_dir)

        scene_items = []
        for item in items:
            filename = item.get("filename")
            if not filename:
                continue
            item_type = item.get("type", "image")
            entry = {
                "type": item_type,
                "filename": filename,
                "url": f"/media/{name}/{scene_dir.name}/{filename}",
            }
            if item_type == "video":
                entry["audio_mode"] = item.get("audio_mode", DEFAULT_VIDEO_AUDIO_MODE)
                entry["duck_db"] = item.get("duck_db", DEFAULT_DUCK_DB)
            scene_items.append(entry)

        scene_list.append({
            "number": int(scene_dir.name),
            "script": script_text,
            "items": scene_items,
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
    if "background_duck_db" in data:
        try:
            current_settings["background_duck_db"] = float(data["background_duck_db"])
        except (TypeError, ValueError):
            pass
    if "default_frame_length" in data:
        try:
            length = float(data["default_frame_length"])
            if length > 0:
                current_settings["default_frame_length"] = length
        except (TypeError, ValueError):
            pass

    if "finish_loop" in data:
        current_settings["finish_loop"] = bool(data["finish_loop"])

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
    save_scene_metadata(scene_path, {"items": []})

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
@api_bp.route("/movies/<name>/scenes/<int:num>/media", methods=["POST"])
def upload_media(name: str, num: int):
    """Upload images or videos to a scene."""
    if not validate_movie_name(name):
        return jsonify({"error": "Invalid movie name"}), 400

    movies_dir = get_movies_dir()
    scene_path = movies_dir / name / str(num)

    if not scene_path.exists():
        return jsonify({"error": "Scene not found"}), 404

    uploaded = []
    files = request.files.getlist("images") + request.files.getlist("media")
    items = get_scene_items_with_fallback(scene_path)
    settings = get_movie_settings(movies_dir / name)
    default_duck_db = settings.get("background_duck_db", DEFAULT_DUCK_DB)
    metadata = load_scene_metadata(scene_path)
    metadata["items"] = items

    for file in files:
        if file.filename:
            ext = Path(file.filename).suffix.lower()
            if ext in IMAGE_EXTENSIONS or ext in VIDEO_EXTENSIONS:
                filename = generate_unique_filename(scene_path, file.filename)
                file.save(scene_path / filename)

                if ext in IMAGE_EXTENSIONS:
                    item = {"type": "image", "filename": filename}
                else:
                    item = {
                        "type": "video",
                        "filename": filename,
                        "audio_mode": DEFAULT_VIDEO_AUDIO_MODE,
                        "duck_db": default_duck_db,
                    }

                items.append(item)
                uploaded.append(item)

    save_scene_metadata(scene_path, metadata)
    return jsonify({"uploaded": uploaded})


@api_bp.route("/movies/<name>/scenes/<int:num>/images/<filename>", methods=["DELETE"])
@api_bp.route("/movies/<name>/scenes/<int:num>/media/<filename>", methods=["DELETE"])
def delete_media(name: str, num: int, filename: str):
    """Delete a media item from a scene."""
    if not validate_movie_name(name):
        return jsonify({"error": "Invalid movie name"}), 400

    filename = secure_filename(filename)
    movies_dir = get_movies_dir()
    scene_path = movies_dir / name / str(num)
    image_path = scene_path / filename

    if not image_path.exists():
        return jsonify({"error": "Media not found"}), 404

    image_path.unlink()
    items = get_scene_items_with_fallback(scene_path)
    metadata = {"items": [item for item in items if item.get("filename") != filename]}
    save_scene_metadata(scene_path, metadata)
    return jsonify({"deleted": filename})


@api_bp.route("/movies/<name>/scenes/<int:num>/items/<filename>", methods=["PUT"])
def update_scene_item(name: str, num: int, filename: str):
    """Update metadata for a scene item."""
    if not validate_movie_name(name):
        return jsonify({"error": "Invalid movie name"}), 400

    filename = secure_filename(filename)
    movies_dir = get_movies_dir()
    scene_path = movies_dir / name / str(num)

    if not scene_path.exists():
        return jsonify({"error": "Scene not found"}), 404

    data = request.get_json() or {}
    audio_mode = data.get("audio_mode")
    duck_db = data.get("duck_db")

    items = get_scene_items_with_fallback(scene_path)
    metadata = {"items": items}
    updated = False

    for item in items:
        if item.get("filename") != filename:
            continue
        if item.get("type") != "video":
            return jsonify({"error": "Item is not a video"}), 400
        if audio_mode:
            if audio_mode not in {"full", "muted", "duck"}:
                return jsonify({"error": "Invalid audio mode"}), 400
            item["audio_mode"] = audio_mode
        if duck_db is not None:
            try:
                duck_value = float(duck_db)
            except (TypeError, ValueError):
                return jsonify({"error": "Invalid duck value"}), 400
            item["duck_db"] = duck_value
        updated = True
        break

    if not updated:
        return jsonify({"error": "Item not found"}), 404

    metadata["items"] = items
    save_scene_metadata(scene_path, metadata)
    return jsonify({"updated": True})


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
