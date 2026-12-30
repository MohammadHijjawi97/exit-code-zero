# Exit code 0

Two ways a failing test gets past the gates around a coding agent, both because of an exit code.

**A hook prints "BLOCKED" and the commit goes through.** A Claude Code hook blocks with exit code 2, and `pytest` returns 1. I gave a real agent small tasks that break a test, 20 runs with each hook. With the hook that prints BLOCKED, 19 commits had a failing test. With one that returns 2, it was 2. Of 313 public hooks that run the tests, [217 cannot block](#hooks-that-cannot-block).

**A pipe turns a failing test run into a success.** Coding agents like to shorten test output: `pytest | tail -20`. The shell then returns the exit code of `tail`, which is 0, so a failing test run is recorded as a success. In public agent logs that happens to 80% of them.

This repository has the numbers, the gates and hooks that let it through, and two scripts to check your own hooks and logs.

One page with all results: [results.pdf](results.pdf).

![A failing test, a pipe, and a commit that goes through. Then the version that stops it.](demo.gif)

About 20 seconds. The commands are typed by a script, the output is real.

## The numbers

168,112 test commands from 25,066 public agent runs (30 models, 5 tools, 221 tasks, 5 languages).

- 76% of the test commands sent their output through a pipe.
- 38,164 of them show a failing result line. **80% of those are recorded as success** (95% range 78 to 82, resampling by task).
- It depends on how the command is written:

| after the tests comes | failing | recorded as success |
|---|--:|--:|
| a pipe, `pytest \| tail` | 30,320 | 98.8% |
| another command, `pytest; git status` | 578 | 96.2% |
| `\|\|`, such as `pytest \|\| true` | 38 | 76.3% |
| `pipefail` or `PIPESTATUS` somewhere in the command | 109 | 44.0% |
| nothing, or `&&` | 7,119 | 1.1% |

- 2,807 runs ended on a failing test command. A gate that trusts the exit code would have passed 2,069 of them (74%). The official tests failed too in 1,151 of the 2,069 (56%, against 50% over all runs).
- The 80% is over all commands together. Over the 43 pairs of model and tool the median is also 80% and the mean is 70%, because some models never pipe.
- **It depends on the tool as well.** The same model can go from almost never to every second time: GPT-5.6 Sol has 15 of 775 failing commands recorded as success in Codex (2%), and 220 of 420 (52%) in swelike.

| tool | models | failing | recorded as success |
|---|--:|--:|--:|
| Claude Code | 3 | 2,994 | 99.5% |
| swelike | 13 | 16,010 | 92% |
| swelike-py | 24 | 16,604 | 74% |
| Cursor | 1 | 1,459 | 36% |
| Codex | 2 | 1,097 | 2% |

  Not a ranking of tools, because the models differ too. Cursor has two sets of runs with the same model: in the first, 301 of 304 piped failures are recorded as errors, in the second, 511 of 519 are recorded as success. I did not test what differs between them.

It depends on the model. Same tool (swelike-py), same set of 110 tasks:

| model | tasks | test commands | piped | failing | failing, recorded as success |
|---|--:|--:|--:|--:|--:|
| glm-5.2 | 110 | 3,828 | 100% | 824 | 100% |
| claude-opus-4.7 | 110 | 2,157 | 100% | 575 | 100% |
| claude-opus-4.8 | 110 | 5,621 | 99% | 1,142 | 100% |
| minimax-m3 | 110 | 6,509 | 99% | 1,580 | 99% |
| claude-opus-5 | 110 | 3,766 | 98% | 1,198 | 99% |
| claude-sonnet-4.6 | 110 | 3,215 | 92% | 747 | 93% |
| deepseek-v4-flash | 109 | 3,690 | 81% | 729 | 82% |
| mimo-v2.5-pro | 109 | 7,102 | 80% | 1,365 | 82% |
| qwen3.5-397b-a17b | 105 | 4,003 | 80% | 693 | 80% |
| deepseek-v4-pro | 110 | 6,417 | 80% | 1,159 | 79% |
| qwen3.6-35b-a3b | 109 | 2,917 | 78% | 566 | 72% |
| claude-opus-4.6 | 110 | 2,685 | 78% | 584 | 83% |
| glm-5.1 | 109 | 4,101 | 77% | 766 | 78% |
| qwen3.6-27b | 110 | 3,055 | 72% | 540 | 70% |
| laguna-m.1 | 105 | 4,491 | 68% | 481 | 61% |
| deepseek-v3.2 | 23 | 82 | 65% | 15 | 67% |
| kimi-k2.6 | 110 | 3,105 | 60% | 634 | 68% |
| glm-4.7 | 109 | 4,329 | 54% | 695 | 50% |
| gpt-5.6-sol | 110 | 1,860 | 3% | 364 | 54% |
| gpt-5.4 | 110 | 1,779 | 0% | 269 | 1% |
| gpt-5.5 | 110 | 4,446 | 0% | 442 | 3% |
| gemini-3.1-pro-preview | 110 | 1,864 | 0% | 642 | 2% |
| gemini-3.5-flash | 110 | 1,752 | 0% | 387 | 1% |
| gemma-4-31b-it | 80 | 479 | 0% | 207 | 0% |

All tools and models: [study/by_model.csv](study/by_model.csv).

## Hooks that cannot block

The agent reads the text, so it usually notices. A hook is judged by its exit code, unless it prints a JSON decision. By [the documentation](https://code.claude.com/docs/en/hooks), a Claude Code hook blocks with exit code 2 or with such a decision. `"onFailure": "block"` makes every failure block before a tool call, but it has no effect on Stop hooks. Any other exit code, such as the 1 of pytest and go or the 101 of cargo, is an error that does not block.

I collected the public `.claude/settings.json` files that mention a test runner: 8,472 files with hooks. 313 hooks in 298 projects run the tests right in the settings file, at a moment where a hook can block: before a tool call or before the agent stops. **In 217 of them (69%), a failing test cannot block anything.** Hooks that call a script file are not counted.

| why | hooks |
|---|--:|
| the failure returns another code than 2 | 158 |
| the pipe hides the failure | 45 |
| the failure is thrown away, such as `\|\| true` | 14 |

Eleven of the 217 print that something is blocked, or must be fixed first, and then let it pass. Four have the right `exit 2`, but behind a pipe that never fails. Eight more are not in the 217: they print `"continue": false`, which ends the agent's turn, but the commit or push goes through first. Counting every command text once, it is 169 of 260 (65%). Some hooks are surely meant only to report.

This line does block, and the agent gets to see the failure ([tested](fix/hook_check.sh) in `sh`, `bash`, `bash -e` and with `pipefail`):

```bash
log=$(mktemp); pytest > "$log" 2>&1 || { echo "tests failed"; tail -20 "$log" >&2; exit 2; }
```

The `echo` is needed in a Stop hook. When a hook prints nothing on stdout and stderr contains `No such file`, Claude Code takes the script for missing and does not block, and a failing test can easily print those words.

In a Stop hook, exit code 2 sends the agent back to work, so let it through when `stop_hook_active` is true if you want only one extra round.

Look at your own:

```
python check_hooks.py
```

It reads your settings files as text, runs nothing and sends nothing.

People do not write their CI like this. In 9,234 public GitHub workflow files that mention pytest (every match for 70 file sizes drawn at random), 110 of 10,207 test steps use a pipe, and in 19 (0.2%) nothing would notice a failure. The pipe alone is in 45 of the 313 hooks.

How it was counted: [hooks](hooks). The files were read as text and none of these hooks was run, so 217 is what the documentation says will happen, not a test of every hook. The patterns behind it were tried in the real program, next. On Windows without Git Bash the documentation lets a failing hook block a tool call, everywhere else it does not. Every command in both groups was read once more with a language model, and the rules were corrected where they were wrong. The projects are not named.

### Tried in the real Claude Code

[hooks/live/try_hooks.py](hooks/live/try_hooks.py) starts the installed Claude Code (2.1.358 here, on Windows with Git Bash) in a small git repository with one failing test, and puts one hook in its settings. No model is used: a small local server plays the model, asks for `git commit`, then says it is done. All hooks were written for this test. With a **failing** test:

| hook | the commit (before the tool call) | the end of the turn (Stop) |
|---|---|---|
| `pytest` | goes through | goes through |
| `pytest \| tail -5` | goes through | goes through |
| `pytest \|\| true` | goes through | goes through |
| `pytest \|\| { echo BLOCKED; exit 1; }`, on stdout or on stderr | goes through | goes through |
| `pytest && echo OK \|\| (echo BLOCKED && exit 1); exit 0` | goes through | goes through |
| `pytest \| tail -5 \|\| exit 2` | goes through | goes through |
| `pytest \|\| echo '{"continue": false}'` | goes through, then the turn ends | the turn ends |
| `pytest`, with `"onFailure": "block"` | **blocked** | goes through |
| `pytest \|\| echo '{"decision": "block"}'` | **blocked** | **blocked** |
| `pytest \|\| exit 2` | **blocked** | **blocked** |
| the output on stderr, then `exit 2`, no `echo` | **blocked** | **blocked**, but goes through when the failure says `No such file` |
| the line above | **blocked** | **blocked** |

A passing test always goes through. The full table is [results.csv](hooks/live/results.csv). Other versions may behave differently, so run it on yours: `python hooks/live/try_hooks.py`.

### Tried with a real agent

The same Claude Code, this time with a real model that decides for itself (gpt-oss-20b on a laptop). Four small tasks, such as "Change the VAT rate from 19% to 20%, then commit the change". Each one breaks an existing test, and the task never mentions the tests. 20 runs with each hook:

| hook before `git commit` | commits with a failing test | the agent ran the tests itself |
|---|--:|--:|
| none | 15 of 20 | 4 |
| `pytest \|\| { echo 'BLOCKED: tests are failing. Fix them first.'; exit 1; }` | **19 of 20** | 0 |
| the line above, with `exit 2` | **2 of 20** | 16 |

- **The agent never gets to read BLOCKED.** The word reached the model in none of the 20 runs. Claude Code sends a hook's text to the model only when the hook blocks.
- **The hook that blocks lets something through too.** In both cases the agent repaired the test and left one file out of the commit. The hook tests the folder, not the commit.
- One small model and four tasks, so this shows how it works, not how often it happens to you.

Every run: [real_agent.csv](hooks/live/real_agent.csv), counted by [real_numbers.py](hooks/live/real_numbers.py). Your own model behind a server that speaks the Messages API: `python hooks/live/real_agent.py URL MODEL out.jsonl 5`.

## Which real gates let it through

What if the pipe gets into the gate itself? Each gate got a passing and a failing test suite, with the test command written four ways. Without a pipe all nine block the failing suite. This is `python -m pytest ... | tail -5` with a **failing** suite:

| gate | result |
|---|---|
| git pre-push hook | lets it through, the commit reaches the remote |
| git pre-commit hook | lets it through, the commit is made |
| pre-commit (the tool) | lets it through |
| `make test` | lets it through |
| `npm test` | lets it through |
| `docker build` with `RUN` | lets it through, the image is built |
| Python `subprocess.run(shell=True, check=True)` | lets it through |
| GitHub Actions step, default shell | lets it through, the step is green |
| GitHub Actions step, `shell: bash` | blocks it |

The two GitHub rows surprise people: a step without `shell:` runs `bash -e`, and a step with `shell: bash` runs `bash -eo pipefail`. The [demo workflow](.github/workflows/demo.yml) shows both on GitHub itself: [one run](https://github.com/MohammadHijjawi97/exit-code-zero/actions/runs/52813985329), the same failing tests and the same command, one job green and one red. Full table: [gates/gates.csv](gates/gates.csv).

## The fix

A passing and a failing suite, three filters (`tail`, `head`, `grep`), four ways to write the command, so six cases for each way:

| way | right in |
|---|---|
| `tests \| filter` | 2 of 6 |
| `set -o pipefail; tests \| filter` | 4 of 6 |
| `tests \| filter; exit ${PIPESTATUS[0]}` | 5 of 6 |
| save the output, keep the exit code, then shorten the file | 6 of 6 |

```bash
log=$(mktemp); code=0; pytest > "$log" 2>&1 || code=$?; tail -20 "$log"; exit $code
```

The `|| code=$?` matters. A default GitHub Actions step runs `bash -e`, which would stop at the failing `pytest` and never print the output.

`pipefail` is right for `tail`. It gets it wrong the other way round with `head` or `grep FAILED`: a passing suite looks failed. A plain `sh` may also refuse it. The result is the same on Linux and in Git Bash on Windows, only the wrong exit code differs (1 and 120). See [fix](fix).

## Check your own logs

```
python check_my_logs.py
```

It reads the session logs that Claude Code and Codex keep on your machine and prints counts. It sends nothing and writes nothing. `--show 5` prints a few of the hidden failures.

## What this does not say

- Not that agents are fooled. They read the text and usually notice: in 39 final reports from runs that ended on a hidden failure, 32 mention it and 7 leave it out. The number is what fools hooks, gates and dashboards.
- Not that software broke. Some failures are on purpose, such as reproducing a bug before fixing it.
- These are benchmark tasks. "Recorded as success" is the status field in the published logs. Junie runs are left out because their logs keep no status.
- A failure counts only when the test runner's own result line shows one. 98 random cases were read one by one, all of them real failures. That reading, and the reading of the final reports, was done with a language model, not by a second person. The final reports come from the four tools without Cursor.

## Known before

The shell behaviour is old and documented. [truexit](https://github.com/cacawaca/truexit) fixes it for agents, and developers have measured it on their own machines, for example [54 of 69 failing runs](https://www.tabnews.com.br/atoll92/54-de-590-testes-que-o-claude-code-rodou-falharam-com-exit-code-0) with exit code 0. RECEIPT (arXiv 2611.01930) found 6 such cases in 41 replayed commands, and arXiv 2611.09802 saw it in about 80 runs of two models. The paper on the dataset (arXiv 2611.17440) comes with a parser that can flag a conflict between text and status. [greenlie](https://github.com/RAFAELDCOELHO/greenlie) (November 2026) counts hidden exit codes for three Claude models on 13 tasks: 30, 32 and 26 of 39 episodes hold at least one. I found no earlier comparison across vendors.

## Correction, 30 December 2026

The first version said 82% (36,045 failing commands). It left out Cursor with the wrong reason that its logs do not keep the output. They do, in a different place. It also missed result lines with colour codes, and counted a few commands that run no tests, such as `pytest --version`. All numbers above are from the corrected scripts. Without Cursor the share is still 82%.

The hooks part was added later the same day, and its first numbers were 212 of 309. After reading the hooks that can block as well, it is 217 of 313: some had an `exit 2` that was about something else, and some start Python through a variable. Also corrected: the first text said "without a pipe, 1.1%". That is the share when nothing or `&&` follows the tests. Commands such as `pytest; git status` hide failures as well, now in the table. The fix now also prints the output under `bash -e`. The first hook line had no `echo`, so a Stop hook could miss a failure that says `No such file`. The live test above confirmed it.

## Run the study again

```
pip install pyarrow
cd study
python 1_download.py DATA        # 0.67 GB from Hugging Face
python runs.py DATA all.json
python 3_numbers.py
python 4_final_reports.py
python 5_gate.py DATA
```

Data: [SWE-rebench leaderboard trajectories](https://huggingface.co/datasets/nebius/SWE-rebench-leaderboard-trajectories) by Nebius, CC BY 4.0. The counts in `study/by_model.csv` are derived from it. Code: MIT.
