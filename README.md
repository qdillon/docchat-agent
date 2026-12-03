# Docchat: a starting point for Project 4

This is our Project 3 solution. You can use it instead of your own code for
[Project 4](https://csci40.rtealwitter.com/projects/04_agents/project.html).
It has the chat loop, conversation history, and the calculate, ls, cat, and grep
tools. You'll add the editing tools and Git commits in Project 4.

Open this folder in VS Code and publish it as a new repository named `docchat-agent`.
Activate a Python 3.11+ environment, then run:

```bash
python -m pip install -r requirements.txt
python -m pip install -e .
python -m pytest --doctest-modules chat.py tools
python demo.py
chat
```

The tests and demo work without an API key. In `chat`, try `/ls .` or
`/calculate "6 * 7"`. To ask the model a question, copy `.env.example` to `.env`
and replace the placeholder with your Groq key. Keep `.env` out of Git; the
included `.gitignore` handles that.

Start with `Chat.send_message` in `chat.py`: it sends the conversation, executes
requested tools, and returns their results to the model. The `functions` dictionary
and `tool_specs` list connect those requests to the functions in `tools/`.
`tools/safe.py` contains the shared path check you'll reuse for your editing tools.

Follow the Project 4 page to create your `agent-work` branch and add `gitpython`.
Install the finished project in this same environment so the `chat` command uses
your changes.
Trying:
    total_with_tax([10, 20], 0.1)
Expecting:
    33.0
ok
1 items had no tests:
    totals
1 items passed all tests:
   1 tests in totals.total_with_tax
1 tests in 2 items.
1 passed and 0 failed.
Test passed.
commit 3b0506ba17aaea253f64cfc884c0af478552b4ab
Author: Quinn Dillon <qdillon29@cmc.edu>
Date:   Wed Dec 2 20:20:54 2026 -0800

    [docchat] fix total_with_tax
---
 totals.py | 2 +-
 1 file changed, 1 insertion(+), 1 deletion(-)

diff --git a/totals.py b/totals.py
index c585b49..d5ae5a0 100644
--- a/totals.py
+++ b/totals.py
@@ -4,4 +4,4 @@ def total_with_tax(prices, tax_rate):
     >>> total_with_tax([10, 20], 0.1)
     33.0
     """
-    return round(sum(prices) + tax_rate, 2)
+    return round(sum(prices) * (1 + tax_rate), 2)
\ No newline at end of file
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