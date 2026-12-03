"""A terminal assistant that can read files and run local tools."""
import argparse
import json
import os
import shlex
import subprocess
import sys

import git
from dotenv import load_dotenv
from groq import Groq
from tools.calculate import calculate
from tools.ls import ls
from tools.cat import cat
from tools.grep import grep
from tools.doctests import doctests
from tools.write_file import write_file
from tools.write_files import write_files
from tools.rm import rm

functions = {
    'calculate': calculate, 'ls': ls, 'cat': cat, 'grep': grep,
    'doctests': doctests, 'write_file': write_file,
    'write_files': write_files, 'rm': rm,
}
TOOL_ERRORS = (KeyError, ValueError, TypeError, OSError,
               subprocess.SubprocessError, git.exc.GitError)
tool_specs = [
    {'type': 'function', 'function': {
        'name': 'calculate', 'description': 'Evaluate an arithmetic expression.',
        'parameters': {'type': 'object', 'properties': {
            'expression': {'type': 'string'}}, 'required': ['expression']}}},
    {'type': 'function', 'function': {
        'name': 'ls', 'description': 'List a folder inside the working directory.',
        'parameters': {'type': 'object', 'properties': {'path': {'type': 'string'}}}}},
    {'type': 'function', 'function': {
        'name': 'cat', 'description': 'Read a UTF-8 text file.',
        'parameters': {'type': 'object', 'properties': {
            'path': {'type': 'string'}}, 'required': ['path']}}},
    {'type': 'function', 'function': {
        'name': 'grep', 'description': 'Find matching lines in files selected by a glob.',
        'parameters': {'type': 'object', 'properties': {
            'regex': {'type': 'string'}, 'path': {'type': 'string'}},
            'required': ['regex', 'path']}}},
    {'type': 'function', 'function': {
        'name': 'doctests',
        'description': 'Run verbose doctests on a Python file and return the full report.',
        'parameters': {'type': 'object', 'properties': {
            'path': {'type': 'string'}}, 'required': ['path']}}},
    {'type': 'function', 'function': {
        'name': 'write_file',
        'description': 'Write a UTF-8 file, or apply a unified diff instead of contents, '
                       'then commit. Returns the doctest report for Python files.',
        'parameters': {'type': 'object', 'properties': {
            'path': {'type': 'string'}, 'contents': {'type': 'string'},
            'commit_message': {'type': 'string'}, 'diff': {'type': 'string'}},
            'required': ['path', 'commit_message']}}},
    {'type': 'function', 'function': {
        'name': 'write_files',
        'description': 'Write or patch several files in one commit. Returns doctest '
                       'reports for every Python file.',
        'parameters': {'type': 'object', 'properties': {
            'files': {'type': 'array', 'items': {'type': 'object', 'properties': {
                'path': {'type': 'string'}, 'contents': {'type': 'string'},
                'diff': {'type': 'string'}}, 'required': ['path']}},
            'commit_message': {'type': 'string'}},
            'required': ['files', 'commit_message']}}},
    {'type': 'function', 'function': {
        'name': 'rm',
        'description': 'Delete files matching a path or glob and commit the deletion.',
        'parameters': {'type': 'object', 'properties': {
            'path': {'type': 'string'}}, 'required': ['path']}}},
]


class Chat:
    """Keep the history, including tool requests and results.

    >>> Chat().messages
    []
    >>> from unittest.mock import MagicMock, patch
    >>> reply = MagicMock(content='Ready', tool_calls=None)
    >>> reply.model_dump.return_value = {'role': 'assistant', 'content': 'Ready'}
    >>> client = MagicMock()
    >>> client.chat.completions.create.return_value.choices = [MagicMock(message=reply)]
    >>> conversation = Chat()
    >>> with patch(__name__ + '.Groq', return_value=client):
    ...     conversation.send_message('Hello')
    'Ready'
    >>> conversation.messages
    [{'role': 'user', 'content': 'Hello'}, {'role': 'assistant', 'content': 'Ready'}]
    """

    def __init__(self):
        """Start an empty conversation; see the class example."""
        self.messages = []

    def load_instructions(self):
        """Add AGENTS.md, read through the cat tool, when the file exists."""
        if os.path.isfile('AGENTS.md'):
            text = functions['cat']('AGENTS.md')
            self.messages.append({
                'role': 'system',
                'content': f'Instructions from AGENTS.md:\n{text}',
            })

    def send_message(self, text):
        """Run tool requests until the model answers; see the class example."""
        load_dotenv()
        client = Groq()
        self.messages.append({'role': 'user', 'content': text})
        while True:
            completion = client.chat.completions.create(
                model=os.getenv('GROQ_MODEL', 'openai/gpt-oss-20b'),
                messages=self.messages, tools=tool_specs,
            )
            message = completion.choices[0].message
            self.messages.append(message.model_dump(exclude_none=True))
            if not message.tool_calls:
                return message.content
            for call in message.tool_calls:
                try:
                    arguments = json.loads(call.function.arguments)
                    result = functions[call.function.name](**arguments)
                except TOOL_ERRORS as error:
                    result = f'Tool error: {error}'
                self.messages.append({
                    'role': 'tool', 'tool_call_id': call.id, 'content': str(result),
                })


def in_git_root():
    """Return True when the current directory is the root of a Git working tree."""
    try:
        top = subprocess.run(
            ['git', 'rev-parse', '--show-toplevel'],
            capture_output=True, text=True, check=True,
        ).stdout.strip()
    except (subprocess.CalledProcessError, FileNotFoundError):
        return False
    return os.path.realpath(top) == os.path.realpath(os.getcwd())


def repl(chat=None):
    """Run manual commands without an API key, or send questions to the model.

    >>> from unittest.mock import patch
    >>> with patch('builtins.input', side_effect=['/calculate "6 * 7"', EOFError]):
    ...     repl()
    42
    >>> with patch('builtins.input', side_effect=KeyboardInterrupt):
    ...     repl()
    """
    chat = chat or Chat()
    try:
        while True:
            text = input('chat> ')
            if text.startswith('/'):
                name, *arguments = shlex.split(text[1:])
                try:
                    result = functions[name](*arguments)
                except TOOL_ERRORS as error:
                    result = f'Tool error: {error}'
                print(result)
                chat.messages.append({'role': 'user', 'content': text})
                chat.messages.append({'role': 'assistant', 'content': str(result)})
            else:
                print(chat.send_message(text))
    except (EOFError, KeyboardInterrupt):
        return


def main():
    """Support one question on the command line or an interactive session.

    >>> import sys
    >>> from unittest.mock import patch
    >>> with patch.object(sys, 'argv', ['chat']), patch(__name__ + '.in_git_root',
    ...         return_value=True), patch(__name__ + '.repl') as loop:
    ...     main()
    ...     loop.assert_called_once()
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('message', nargs='?')
    args = parser.parse_args()
    if not in_git_root():
        print('Error: run chat from the root of a Git working tree.')
        sys.exit(1)
    chat = Chat()
    chat.load_instructions()
    if args.message:
        print(chat.send_message(args.message))
    else:
        repl(chat)


if __name__ == '__main__':
    main()