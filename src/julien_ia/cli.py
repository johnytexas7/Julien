"""Command-line interface for Julien.IA."""

from __future__ import annotations

import argparse
from pathlib import Path

from julien_ia.core.config import JulienSettings
from julien_ia.core.exceptions import JulienIAError
from julien_ia.services.pipeline import JulienPipeline


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="julien-ia")
    sub = parser.add_subparsers(dest="command", required=True)

    analyze = sub.add_parser("analyze", help="Analyze documents or raw text.")
    analyze.add_argument(
        "--input",
        action="append",
        default=[],
        help="File or directory to ingest. Can be repeated.",
    )
    analyze.add_argument("--text", help="Raw pasted text to analyze.")
    analyze.add_argument("--output", required=True, help="Output directory.")
    analyze.add_argument("--provider", default=None, help="AI provider, e.g. mock/openai.")
    analyze.add_argument("--api-key", default=None, help="API key. Prefer environment variables.")
    analyze.add_argument("--model", default=None, help="Provider model name.")
    analyze.add_argument("--temperature", type=float, default=None)
    analyze.add_argument("--max-tokens", type=int, default=None)
    analyze.add_argument("--keep-session-files", action="store_true")
    return parser


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()

    if args.command == "analyze":
        settings = JulienSettings.from_env()
        if args.provider:
            settings.provider = args.provider
        if args.api_key:
            settings.api_key = args.api_key
        if args.model:
            settings.model = args.model
        if args.temperature is not None:
            settings.temperature = args.temperature
        if args.max_tokens is not None:
            settings.max_tokens = args.max_tokens
        settings.keep_session_files = args.keep_session_files

        pipeline = JulienPipeline(settings)
        try:
            result = pipeline.run(
                inputs=[Path(item) for item in args.input],
                raw_text=args.text,
                output_dir=Path(args.output),
            )
        except JulienIAError as exc:
            parser.exit(2, f"Erreur Julien.IA: {exc}\n")

        print(f"Session: {result.session_id}")
        print(f"Statut analyse: {result.analysis_status.value}")
        print(f"Fichiers détectés: {result.detected_files}")
        print(f"Fichiers lus: {result.analyzed_files}")
        print(f"Dossier de sortie: {result.output_dir}")
        print("Fichiers exportés:")
        for file in result.exported_files:
            print(f"- {file}")
        if result.errors:
            print("Erreurs:")
            for error in result.errors:
                print(f"- {error}")
        if result.warnings:
            print("Avertissements:")
            for warning in result.warnings:
                print(f"- {warning}")
        return 0

    return 1


if __name__ == "__main__":
    raise SystemExit(main())
