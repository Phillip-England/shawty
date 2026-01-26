.PHONY: build clean deps check-deps check-ffmpeg check-uv install help

# Detect OS
UNAME := $(shell uname -s)

help:
	@echo "Shawty - Video Loop Generator"
	@echo ""
	@echo "Usage:"
	@echo "  make build    - Build the shawty binary (installs deps if needed)"
	@echo "  make install  - Build and install to /usr/local/bin"
	@echo "  make deps     - Install dependencies only (ffmpeg, uv)"
	@echo "  make clean    - Remove build artifacts"
	@echo ""
	@echo "After building, the binary will be at ./dist/shawty"

# Check if ffmpeg is installed
check-ffmpeg:
	@which ffmpeg > /dev/null 2>&1 || (echo "Installing ffmpeg..." && $(MAKE) install-ffmpeg)

# Install ffmpeg based on OS
install-ffmpeg:
ifeq ($(UNAME),Darwin)
	@which brew > /dev/null 2>&1 || (echo "Error: Homebrew is required on macOS. Install from https://brew.sh" && exit 1)
	brew install ffmpeg
else ifeq ($(UNAME),Linux)
	@if which apt-get > /dev/null 2>&1; then \
		sudo apt-get update && sudo apt-get install -y ffmpeg; \
	elif which dnf > /dev/null 2>&1; then \
		sudo dnf install -y ffmpeg; \
	elif which pacman > /dev/null 2>&1; then \
		sudo pacman -S --noconfirm ffmpeg; \
	else \
		echo "Error: Could not detect package manager. Please install ffmpeg manually."; \
		exit 1; \
	fi
else
	@echo "Error: Unsupported OS. Please install ffmpeg manually."
	@exit 1
endif

# Check if uv is installed
check-uv:
	@which uv > /dev/null 2>&1 || (echo "Installing uv..." && $(MAKE) install-uv)

# Install uv
install-uv:
ifeq ($(UNAME),Darwin)
	curl -LsSf https://astral.sh/uv/install.sh | sh
else ifeq ($(UNAME),Linux)
	curl -LsSf https://astral.sh/uv/install.sh | sh
else
	@echo "Error: Unsupported OS. Please install uv from https://github.com/astral-sh/uv"
	@exit 1
endif
	@echo ""
	@echo "uv installed! You may need to restart your shell or run:"
	@echo "  source ~/.bashrc  (or ~/.zshrc)"

# Install all dependencies
deps: check-ffmpeg check-uv
	@echo "All dependencies installed!"

# Check all dependencies
check-deps:
	@echo "Checking dependencies..."
	@which ffmpeg > /dev/null 2>&1 && echo "✓ ffmpeg found" || echo "✗ ffmpeg NOT found (run: make deps)"
	@which uv > /dev/null 2>&1 && echo "✓ uv found" || echo "✗ uv NOT found (run: make deps)"
	@which ffprobe > /dev/null 2>&1 && echo "✓ ffprobe found" || echo "✗ ffprobe NOT found (comes with ffmpeg)"

# Build the binary
build: check-ffmpeg check-uv
	@echo "Building shawty..."
	uv sync
	uv run pyinstaller --clean --noconfirm main.spec
	@echo ""
	@echo "Build complete! Binary at: ./dist/shawty"
	@echo ""
	@echo "To install system-wide, run:"
	@echo "  sudo cp ./dist/shawty /usr/local/bin/"
	@echo ""
	@echo "Or add to your PATH:"
	@echo "  cp ./dist/shawty ~/bin/"

# Clean build artifacts
clean:
	rm -rf build dist __pycache__ *.egg-info .eggs
	find . -type d -name __pycache__ -exec rm -rf {} + 2>/dev/null || true
	find . -type f -name "*.pyc" -delete 2>/dev/null || true

# Install to /usr/local/bin (requires sudo)
install: build
	@echo "Installing to /usr/local/bin/shawty..."
	sudo cp ./dist/shawty /usr/local/bin/shawty
	@echo "Installed! Run 'shawty --help' to get started."

# Install to user's bin directory (no sudo needed)
install-user: build
	@mkdir -p ~/bin
	cp ./dist/shawty ~/bin/shawty
	@echo ""
	@echo "Installed to ~/bin/shawty"
	@echo ""
	@if echo "$$PATH" | grep -q "$$HOME/bin"; then \
		echo "Run 'shawty --help' to get started."; \
	else \
		echo "Add ~/bin to your PATH by adding this to your shell config:"; \
		echo "  export PATH=\"\$$HOME/bin:\$$PATH\""; \
	fi
