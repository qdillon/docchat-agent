import glob
import os

import git

from tools._paths import is_path_safe


def _posix(path):
    return os.path.normpath(path).replace(os.sep, '/')


def rm(path):
    if not is_path_safe(path):
        return f'Error: unsafe path: {path}'
    matches = [m for m in sorted(glob.glob(path, recursive=True)) if os.path.isfile(m)]
    if not matches:
        return f'No files matched {path}; nothing changed.'
    repo = git.Repo('.')
    tracked = {name for name, _stage in repo.index.entries}
    tracked_matches = [_posix(m) for m in matches if _posix(m) in tracked]
    for match in matches:
        if _posix(match) not in tracked:
            os.remove(match)
    if tracked_matches:
        repo.index.remove(tracked_matches, working_tree=True)
        repo.index.commit(f'[docchat] rm {path}')
    return f'Deleted {len(matches)} file(s): ' + ', '.join(matches)
