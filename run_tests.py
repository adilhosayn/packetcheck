"""Run every test with: python run_tests.py"""

import sys
import unittest
from pathlib import Path

if __name__ == "__main__":
    root = Path(__file__).resolve().parent
    suite = unittest.defaultTestLoader.discover(str(root / "tests"), top_level_dir=str(root))
    outcome = unittest.TextTestRunner(verbosity=2).run(suite)
    missed = len(outcome.failures) + len(outcome.errors) + len(outcome.skipped)
    print(f"{outcome.testsRun} tests, {outcome.testsRun - missed} passed, {missed} did not pass")
    sys.exit(0 if outcome.wasSuccessful() and outcome.testsRun else 1)
