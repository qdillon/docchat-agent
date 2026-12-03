import os
import subprocess
import tempfile

import git

from tools._paths import is_path_safe
from tools.doctests import doctests

UNSUPPORTED_DIFF = ('rename', 'new file', 'deleted file', 'GIT binary',
                    'similarity', 'old mode', 'new mode', 'Binary files')


def _posix(path):
    return os.path.normpath(path).replace(os.sep, '/')


def _canonical_diff(path, diff):
    header, body, in_body = [], [], False
    for line in diff.splitlines(keepends=True):
        if not in_body and line.startswith('@@'):
            in_body = True
        (body if in_body else header).append(line)
    if not body:
        raise ValueError('diff contains no hunks')
    old = new = None
    for line in header:
        if line.startswith('--- '):
            old = line[4:].rstrip('\r\n').split('\t')[0]
        elif line.startswith('+++ '):
            new = line[4:].rstrip('\r\n').split('\t')[0]
        elif line.startswith(UNSUPPORTED_DIFF):
            raise ValueError('creation, deletion, rename and binary diffs are not supported')
    allowed = {path, f'a/{path}', f'b/{path}'}
    if old not in allowed or new not in allowed:
        raise ValueError(f'diff filenames do not match {path}')
    text = f'--- a/{path}\n+++ b/{path}\n' + ''.join(body)
    return text if text.endswith('\n') else text + '\n'


def _apply_patch(path, diff):
    if not os.path.isfile(path):
        raise ValueError(f'cannot patch {path}: file does not exist')
    try:
        with open(path, encoding='utf-8', newline='') as file:
            original = file.read()
    except UnicodeDecodeError:
        raise ValueError(f'cannot patch {path}: not UTF-8 text')
    canonical = _canonical_diff(path, diff)
    with tempfile.TemporaryDirectory() as folder:
        target = os.path.join(folder, path)
        os.makedirs(os.path.dirname(target), exist_ok=True)
        with open(target, 'w', encoding='utf-8', newline='') as file:
            file.write(original)
        result = subprocess.run(
            ['git', 'apply', '--recount', '--whitespace=nowarn', '-'],
            input=canonical.encode('utf-8'), cwd=folder, capture_output=True,
        )
        if result.returncode != 0:
            message = result.stderr.decode('utf-8', errors='replace').strip()
            raise ValueError(f'patch for {path} does not apply: {message}')
        with open(target, encoding='utf-8', newline='') as file:
            return file.read()


def write_files(files, commit_message):
    if not isinstance(commit_message, str) or not commit_message.strip():
        return 'Error: commit_message is required. No files were changed.'
    if not isinstance(files, list) or not files:
        return 'Error: files must be a non-empty list. No files were changed.'

    planned = []
    try:
        for entry in files:
            if not isinstance(entry, dict) or not isinstance(entry.get('path'), str):
                raise ValueError("each file needs a string 'path'")
            path = entry['path']
            if not is_path_safe(path):
                raise ValueError(f'unsafe path: {path}')
            has_contents = entry.get('contents') is not None
            has_diff = entry.get('diff') is not None
            if has_contents == has_diff:
                raise ValueError(f"{path}: provide exactly one of 'contents' or 'diff'")
            text = entry['contents'] if has_contents else _apply_patch(path, entry['diff'])
            if not isinstance(text, str):
                raise ValueError(f'{path}: contents must be a string')
            planned.append((path, text))
    except ValueError as error:
        return f'Error: {error}. No files were changed.'

    repo = git.Repo('.')
    for path, text in planned:
        folder = os.path.dirname(path)
        if folder:
            os.makedirs(folder, exist_ok=True)
        with open(path, 'w', encoding='utf-8', newline='') as file:
            file.write(text)
    repo.index.add([_posix(path) for path, _ in planned])
    repo.index.commit(f'[docchat] {commit_message}')

    reports = [f'== doctests for {path} ==\n{doctests(path)}'
               for path, _ in planned if path.endswith('.py')]
    summary = f'Wrote {len(planned)} file(s) and committed: [docchat] {commit_message}'
    return summary + ('\n\n' + '\n\n'.join(reports) if reports else '')