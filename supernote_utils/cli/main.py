#!/usr/bin/env python3
"""
Main CLI entry point for supernote-utils

Provides unified interface with subcommands for different operations.
"""

import argparse
import sys
from datetime import date

from supernote_utils.__version__ import __version__


class TemperatureAction(argparse.Action):
    """Custom action to track when temperature is explicitly set"""
    def __call__(self, parser, namespace, values, option_string=None):
        setattr(namespace, self.dest, values)
        setattr(namespace, '_temperature_was_set', True)


def date_hint_arg(value: str) -> str:
    """Validate a --date-hint value: 'auto', 'off', or a date as YYYY-MM-DD.

    Args:
        value: The option value as given on the command line.

    Returns:
        The value unchanged; it is resolved per input file in transcribe.py.

    Raises:
        argparse.ArgumentTypeError: If the value is none of the accepted forms.
    """
    if value in ("auto", "off"):
        return value
    try:
        date.fromisoformat(value)
    except ValueError:
        raise argparse.ArgumentTypeError(
            f"expected 'auto', 'off', or a date as YYYY-MM-DD, got {value!r}"
        )
    if len(value) != 10:  # fromisoformat also accepts YYYYMMDD; require the documented form
        raise argparse.ArgumentTypeError(f"expected a date as YYYY-MM-DD, got {value!r}")
    return value


