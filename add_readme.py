fence = chr(96) * 3
test_result = open('/tmp/test_result.txt', encoding='utf-8').read()
commit = open('/tmp/commit.txt', encoding='utf-8').read()

section = f"""
## Example agent edit

Problem: `total_with_tax` in `totals.py` added the tax rate to the sum instead of multiplying, so the doctest `total_with_tax([10, 20], 0.1)` returned 30.1 instead of 33.0.

This edit was made by calling the `write_file` tool directly because I couldn't get my API to work. I wrote the fix manually, and the tool wrote the file and made the commit.

Test result:

{fence}text
{test_result.rstrip()}
{fence}

Commit:

{fence}text
{commit.rstrip()}
{fence}
"""

with open('README.md', 'a', encoding='utf-8') as readme:
    readme.write(section)