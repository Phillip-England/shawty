.PHONY: build clean

build:
	uv run pyinstaller --clean --noconfirm main.spec

clean:
	rm -rf build dist

install:
	make build; cd dist; mv main shawty; rm /Users/phillipengland/bin/shawty; mv shawty /Users/phillipengland/bin;
