"""CLI facade for the same core used by the local web application."""
import argparse
import json
from pathlib import Path
from .config import settings
from .storage import read, write


def main():
    parser = argparse.ArgumentParser(description="LocalAtSN — local audio to structured notes")
    commands = parser.add_subparsers(dest="command", required=True)
    server = commands.add_parser("serve")
    server.add_argument("--port", type=int)
    server.add_argument("--data", type=Path)
    server.add_argument("--ready", type=Path)
    worker = commands.add_parser("worker", help=argparse.SUPPRESS)
    worker.add_argument("root", type=Path)
    worker.add_argument("id")
    worker.add_argument("stage", choices=["asr", "notes", "transcript_pdf", "notes_pdf"])
    notes = commands.add_parser("notes", help="Reconstruct from canonical timestamped JSON")
    notes.add_argument("source", type=Path)
    notes.add_argument("output", type=Path)
    notes.add_argument("--model")
    commands.add_parser("models", help="List already-installed local Ollama models")
    args = parser.parse_args()
    if args.command == "serve":
        from .server import serve
        serve(args.port, args.data, args.ready)
    elif args.command == "worker":
        from .engine import worker
        worker(args.root, args.id, args.stage)
    else:
        from .inference import Ollama
        cfg = settings()
        model = Ollama(getattr(args, "model", None) or cfg["model"], cfg["ollama_port"], cfg["context"], cfg["model_timeout"])
        if args.command == "models":
            print(json.dumps(model.installed(), indent=2))
        else:
            from .reconstruct import reconstruct
            if args.output.exists():
                raise FileExistsError("Output already exists; choose a new path")
            try:
                value = reconstruct(read(args.source), model, lambda p, s: print(s, flush=True))
                write(args.output, value)
            finally:
                model.unload()
