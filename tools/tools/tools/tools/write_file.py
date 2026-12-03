from tools.write_files import write_files


def write_file(path, contents=None, commit_message=None, diff=None):
    return write_files([{'path': path, 'contents': contents, 'diff': diff}],
                       commit_message)