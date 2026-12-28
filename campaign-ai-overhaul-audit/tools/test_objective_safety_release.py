#!/usr/bin/env python3
"""Run the historical attack-pressure probes against the patched ZIP, not source.

Requires Python+lupa and the fetched 5657294 git object (or --test-source).
The historical ZIP had a combined diagnostic-menu refactor absent from its
checked-in tests. Add CoopDiagnosticMode=2 to their existing diagnostic stubs;
no production code or gameplay assertions are altered.
"""
import argparse
from pathlib import Path
import subprocess
import sys
import tempfile
import types
import unittest
import zipfile

ROOT = Path(__file__).resolve().parents[2]
COMMIT = '5657294d4d991de8c3b552c9d6dd59c03f9e95c9'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--test-source', type=Path)
    parser.add_argument('--archive', type=Path,
                        default=ROOT / 'downloads/Campaign_AI_Overhaul-bonus-factory-engineers-test.zip')
    args = parser.parse_args()
    source = args.test_source.read_text() if args.test_source else subprocess.check_output(
        ['git', 'show', f'{COMMIT}:campaign-ai-overhaul-audit/tests/test_attack_pressure.py'], cwd=ROOT).decode()
    count = source.count('CoopAIDiagnostics=2')
    assert count, 'Historical diagnostic stub not found'
    source = source.replace('CoopAIDiagnostics=2', 'CoopAIDiagnostics=2,CoopDiagnosticMode=2')
    print(f'Archive: {args.archive}; historical probes: {COMMIT}', flush=True)
    print(f'Diagnostic-stub compatibility adaptation: {count} replacements', flush=True)
    with tempfile.TemporaryDirectory() as tmp:
        with zipfile.ZipFile(args.archive) as archive:
            # This is a test runner, so accept only safe mod files from the ZIP.
            for name in archive.namelist():
                path = Path(name)
                if path.is_absolute() or '..' in path.parts or not name.startswith('Coop_AI_Mod/'):
                    raise ValueError(f'Unexpected archive path: {name}')
            archive.extractall(tmp)
        probes = types.ModuleType('test_source_probes')
        probes.ROOT = Path(tmp)
        sys.modules['test_source_probes'] = probes
        module = types.ModuleType('historical_attack_pressure_probes')
        exec(compile(source, '5657294/test_attack_pressure.py', 'exec'), module.__dict__)
        result = unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromModule(module))
    return 0 if result.wasSuccessful() else 1


if __name__ == '__main__':
    sys.exit(main())
