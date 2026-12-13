"""Run with .venv/Scripts/python.exe -I -B -S run.py."""
import sys
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))

if __name__ == "__main__":
    from atsn.security import offline
    offline()
    from atsn.cli import main
    main()
