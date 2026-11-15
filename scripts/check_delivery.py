"""Check deterministic repository/document references, not product correctness."""
import ast
from pathlib import Path
import re
import subprocess
import sys


ROOT = Path(__file__).resolve().parent.parent


def main():
    contract = (ROOT / 'docs/course-contract/REQUIREMENTS.md').read_text()
    required = set(re.findall(r'^### (FP-[A-Z]+-\d+):', contract, re.MULTILINE))
    readme = (ROOT / 'README.md').read_text()
    mapped = re.findall(r'^\| (FP-[A-Z]+-\d+) \|', readme, re.MULTILINE)
    errors = []
    if set(mapped) != required or len(mapped) != len(required):
        errors.append('README must map every official requirement ID exactly once')
    references = re.findall(r'(tests/[\w/]+\.py)::(test_\w+)', readme)
    for file, name in references:
        path = ROOT / file
        if not path.is_file():
            errors.append(f'Missing test file: {file}')
            continue
        nodes = ast.walk(ast.parse(path.read_text()))
        if not any(isinstance(node, ast.FunctionDef) and node.name == name for node in nodes):
            errors.append(f'Missing named test: {file}::{name}')
    for path in ROOT.glob('tests/**/test_*.py'):
        for node in ast.walk(ast.parse(path.read_text())):
            if isinstance(node, ast.FunctionDef) and node.name.startswith('test_') and len(node.body) == 1 and isinstance(node.body[0], ast.Pass):
                errors.append(f'Placeholder test: {path.relative_to(ROOT)}::{node.name}')
    for name in ['Dockerfile', 'INSTALL.md', 'SPEC.md', 'docs/DEMO.md', 'docs/VERIFICATION.md', 'recruit/migrations/0001_initial.py', '.github/ISSUE_TEMPLATE/audit_bug_report.yml', '.github/labels.yml']:
        if not (ROOT / name).is_file():
            errors.append(f'Missing deliverable: {name}')
    if '--require-clean' in sys.argv:
        status = subprocess.check_output(['git', 'status', '--porcelain'], cwd=ROOT, text=True)
        if status.strip():
            errors.append('Git worktree is not clean')
    if errors:
        print('\n'.join(errors), file=sys.stderr)
        return 1
    print(f'Document structure: {len(required)} requirement IDs, {len(references)} named test references; no placeholder tests.')
    print('This check does not establish runtime behavior, public submission or official grades.')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
