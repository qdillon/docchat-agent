import subprocess
import sys

from tools._paths import is_path_safe


def run_doctests(path):
    result = subprocess.run(
        [sys.executable, '-m', 'doctest', '--verbose', path],
        capture_output=True, text=True,
    )
    return result.returncode, result.stdout + result.stderr


def doctests(path):
    if not is_path_safe(path):
        return f'Error: unsafe path: {path}'
    return run_doctests(path)[1]