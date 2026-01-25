"""Platform-specific path handling for shawty."""

import platform
from pathlib import Path


def get_movies_directory() -> Path:
    """Get the platform-specific movies directory for shawty."""
    system = platform.system()
    home = Path.home()

    if system == "Darwin":  # macOS
        base = home / "Movies" / "shawty"
    elif system == "Windows":
        base = home / "Videos" / "shawty"
    else:  # Linux and others
        base = home / "Videos" / "shawty"

    return base


def ensure_movies_directory() -> Path:
    """Ensure the movies directory exists and return it."""
    directory = get_movies_directory()
    directory.mkdir(parents=True, exist_ok=True)
    return directory
