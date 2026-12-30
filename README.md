# Exit code 0

Coding agents like to shorten test output: `pytest | tail -20`. The shell then returns the exit code of `tail`, which is 0, so a failing test run is recorded as a success. This repository measures how often that happens, shows which real gates it gets past, and gives you a way to check your own logs.

One page with all results: [results.pdf](results.pdf).

## The numbers

163,937 test commands from 24,031 public agent runs (29 models, 221 tasks, 5 languages).

- 77% of the test commands sent their output through a pipe.
- 36,045 of them show a failing result line. **82% of those are recorded as success** (95% range 80 to 84, resampling by task).
- With a pipe 99.8% of the failures are recorded as success. Without one, 1.1%.
- 2,703 runs ended on a failing test command. A gate that trusts the exit code would have passed 2,032 of them (75%).

It depends on the model. Same tool (swelike-py), same set of 110 tasks:

| model | tasks | test commands | piped | failing | failing, recorded as success |
|---|--:|--:|--:|--:|--:|
| glm-5.2 | 110 | 3,834 | 100% | 806 | 100% |
| claude-opus-4.7 | 110 | 2,163 | 100% | 571 | 100% |
| claude-opus-4.8 | 110 | 5,643 | 99% | 1,119 | 100% |
| minimax-m3 | 110 | 6,549 | 99% | 1,534 | 99% |
| claude-opus-5 | 110 | 3,784 | 98% | 1,152 | 99% |
| claude-sonnet-4.6 | 110 | 3,232 | 92% | 729 | 93% |
| deepseek-v4-flash | 109 | 3,703 | 81% | 718 | 82% |
| mimo-v2.5-pro | 109 | 7,122 | 80% | 1,316 | 83% |
| qwen3.5-397b-a17b | 105 | 4,013 | 80% | 656 | 80% |
| deepseek-v4-pro | 110 | 6,434 | 80% | 1,126 | 79% |
| qwen3.6-35b-a3b | 109 | 2,919 | 78% | 542 | 72% |
| claude-opus-4.6 | 110 | 2,690 | 78% | 574 | 83% |
| glm-5.1 | 109 | 4,104 | 77% | 753 | 78% |
| qwen3.6-27b | 110 | 3,066 | 73% | 528 | 71% |
| laguna-m.1 | 105 | 4,499 | 68% | 470 | 61% |
| deepseek-v3.2 | 23 | 82 | 65% | 15 | 67% |
| kimi-k2.6 | 110 | 3,113 | 60% | 612 | 68% |
| glm-4.7 | 109 | 4,353 | 54% | 666 | 50% |
| gpt-5.6-sol | 110 | 1,879 | 4% | 354 | 55% |
| gpt-5.5 | 110 | 4,474 | 1% | 430 | 3% |
| gpt-5.4 | 110 | 1,789 | 1% | 261 | 2% |
| gemini-3.1-pro-preview | 110 | 1,867 | 0% | 602 | 2% |
| gemini-3.5-flash | 110 | 1,761 | 0% | 368 | 1% |
| gemma-4-31b-it | 80 | 485 | 0% | 198 | 0% |

All tools and models: [study/by_model.csv](study/by_model.csv).

## Which real gates let it through

Each gate got a passing and a failing test suite, with the test command written four ways. `python -m pytest ... | tail -5` with a **failing** suite:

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

The two GitHub rows surprise people: a step without `shell:` runs `bash -e`, and a step with `shell: bash` runs `bash -eo pipefail`. The [gates workflow](.github/workflows/gates.yml) shows both on GitHub itself. Full table: [gates/gates.csv](gates/gates.csv).

## The fix

A passing and a failing suite, three filters (`tail`, `head`, `grep`), four ways to write the command, so six cases for each way:

| way | right in |
|---|---|
| `tests \| filter` | 2 of 6 |
| `set -o pipefail; tests \| filter` | 4 of 6 |
| `tests \| filter; exit ${PIPESTATUS[0]}` | 5 of 6 |
| save the output, keep the exit code, then shorten the file | 6 of 6 |

```bash
log=$(mktemp); pytest > "$log" 2>&1; code=$?; tail -20 "$log"; exit $code
```

`pipefail` gets it wrong the other way round: with `head` or `grep FAILED` a passing suite looks failed. The result is the same on Linux and in Git Bash on Windows, only the wrong exit code differs (1 and 120). See [fix](fix).

## Check your own logs

```
python check_my_logs.py
```

It reads the session logs that Claude Code and Codex keep on your machine and prints counts. It sends nothing and writes nothing. `--show 5` prints a few of the hidden failures.

## What this does not say

- Not that agents are fooled. They read the text and usually notice: in 39 final reports from runs that ended on a hidden failure, 32 mention it and 7 leave it out. The number is what fools hooks, gates and dashboards.
- Not that software broke. Some failures are on purpose, such as reproducing a bug before fixing it.
- These are benchmark tasks. "Recorded as success" is the status field in the published logs. Cursor and Junie runs are left out because their logs do not keep the output.
- A failure counts only when the test runner's own result line shows one. 66 random cases were read one by one, all of them real failures. That reading, and the reading of the final reports, was done with a language model, not by a second person.

## Known before

The shell behaviour is old and documented. [truexit](https://github.com/cacawaca/truexit) fixes it for agents, and developers have measured it on their own machines. RECEIPT (arXiv 2611.01930) found 6 such cases in 41 replayed commands, and arXiv 2611.09802 saw it in about 80 runs of two models. The paper on the dataset (arXiv 2611.17440) comes with a parser that can flag a conflict between text and status. I found no earlier comparison across models.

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
