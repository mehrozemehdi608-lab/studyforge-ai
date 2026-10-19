"""Local, redacted release audit. No uploads, commits, or network requests.

An allowlist manifest is an aid to review, not a guarantee of no sensitive data.
With --history, scan every reachable Git blob without printing matching values.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
SKIP = {'node_modules', 'dist', '__pycache__', '.pytest_cache', '.venv', '.python', '.git', '.audit', 'backups', '.vercel'}
PATTERNS = [
    re.compile(r'AIza[0-9A-Za-z_-]{35}'),
    re.compile(r'\b(?:ghp_|gho_|ghs_)[A-Za-z0-9]{36}\b'),
    re.compile(r'github_pat_[A-Za-z0-9_]{40,}'),
    re.compile(r'\bAKIA[A-Z0-9]{16}\b'),
    re.compile(r'-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----'),
    re.compile(r'''(?i)(?:api_key|secret|password|access_token)\s*[=:]\s*["']([A-Za-z0-9_./+-]{24,})["']'''),
]


def secret_lines(data):
    content = data.decode('utf-8', errors='replace')
    return sorted({content.count('\n', 0, match.start()) + 1 for pattern in PATTERNS for match in pattern.finditer(content)})


def private_path(name):
    path = Path(name)
    lower = path.name.lower()
    return (any(part in SKIP or part in {'uploads', 'storage', 'data', 'releases'} for part in path.parts)
            or (lower.startswith('.env') and lower != '.env.example')
            or lower.endswith(('.pdf', '.db', '.sqlite', '.sqlite3', '.pem', '.key', '.p12', '.pfx', '.log', '.zip'))
            or '.db-' in lower or '.sqlite-' in lower)


def candidates():
    paths = list(ROOT.glob('*.md'))
    paths += [ROOT / name for name in ('.gitignore', '.gitattributes', 'render.yaml', 'vercel.json', 'pyproject.toml', '.python-version', '.vercelignore')]
    for folder in ('backend/app', 'backend/tests', 'frontend/src', 'scripts', '.github', 'docs'):
        paths.extend((ROOT / folder).rglob('*'))
    for name in ('backend/.env.example', 'backend/requirements.txt', 'backend/requirements.lock.txt', 'backend/DEPENDENCIES.md',
                 'frontend/package.json', 'frontend/package-lock.json', 'frontend/tsconfig.json', 'frontend/vite.config.ts', 'frontend/index.html'):
        paths.append(ROOT / name)
    allowed = {'.py', '.ps1', '.sh', '.tsx', '.ts', '.css', '.md', '.json', '.html', '.yml', '.yaml', '.toml', '.txt', '.png', '.jpg', '.svg'}
    return sorted({p for p in paths if p.is_file() and not private_path(p.relative_to(ROOT))
                   and (p.suffix in allowed or p.name in {'.env.example', '.gitignore', '.gitattributes', '.python-version', '.vercelignore'})})


def git(*args, cwd=ROOT):
    return subprocess.run(['git', *args], cwd=cwd, capture_output=True, check=False)


def ignore_check():
    # Validate real Git semantics without initializing this user's workspace.
    probes = ['backend/.env', 'backend/.env.production', '.env.local', '.venv/secret.py', 'frontend/node_modules/a.js',
              'backend/studyforge.db', 'backend/private.sqlite3', 'uploads/lecture.PDF', 'notes/private.pdf',
              'backups/private.db', '.audit/screenshot.png', 'frontend/dist/index.html', 'releases/source.zip', 'private.key']
    with tempfile.TemporaryDirectory(prefix='studyforge-ignore-') as directory:
        temp = Path(directory)
        (temp / '.gitignore').write_bytes((ROOT / '.gitignore').read_bytes())
        init = git('init', '-q', cwd=temp)
        if init.returncode:
            return ['Unable to validate Git ignore rules']
        errors = [f'Ignore rule missing for {name}' for name in probes if git('check-ignore', '--no-index', name, cwd=temp).returncode != 0]
        if git('check-ignore', '--no-index', 'backend/.env.example', cwd=temp).returncode == 0:
            errors.append('Environment template must remain publishable')
        return errors


def audit(history=False):
    findings, manifest = [], []
    for path in candidates():
        relative = path.relative_to(ROOT).as_posix()
        if not path.resolve().is_relative_to(ROOT):
            findings.append({'path': relative, 'issue': 'Symlink outside workspace'})
            continue
        data = path.read_bytes()
        lines = secret_lines(data)
        if lines:
            findings.append({'path': relative, 'lines': lines, 'issue': 'Potential credential; value redacted'})
        if path.name == '.env.example':
            for number, line in enumerate(data.decode('utf-8-sig').splitlines(), 1):
                key, separator, value = line.partition('=')
                if separator and any(token in key.upper() for token in ('API_KEY', 'PASSWORD', 'SECRET', 'TOKEN')) and 'MAX_OUTPUT_TOKENS' not in key:
                    if value.strip() and not value.strip().startswith('<'):
                        findings.append({'path': relative, 'lines': [number], 'issue': 'Credential template is not blank/placeholder'})
        manifest.append({'path': relative, 'sha256': hashlib.sha256(data).hexdigest(), 'bytes': len(data)})
    repository = git('rev-parse', '--show-toplevel').returncode == 0
    tracked, commits, scanned_blobs = [], 0, 0
    if repository:
        tracked = git('ls-files', '-z').stdout.decode().split('\0')
        for name in filter(None, tracked):
            if private_path(name):
                findings.append({'path': name, 'issue': 'Private/local artifact tracked by Git'})
            path = ROOT / name
            if path.is_file() and secret_lines(path.read_bytes()):
                findings.append({'path': name, 'issue': 'Potential tracked credential; value redacted'})
        log = git('rev-list', '--all')
        commits = len(log.stdout.splitlines())
        if history:
            objects = git('rev-list', '--objects', '--all').stdout.splitlines()
            for row in objects:
                oid, _, name = row.partition(b' ')
                if not name:
                    continue
                label = name.decode(errors='replace')
                kind = git('cat-file', '-t', oid.decode())
                if kind.stdout.strip() != b'blob':
                    continue
                scanned_blobs += 1
                data = git('cat-file', 'blob', oid.decode()).stdout
                if private_path(label) or secret_lines(data):
                    findings.append({'path': label, 'object': oid.decode(), 'issue': 'Potential private artifact/credential in reachable history; value redacted'})
    return {'repository_present': repository, 'tracked_files': len(list(filter(None, tracked))), 'commits': commits,
            'history_blobs_scanned': scanned_blobs, 'history_review': 'not applicable: no repository' if not repository else ('reachable blobs scanned' if history else 'not scanned; use --history'),
            'ignore_errors': ignore_check(), 'findings': findings, 'manifest': manifest,
            'limitations': 'Heuristic patterns cannot prove absence of secrets, private text/images, unreachable commits, or un-fetched remote branches. Human publication review is still required.'}


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--history', action='store_true')
    parser.add_argument('--output', type=Path, default=ROOT / '.audit' / 'release-audit.json')
    args = parser.parse_args()
    report = audit(args.history)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({key: value for key, value in report.items() if key != 'manifest'}, indent=2))
    print(f"Manifest: {len(report['manifest'])} source files; report saved locally.")
    raise SystemExit(1 if report['findings'] or report['ignore_errors'] else 0)
