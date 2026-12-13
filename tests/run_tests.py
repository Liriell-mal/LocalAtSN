"""Standard-library regression suite; only original synthetic fixtures."""
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.dont_write_bytecode = True
temporary = ROOT / "work" / "tests"
temporary.mkdir(parents=True, exist_ok=True)
tempfile.tempdir = str(temporary)
os.environ["TEMP"] = os.environ["TMP"] = str(temporary)
from atsn.security import offline
offline()
suite = unittest.defaultTestLoader.discover(str(ROOT / "tests"), pattern="test_*.py")
result = unittest.TextTestRunner(verbosity=2).run(suite)
from atsn.storage import write
write(temporary / "test-results.json", {"tests_run": result.testsRun, "failures": len(result.failures),
    "errors": len(result.errors), "skipped": len(result.skipped), "passed": result.wasSuccessful()})
raise SystemExit(0 if result.wasSuccessful() else 1)
