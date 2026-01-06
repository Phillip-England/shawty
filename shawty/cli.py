"""Main CLI entry point for shawty."""

import argparse
import sys


def main():
    parser = argparse.ArgumentParser(
        prog="shawty",
        description="A CLI tool for generating audio and movies",
    )
    subparsers = parser.add_subparsers(dest="command", help="Available commands")

    # audio command
    audio_parser = subparsers.add_parser("audio", help="Generate audio from text")
    audio_parser.add_argument("input", help="Text to convert to speech (string)")
    audio_parser.add_argument("output", help="Output MP3 file path")
    audio_parser.add_argument(
        "--voice",
        default="en-US-JennyNeural",
        help="TTS voice to use (default: en-US-JennyNeural)",
    )

    # init command
    init_parser = subparsers.add_parser(
        "init", help="Initialize a movie project with example scenes"
    )
    init_parser.add_argument(
        "directory",
        nargs="?",
        default="example_movie",
        help="Directory to create (default: example_movie)",
    )

    # movie command
    movie_parser = subparsers.add_parser("movie", help="Generate a movie from a script")
    movie_parser.add_argument("movie_dir", help="Directory containing script.json and assets")
    movie_parser.add_argument("output", help="Output MP4 file path")
    movie_parser.add_argument(
        "--script",
        default="script.json",
        help="Script filename (default: script.json)",
    )
    movie_parser.add_argument(
        "--voice",
        default="en-US-JennyNeural",
        help="Default TTS voice (default: en-US-JennyNeural)",
    )

    args = parser.parse_args()

    if args.command is None:
        parser.print_help()
        sys.exit(1)

    if args.command == "audio":
        from shawty.commands.audio import run_audio
        run_audio(args.input, args.output, args.voice)

    elif args.command == "init":
        from shawty.commands.init import run_init
        run_init(args.directory)

    elif args.command == "movie":
        from shawty.commands.movie import run_movie
        run_movie(args.movie_dir, args.output, args.script, args.voice)


if __name__ == "__main__":
    main()
