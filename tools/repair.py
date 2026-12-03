import ast
import collections
import doctest
import os

from tools._paths import is_path_safe
from tools.doctests import run_doctests


def _examples(path):
    with open(path, encoding='utf-8') as file:
        tree = ast.parse(file.read())
    found = collections.Counter()
    parser = doctest.DocTestParser()
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            docstring = ast.get_docstring(node, clean=False)
            if docstring:
                for example in parser.get_examples(docstring):
                    key = (example.source, example.want, example.exc_msg,
                           repr(sorted(example.options.items())))
                    found[key] += 1
    return found


def _preserved(original, path):
    if not os.path.isfile(path):
        return False
    try:
        current = _examples(path)
    except (OSError, SyntaxError, UnicodeDecodeError, ValueError):
        return True
    return all(current[key] >= count for key, count in original.items())


def repair(chat, path, max_rounds=5):
    if not is_path_safe(path) or not os.path.isfile(path):
        return False
    status, report = run_doctests(path)
    if status == 0:
        return True
    original = _examples(path)
    for _ in range(max_rounds):
        with open(path, 'rb') as file:
            before = file.read()
        chat.send_message(
            f'The doctests in {path} are failing. Fix the code, not the tests. '
            f'Do not change or remove any doctest example.\n\n'
            f'Failure report:\n{report}')
        if not _preserved(original, path):
            with open(path, 'wb') as file:
                file.write(before)
            return False
        status, report = run_doctests(path)
        if status == 0:
            return True
    return False
  
