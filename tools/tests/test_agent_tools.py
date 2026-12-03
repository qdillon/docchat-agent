import json
import sys
from types import SimpleNamespace as NS
from unittest.mock import MagicMock, patch

import git
import pytest

import chat as chat_module
from tools.doctests import doctests
from tools.repair import repair
from tools.rm import rm
from tools.write_file import write_file
from tools.write_files import write_files

GOOD_PY = 'def add(a, b):\n    """\n    >>> add(1, 2)\n    3\n    """\n    return a + b\n'
BAD_PY = GOOD_PY.replace('return a + b', 'return a - b')


@pytest.fixture
def repo(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    git.Repo.init(tmp_path)
    return tmp_path


def commits():
    repository = git.Repo('.')
    return list(repository.iter_commits()) if repository.head.is_valid() else []


def test_write_utf8_and_single_commit(repo):
    write_file('notes.txt', 'héllo ✓\n', 'add notes')
    assert (repo / 'notes.txt').read_text(encoding='utf-8') == 'héllo ✓\n'
    assert [c.message.strip() for c in commits()] == ['[docchat] add notes']


def test_write_python_returns_report(repo):
    out = write_file('m.py', GOOD_PY, 'add m')
    assert 'passed' in out
    out = write_file('m.py', BAD_PY, 'break m')
    assert 'Failed example' in out


def test_batch_one_commit_and_all_reports(repo):
    out = write_files([{'path': 'a.py', 'contents': GOOD_PY},
                       {'path': 'sub/b.py', 'contents': BAD_PY},
                       {'path': 'c.txt', 'contents': 'x'}], 'batch')
    assert len(commits()) == 1
    assert '== doctests for a.py ==' in out
    assert '== doctests for sub/b.py ==' in out
    assert '== doctests for c.txt ==' not in out
    assert (repo / 'sub' / 'b.py').exists()


def test_unsafe_paths_rejected_everywhere(repo):
    for bad in ('../evil.txt', '/tmp/evil.txt'):
        assert 'Error' in write_file(bad, 'x', 'bad')
        assert 'Error' in doctests(bad)
        assert 'Error' in rm(bad)
    out = write_files([{'path': 'ok.txt', 'contents': 'x'},
                       {'path': '../evil.txt', 'contents': 'y'}], 'bad')
    assert 'Error' in out
    assert not (repo / 'ok.txt').exists()
    assert commits() == []


def test_doctests_pass_and_fail(repo):
    (repo / 'good.py').write_text(GOOD_PY)
    (repo / 'bad.py').write_text(BAD_PY)
    assert 'passed' in doctests('good.py')
    assert 'Failed example' in doctests('bad.py')


def test_rm_glob_and_empty_match(repo):
    write_files([{'path': 'a.tmp', 'contents': '1'},
                 {'path': 'b.tmp', 'contents': '2'},
                 {'path': 'keep.txt', 'contents': '3'}], 'seed')
    head = git.Repo('.').head.commit.hexsha
    rm('*.nope')
    assert git.Repo('.').head.commit.hexsha == head
    rm('*.tmp')
    assert not (repo / 'a.tmp').exists()
    assert not (repo / 'b.tmp').exists()
    assert (repo / 'keep.txt').exists()
    assert git.Repo('.').head.commit.message.strip() == '[docchat] rm *.tmp'
    assert len(commits()) == 2


def test_patch_success_multiple_hunks(repo):
    original = ''.join(f'line{i}\n' for i in range(1, 21))
    write_file('n.txt', original, 'seed')
    diff = ('--- a/n.txt\n+++ b/n.txt\n'
            '@@ -1,3 +1,3 @@\n line1\n-line2\n+LINE2\n line3\n'
            '@@ -18,3 +18,3 @@\n line18\n-line19\n+LINE19\n line20\n')
    write_file('n.txt', diff=diff, commit_message='patch')
    text = (repo / 'n.txt').read_text()
    assert 'LINE2\n' in text and 'LINE19\n' in text and 'line10\n' in text
    assert len(commits()) == 2


def test_patch_mismatch_changes_nothing(repo):
    write_file('n.txt', 'first\nold\nlast\n', 'seed')
    head = git.Repo('.').head.commit.hexsha
    bad = '--- a/n.txt\n+++ b/n.txt\n@@ -1,3 +1,3 @@\n first\n-WRONG\n+new\n last\n'
    out = write_files([{'path': 'new.txt', 'contents': 'n'},
                       {'path': 'n.txt', 'diff': bad}], 'p')
    assert 'Error' in out
    assert not (repo / 'new.txt').exists()
    assert (repo / 'n.txt').read_text() == 'first\nold\nlast\n'
    assert git.Repo('.').head.commit.hexsha == head


def test_patch_wrong_filename_rejected(repo):
    write_file('n.txt', 'first\nold\nlast\n', 'seed')
    diff = '--- a/other.txt\n+++ b/other.txt\n@@ -1,3 +1,3 @@\n first\n-old\n+new\n last\n'
    assert 'Error' in write_file('n.txt', diff=diff, commit_message='p')
    assert (repo / 'n.txt').read_text() == 'first\nold\nlast\n'


def reply(content=None, tool_calls=None, dump=None):
    message = MagicMock(content=content, tool_calls=tool_calls)
    message.model_dump.return_value = dump
    return MagicMock(choices=[MagicMock(message=message)])


def test_write_file_round_trip(repo):
    args = json.dumps({'path': 'x.txt', 'contents': 'hi\n', 'commit_message': 'add x'})
    call = NS(id='call_1', function=NS(name='write_file', arguments=args))
    request = {'role': 'assistant', 'tool_calls': [
        {'id': 'call_1', 'type': 'function',
         'function': {'name': 'write_file', 'arguments': args}}]}
    client = MagicMock()
    client.chat.completions.create.side_effect = [
        reply(tool_calls=[call], dump=request),
        reply(content='Done', dump={'role': 'assistant', 'content': 'Done'}),
    ]
    with patch.object(chat_module, 'Groq', return_value=client):
        conversation = chat_module.Chat()
        assert conversation.send_message('write x') == 'Done'
    roles = [m['role'] for m in conversation.messages]
    assert roles == ['user', 'assistant', 'tool', 'assistant']
    assert conversation.messages[2]['tool_call_id'] == 'call_1'
    assert (repo / 'x.txt').read_text() == 'hi\n'
    assert git.Repo('.').head.commit.message.strip() == '[docchat] add x'


def test_tool_exception_becomes_tool_error(repo):
    call = NS(id='c1', function=NS(name='rm', arguments=json.dumps({'path': 'x'})))
    client = MagicMock()
    client.chat.completions.create.side_effect = [
        reply(tool_calls=[call], dump={'role': 'assistant', 'tool_calls': []}),
        reply(content='ok', dump={'role': 'assistant', 'content': 'ok'}),
    ]
    boom = MagicMock(side_effect=git.exc.GitCommandError('git', 1))
    with patch.object(chat_module, 'Groq', return_value=client), \
            patch.dict(chat_module.functions, {'rm': boom}):
        conversation = chat_module.Chat()
        conversation.send_message('go')
    assert conversation.messages[2]['content'].startswith('Tool error:')


def test_startup_outside_repo_stops_before_model(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(sys, 'argv', ['chat', 'hello'])
    with patch.object(chat_module, 'Groq') as groq, pytest.raises(SystemExit):
        chat_module.main()
    groq.assert_not_called()
    assert 'Git' in capsys.readouterr().out


def test_startup_in_subdirectory_fails(repo, monkeypatch):
    (repo / 'sub').mkdir()
    monkeypatch.chdir(repo / 'sub')
    assert chat_module.in_git_root() is False


def test_agents_md_loaded_through_cat(repo):
    (repo / 'AGENTS.md').write_text('Run doctests.\n')
    conversation = chat_module.Chat()
    conversation.load_instructions()
    assert 'Run doctests.' in conversation.messages[0]['content']
    (repo / 'AGENTS.md').unlink()
    other = chat_module.Chat()
    other.load_instructions()
    assert other.messages == []


class FakeChat:
    def __init__(self, path, new_text):
        self.path = path
        self.new_text = new_text
        self.calls = 0

    def send_message(self, text):
        self.calls += 1
        if self.new_text is not None:
            with open(self.path, 'w') as file:
                file.write(self.new_text)


def test_repair_already_passing_makes_no_model_call(repo):
    (repo / 'm.py').write_text(GOOD_PY)
    fake = FakeChat('m.py', None)
    assert repair(fake, 'm.py') is True
    assert fake.calls == 0


def test_repair_fixes_code(repo):
    (repo / 'm.py').write_text(BAD_PY)
    fake = FakeChat('m.py', GOOD_PY)
    assert repair(fake, 'm.py') is True
    assert fake.calls == 1


def test_repair_zero_rounds_and_no_edit(repo):
    (repo / 'm.py').write_text(BAD_PY)
    fake = FakeChat('m.py', None)
    assert repair(fake, 'm.py', max_rounds=0) is False
    assert fake.calls == 0
    assert repair(fake, 'm.py', max_rounds=2) is False
    assert fake.calls == 2


def test_repair_detects_test_tampering_and_restores(repo):
    (repo / 'm.py').write_text(BAD_PY)
    cheat = BAD_PY.replace('    3\n', '    -1\n')
    fake = FakeChat('m.py', cheat)
    assert repair(fake, 'm.py') is False
    assert (repo / 'm.py').read_text() == BAD_PY