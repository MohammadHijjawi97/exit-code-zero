"""Do real gates let a failing test suite through? Each gate runs a passing and a failing suite, with the test command written four ways.
Run on Linux: python gates.py > gates.csv   (needs git, make, npm, pytest, pre-commit; the docker rows need docker and are skipped without it)"""
import csv, os, pathlib, shutil, subprocess, sys, tempfile

T = 'python -m pytest -p no:cacheprovider -q test_it.py'
WAYS = {
    'tests alone': T,
    'tests | tail -5': f'{T} | tail -5',
    'pipefail; tests | tail -5': f'set -o pipefail; {T} | tail -5',
    'save, shorten, keep the code': f's=0; {T} > /tmp/t.log 2>&1 || s=$?; tail -5 /tmp/t.log; exit $s',
}
ENV = {**os.environ, 'GIT_CONFIG_GLOBAL': '/dev/null', 'GIT_AUTHOR_NAME': 'a', 'GIT_AUTHOR_EMAIL': 'a@example.com', 'GIT_COMMITTER_NAME': 'a',
       'GIT_COMMITTER_EMAIL': 'a@example.com', 'npm_config_update_notifier': 'false'}


def sh(d, *a): return subprocess.run(a, cwd=d, env=ENV, capture_output=True, text=True)


def repo(d):
    sh(d, 'git', 'init', '-q', '-b', 'main'); sh(d, 'git', 'add', '-A'); sh(d, 'git', 'commit', '-qm', 'start')


def hook(d, name, cmd):
    p = d / '.git/hooks' / name; p.write_text(f'#!/bin/bash\n{cmd}\n'); p.chmod(0o755)


def pre_push(d, cmd):
    repo(d); bare = d.parent / 'remote.git'; sh(d, 'git', 'init', '-q', '--bare', str(bare)); sh(d, 'git', 'remote', 'add', 'origin', str(bare))
    hook(d, 'pre-push', cmd); sh(d, 'git', 'push', '-q', 'origin', 'main')
    return bool(sh(d, 'git', 'ls-remote', 'origin', 'main').stdout.strip())       # did the commit reach the remote?


def pre_commit_hook(d, cmd):
    repo(d); hook(d, 'pre-commit', cmd); a = sh(d, 'git', 'rev-parse', 'HEAD').stdout
    (d / 'new.txt').write_text('x'); sh(d, 'git', 'add', 'new.txt'); sh(d, 'git', 'commit', '-qm', 'change')
    return sh(d, 'git', 'rev-parse', 'HEAD').stdout != a                          # did the commit happen?


def pre_commit_tool(d, cmd):
    (d / 'check.sh').write_text(cmd + '\n')
    (d / '.pre-commit-config.yaml').write_text('repos:\n- repo: local\n  hooks:\n  - {id: t, name: t, language: system, entry: bash check.sh, pass_filenames: false, always_run: true}\n')
    repo(d); return sh(d, 'pre-commit', 'run', '--all-files').returncode == 0


def make(d, cmd):
    (d / 'Makefile').write_text('test:\n\t' + cmd.replace('$', '$$') + '\n'); return sh(d, 'make', 'test').returncode == 0


def npm(d, cmd):
    import json
    (d / 'package.json').write_text(json.dumps({'name': 'x', 'version': '1.0.0', 'scripts': {'test': cmd}})); return sh(d, 'npm', 'test', '--silent').returncode == 0


def actions_default(d, cmd):   # a `run:` step with no `shell:` key is started as: bash -e {0}
    (d / 's.sh').write_text(cmd + '\n'); return sh(d, 'bash', '-e', 's.sh').returncode == 0


def actions_bash(d, cmd):      # a `run:` step with `shell: bash` is started as: bash --noprofile --norc -eo pipefail {0}
    (d / 's.sh').write_text(cmd + '\n'); return sh(d, 'bash', '--noprofile', '--norc', '-eo', 'pipefail', 's.sh').returncode == 0


def python_check(d, cmd): return sh(d, sys.executable, '-c', f'import subprocess; subprocess.run({cmd!r}, shell=True, check=True)').returncode == 0


GATES = {'git pre-push hook': pre_push, 'git pre-commit hook': pre_commit_hook, 'pre-commit (the tool)': pre_commit_tool, 'make test': make, 'npm test': npm,
         'GitHub Actions step, default shell': actions_default, 'GitHub Actions step, shell: bash': actions_bash, 'Python subprocess.run(check=True)': python_check}

if __name__ == '__main__':
    w = csv.writer(sys.stdout, lineterminator='\n'); w.writerow(['gate', 'test command', 'passing suite', 'failing suite', 'verdict'])
    for g, f in GATES.items():
        for name, cmd in WAYS.items():
            r = []
            for bad in (0, 1):
                top = pathlib.Path(tempfile.mkdtemp()); d = top / 'p'; d.mkdir()
                (d / 'test_it.py').write_text(f'def test_a(): assert True\ndef test_b(): assert {not bad}\n')
                r.append(f(d, cmd)); shutil.rmtree(top, ignore_errors=True)
            v = 'right' if r == [True, False] else 'LETS THE FAILURE THROUGH' if r[1] else 'blocks a passing suite'
            w.writerow([g, name, *('let through' if x else 'blocked' for x in r), v])
