"""Flask application factory for shawty web UI."""

import sys
from pathlib import Path

from flask import Flask, send_from_directory


def get_resource_path(relative_path: str) -> Path:
    """Get path to resource, works in dev and PyInstaller bundle."""
    if hasattr(sys, "_MEIPASS"):
        # Running in PyInstaller bundle
        return Path(sys._MEIPASS) / "shawty" / "web" / relative_path
    else:
        # Running in development
        return Path(__file__).parent / relative_path


def create_app(movies_directory: Path) -> Flask:
    """Create and configure the Flask application."""
    template_folder = get_resource_path("templates")
    static_folder = get_resource_path("static")

    app = Flask(
        __name__,
        template_folder=str(template_folder),
        static_folder=str(static_folder),
    )

    app.config["MOVIES_DIRECTORY"] = movies_directory
    app.config["MAX_CONTENT_LENGTH"] = 100 * 1024 * 1024  # 100MB max upload

    # Register API blueprint
    from shawty.web.api import api_bp
    app.register_blueprint(api_bp, url_prefix="/api")

    # Serve index.html for the root route
    @app.route("/")
    def index():
        return send_from_directory(str(template_folder), "index.html")

    # Serve media files (images, audio) from movie directories
    @app.route("/media/<path:filepath>")
    def serve_media(filepath):
        return send_from_directory(str(movies_directory), filepath)

    return app