def main():
    """Main CLI entry point"""
    parser = argparse.ArgumentParser(
        prog="supernote",
        description="Python utilities for Supernote tablet handwriting transcription",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
environment variables:
  ANTHROPIC_API_KEY    API key for Claude models (required for Anthropic)
  GOOGLE_API_KEY       API key for Gemini models (required for Google)
  OPENAI_API_KEY       API key for GPT models (required for OpenAI)
  OLLAMA_BASE_URL      Base URL for Ollama server (default: http://localhost:11434)

examples:
  # List available models
  supernote list-models

  # Transcribe files (auto-detects format, uses Gemini Helium by default)
  supernote transcribe input.note -o output.md
  supernote transcribe input.pdf -o output.md
  supernote transcribe -t markdown *.note -d transcribed/

  # Transcribe with Claude Sonnet
  supernote transcribe input.pdf -o output.md -m claude-sonnet

  # Convert .note to PDF
  supernote convert input.note -o output.pdf

for more help on a specific command:
  supernote transcribe --help
  supernote convert --help
        """
    )

    parser.add_argument(
        "--version",
        action="version",
        version=f"%(prog)s {__version__}",
    )

    subparsers = parser.add_subparsers(dest="command", help="Available commands")

    # Transcribe command
    transcribe_parser = subparsers.add_parser(
        "transcribe",
        help="Transcribe handwritten notes to text (auto-detects format)",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
supported formats:
  .note          Supernote native format
  .pdf           Scanned or exported PDFs
  .png, .jpg     Single images
  .jpeg, .webp   Single images

examples:
  # Single file — auto-detects format
  supernote transcribe input.note -o output.md
  supernote transcribe input.pdf -o output.md
  supernote transcribe photo.png -o output.md

  # Multiple files → one output file per input (next to each input)
  supernote transcribe *.note

  # Multiple files → all outputs in a target directory
  supernote transcribe -t markdown *.note -d transcribed/

  # Multiple files → combined into a single output file
  supernote transcribe *.note -o combined.md

  # Plain-text output for all .note files into a directory
  supernote transcribe -t plain-text *.note -d transcribed/

  # Render .note files to PDF (no AI transcription)
  supernote transcribe -t pdf *.note -d pdfs/

  # Use Claude Sonnet model
  supernote transcribe input.pdf -o output.md -m claude-sonnet

  # Use a specific model with a custom temperature (mainly for Ollama)
  supernote transcribe input.note -o output.md -m ollama:gemma4:26b-a4b --temperature 0.5

  # Generate both markdown and PDF output (.note files only)
  supernote transcribe input.note -o output.md --pdf output.pdf

  # Force rendering with custom DPI (PDF files only)
  supernote transcribe input.pdf -o output.md --force-render --dpi 200

  # Process one page at a time (disable batching)
  supernote transcribe input.note -o output.md --batch-size 1 --page-separator

  # Add personal context (names, spellings) from a file to the prompt
  supernote transcribe input.note -o output.md --context ~/notes/names.md
        """
    )
    transcribe_parser.add_argument(
        "input",
        nargs='+',
        metavar="FILE",
        help="Input file(s) to transcribe (.note, .pdf, .png, .jpg, .jpeg, .webp). "
             "Multiple files or shell globs are accepted."
    )
    transcribe_parser.add_argument(
        "-o", "--output",
        metavar="FILE",
        help="Write output to FILE. With multiple inputs, all transcriptions are combined "
             "into this single file separated by '---'. Mutually exclusive with -d."
    )
    transcribe_parser.add_argument(
        "-t", "--format",
        choices=['markdown', 'plain-text', 'pdf'],
        default='markdown',
        metavar="FORMAT",
        help="Output format: 'markdown' (default, .md), 'plain-text' (.txt), 'pdf' (.pdf). "
             "For 'pdf', .note files are rendered visually without AI transcription."
    )
    transcribe_parser.add_argument(
        "-d", "--directory",
        metavar="DIR",
        help="Write output files to DIR (created if it does not exist). "
             "Output filenames are derived from input filenames with the appropriate extension. "
             "Mutually exclusive with -o."
    )
    transcribe_parser.add_argument(
        "-m", "--model",
        default="gemini-flash",
        metavar="MODEL",
        help="Model to use for transcription (default: gemini-flash). "
             "Format: 'provider:model' (e.g., anthropic:claude-opus-5-5, "
             "google:gemini-4-carbon, openai:gpt-6.2-astra, ollama:gemma4:26b-a4b) "
             "or a shortcut: claude, claude-sonnet, claude-haiku, claude-opus, gemini, gemini-pro, "
             "gemini-flash, gpt, gpt-mini, openai, ollama. "
             "Run 'supernote list-models' to see all available models"
    )
    transcribe_parser.add_argument(
        "--temperature",
        type=float,
        default=1.0,
        metavar="FLOAT",
        action=TemperatureAction,
        help="LLM generation temperature controlling randomness (default: 1.0). "
             "Applies to Ollama and to Gemini models before 3.5; ignored for newer Gemini "
             "models, Claude and OpenAI. The default is fine for all of them. "
             "Range: 0.0 to 2.0"
    )
    transcribe_parser.add_argument(
        "--batch-size",
        type=int,
        default=None,
        metavar="N",
        help="Number of pages to process in a single API call (default: 5; "
             "1 for Ollama, whose local models can drop pages from larger batches). "
             "Larger batches are faster and more cost-effective for cloud models. "
             "Use 1 to disable batching and process pages individually. "
             "Only applies to multi-page formats (.note, .pdf)"
    )
    transcribe_parser.add_argument(
        "--page-separator",
        action="store_true",
        help="Start each page with a '---- Page N ----' line and keep every page break "
             "(no joining of sentences that run across pages). "
             "Only applies to multi-page formats (.note, .pdf)"
    )
    transcribe_parser.add_argument(
        "--date-hint",
        type=date_hint_arg,
        default="auto",
        metavar="WHEN",
        help="Date the notes' handwritten headers are expected to show. It is given to the model "
             "as a hint for reading dates, and the transcribed header is checked against it "
             "afterwards (mismatches are reported as warnings; the text is never changed). "
             "'auto' (default) reads a YYYYMMDD or YYYY-MM-DD date from each input filename and "
             "does nothing for files without one; 'off' disables the hint and the check; "
             "a date (YYYY-MM-DD) is used for every input"
    )
    context_group = transcribe_parser.add_mutually_exclusive_group()
    context_group.add_argument(
        "--context",
        metavar="FILE",
        help="Add the text of FILE to the transcription prompt, e.g. a list of names and "
             "spellings that appear in your notes. Without this flag, "
             "$XDG_CONFIG_HOME/supernote-utils/context.md (default "
             "~/.config/supernote-utils/context.md) is used if it exists"
    )
    context_group.add_argument(
        "--no-context",
        action="store_true",
        help="Do not add the default context file to the prompt"
    )
    transcribe_parser.add_argument(
        "--plain-text",
        action="store_true",
        help="Output plain text by stripping all markdown formatting (equivalent to -t plain-text)"
    )
    transcribe_parser.add_argument(
        "--pdf",
        metavar="FILE",
        help="Also generate a PDF output file at the specified path. "
             "Only supported for .note input files"
    )
    transcribe_parser.add_argument(
        "--force-render",
        action="store_true",
        help="Force rendering of PDF pages to images instead of extracting embedded images. "
             "Useful for PDFs that don't have embedded images or have poor quality images. "
             "Only applies to PDF input files"
    )
    transcribe_parser.add_argument(
        "--dpi",
        type=int,
        default=150,
        metavar="N",
        help="DPI (dots per inch) to use when rendering PDF pages to images (default: 150). "
             "Higher values produce better quality but larger images. "
             "Only used when --force-render is specified or when PDF has no embedded images. "
             "Only applies to PDF input files. "
             "Recommended values: 150 (default), 200 (high quality), 300 (very high quality)"
    )

    # Convert command
    convert_parser = subparsers.add_parser(
        "convert",
        help="Convert a .note file to PDF",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
examples:
  supernote convert input.note -o output.pdf
  supernote convert input.note          # writes input.pdf next to input.note
        """
    )
    convert_parser.add_argument(
        "input",
        help="Path to input Supernote .note file"
    )
    convert_parser.add_argument(
        "-o", "--output",
        metavar="FILE",
        default=None,
        help="Path to output PDF file (default: <input>.pdf)"
    )

    # List models command
    subparsers.add_parser(
        "list-models",
        help="List available models from all providers",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
examples:
  # List all available models with shortcuts
  supernote list-models
        """
    )

    # Parse arguments
    args = parser.parse_args()

    # Handle no command
    if not args.command:
        parser.print_help()
        sys.exit(1)

    # Route to appropriate handler
    if args.command == "transcribe":
        from supernote_utils.cli.transcribe import transcribe_file
        transcribe_file(args)

    elif args.command == "convert":
        from supernote_utils.cli.note2pdf import convert_note_to_pdf
        convert_note_to_pdf(args)

    elif args.command == "list-models":
        from supernote_utils.cli.list_models import list_available_models
        list_available_models(args)


if __name__ == "__main__":
    main()
