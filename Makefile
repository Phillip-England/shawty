.PHONY: build clean

build:
	uv run pyinstaller --clean --noconfirm main.spec

clean:
	rm -rf build dist

install:
	make build; rm -f /Users/phillipengland/bin/shawty; mv dist/shawty /Users/phillipengland/bin/
