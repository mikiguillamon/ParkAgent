"""Portable suite requires the reference package. Only raw archive tests may skip in CI."""

import argparse
import unittest

ARCHIVE = {
    "test_reference_audit_and_field_selection",
    "test_repeatable_offline_output",
    "test_reference_cross_and_origins",
    "test_original_reproduces_minimized_extract",
}

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--full", action="store_true")
    args = parser.parse_args()
    suite = unittest.defaultTestLoader.discover(".")
    result = unittest.TextTestRunner().run(suite)
    unexpected = {test.id().split(".")[-1] for test, _ in result.skipped} - (
        set() if args.full else ARCHIVE
    )
    if unexpected or not result.wasSuccessful() or result.testsRun - len(result.skipped) < 70:
        raise SystemExit(f"Comprobación incompleta. Omisiones inesperadas {sorted(unexpected)}")
