#!/usr/bin/env python3
# ruff: noqa: I001
"""
Run every PsyPACT Python suite in its own process and return non-zero if any suite failed.

Separate processes keep one suite's handlers package from being imported by the next suite.
Coverage from those processes is combined when a report is requested.
"""

import os
import subprocess
import sys
import webbrowser
from argparse import ArgumentParser
from pathlib import Path

import pytest

from coverage import Coverage

# Get the absolute path to the backend directory
APP_DIR = Path(__file__).parent.parent.absolute()

# Define the test directories to include
TEST_DIRS = (
    'lambdas/python/common',
    'lambdas/python/applicants-lambdas',
    'lambdas/python/cognito-backup',
    'lambdas/python/compact-configuration',
    'lambdas/python/custom-resources',
    'lambdas/python/data-events',
    'lambdas/python/disaster-recovery',
    'lambdas/python/migration',
    'lambdas/python/provider-data-v1',
    'lambdas/python/search',
    'lambdas/python/staff-user-pre-token',
    'lambdas/python/staff-users',
    '.',  # CDK tests
    # Exclude Authorize.net tests, since special dependencies make that runtime different
    # 'lambdas/python/purchases',
)


def _suite_pythonpath(test_dir: str) -> str | None:
    """PsyPACT common has to come before common-python so this app's cc_common wins."""
    parts: list[str] = []
    if test_dir != 'lambdas/python/common' and 'python' in test_dir:
        parts.append(str(APP_DIR / 'lambdas/python/common'))
    assembled = APP_DIR.parent / 'common-python' / '.assembled'
    if assembled.is_dir():
        parts.append(str(assembled))
    existing = os.environ.get('PYTHONPATH')
    if existing:
        parts.append(existing)
    if not parts:
        return None
    return os.pathsep.join(parts)


def _assemble_common_python() -> None:
    assemble = APP_DIR.parent / 'common-python' / 'bin' / 'assemble_runtime.py'
    if assemble.is_file():
        subprocess.run([sys.executable, str(assemble)], check=True)


def run_tests(args):
    # Each directory gets its own interpreter. One pytest process keeps the
    # first suite's handlers package, so later directories import the wrong code.
    _assemble_common_python()
    exit_code = 0
    pytest_args = ['tests', '--tb=short', '-W', 'ignore']
    if args.verbose > 0:
        pytest_args.append(f'-{"v" * args.verbose}')

    for test_dir in TEST_DIRS:
        dir_path = APP_DIR / test_dir
        if not dir_path.exists():
            sys.stdout.write(f'Warning: Directory {dir_path} does not exist, skipping\n')
            continue

        tests_dir = dir_path / 'tests'
        if not tests_dir.exists():
            sys.stdout.write(f'Warning: Tests directory {tests_dir} does not exist, skipping\n')
            continue

        sys.stdout.write('\n' + '=' * 80 + '\n')
        sys.stdout.write(f'Running tests in {test_dir}\n')
        sys.stdout.write('=' * 80 + '\n')
        sys.stdout.flush()

        env = os.environ.copy()
        pythonpath = _suite_pythonpath(test_dir)
        if pythonpath is not None:
            env['PYTHONPATH'] = pythonpath

        if args.report:
            command = [
                sys.executable,
                '-m',
                'coverage',
                'run',
                '--parallel-mode',
                f'--rcfile={APP_DIR / ".coveragerc"}',
                '-m',
                'pytest',
                *pytest_args,
            ]
        else:
            command = [sys.executable, '-m', 'pytest', *pytest_args]

        # The command is this interpreter plus fixed pytest arguments, not caller input.
        test_result = subprocess.run(command, cwd=dir_path, env=env, check=False).returncode  # noqa: S603

        # Exit code 5 means the tests directory has no test modules. Several
        # lambdas only re-export shared handlers, so that is not a failure.
        # Keep going after a real failure so one run reports every directory.
        if test_result == pytest.ExitCode.NO_TESTS_COLLECTED:
            sys.stdout.write(f'No tests in {test_dir}\n')
        elif test_result != 0 and exit_code == 0:
            exit_code = test_result

    return exit_code


def main():
    parser = ArgumentParser(description='Run every PsyPACT Python suite')
    parser.add_argument('--report', action='store_true', help='Generate HTML coverage report')
    parser.add_argument('--open-report', action='store_true', help='Open HTML coverage report after generation')
    parser.add_argument('--fail-under', type=float, default=90, help='Fail if coverage is under this percentage')
    parser.add_argument('--verbose', '-v', action='count', default=0, help='Increase verbosity')
    args = parser.parse_args()

    exit_code = run_tests(args)

    # Generate coverage report if requested
    if args.report:
        sys.stdout.write('\nGenerating coverage report...\n')
        cov = Coverage(config_file=APP_DIR / '.coveragerc')
        cov.combine(strict=False)
        cov.html_report()

        if args.open_report:
            # Open the coverage report
            report_path = APP_DIR / 'coverage' / 'index.html'
            webbrowser.open(f'file://{report_path}')

        # Check coverage against threshold
        sys.stdout.write('\nCalculating coverage...\n')
        coverage_percent = cov.report()
        if coverage_percent < args.fail_under:
            sys.stdout.write(
                f'Coverage {coverage_percent:.2f}% is below the required threshold of {args.fail_under:.2f}%\n'
            )
            exit_code = 1

    if exit_code > 0:
        sys.stdout.write('\n================= TESTS FAILED =================\n')
    return exit_code


if __name__ == '__main__':
    sys.exit(main())
