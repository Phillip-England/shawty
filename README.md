# Shawty

A CLI tool and web UI for creating loopable videos with AI-generated narration and background music.

## Features

- **Web UI** - Drag-and-drop interface for creating movies from images and videos
- **AI Narration** - Generate voiceovers from text using Edge TTS
- **Background Music** - Add loopable background tracks with volume control
- **Audio Ducking** - Automatically lower background music when video clips have audio
- **Finish Loop** - Freeze last frame until background music completes for seamless loops
- **Subtitles** - Optional subtitle rendering at top, middle, or bottom

## Quick Start

```bash
# Clone the repo
git clone https://github.com/yourusername/shawty.git
cd shawty

# Build (automatically installs ffmpeg and uv if needed)
make build

# The binary is now at ./dist/shawty
# Move it somewhere in your PATH:
sudo cp ./dist/shawty /usr/local/bin/

# Or install directly:
make install
```

## Usage

### Web UI (Recommended)

```bash
shawty web
```

This opens a browser with the visual editor where you can:
- Create and manage movie projects
- Add scenes with images and videos
- Write narration scripts (converted to speech automatically)
- Upload background music
- Adjust volume, ducking, and other settings
- Generate and preview your video

### CLI

```bash
# Generate a movie from a directory structure
shawty movie ./my-project output.mp4

# Generate audio only
shawty audio "Hello world" output.mp3
```

## Project Structure

Movies are organized as directories:

```
my-movie/
├── background.mp3      # Background music (optional)
├── .shawty.json        # Settings file (auto-generated)
├── 0/                  # Scene 0
│   ├── script.txt      # Narration text
│   ├── image1.jpg      # Images shown during narration
│   └── clip.mp4        # Video clips (optional)
├── 1/                  # Scene 1
│   ├── script.txt
│   └── photo.png
└── 2/                  # Scene 2
    └── ...
```

## Requirements

- **ffmpeg** - For video/audio processing (auto-installed by `make build`)
- **Python 3.13+** - Only needed for building from source
- **uv** - Python package manager (auto-installed by `make build`)

## Make Commands

```bash
make build        # Build the shawty binary
make install      # Build and install to /usr/local/bin (requires sudo)
make install-user # Build and install to ~/bin (no sudo)
make deps         # Install dependencies only
make check-deps   # Check if dependencies are installed
make clean        # Remove build artifacts
make help         # Show available commands
```

## Settings

Movie settings are stored in `.shawty.json`:

| Setting | Default | Description |
|---------|---------|-------------|
| `background_volume` | 0.3 | Background music volume (0.0-1.0) |
| `background_duck_db` | 12 | Ducking amount in dB when video has audio |
| `default_frame_length` | 2.5 | Image duration in seconds (when no narration) |
| `subtitle_position` | "none" | Subtitle position: none, bottom, middle, top |
| `finish_loop` | false | Freeze last frame until background audio ends |
| `voice` | "en-US-ChristopherNeural" | Edge TTS voice |
| `width` | 1080 | Output video width |
| `height` | 1920 | Output video height |

## License

MIT
