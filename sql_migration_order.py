"""Offline inventory of Flyway-style SQL migration filenames."""
from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import asdict, dataclass
from pathlib import Path

MIGRATION_RE = re.compile(r"^V(?P<version>\d+(?:\.\d+)*)__ (?P<description>[A-Za-z0-9][A-Za-z0-9_-]*)\.sql$", re.IGNORECASE | re.VERBOSE)

@dataclass
class Migration:
    file: str
    version: str

@dataclass
class Issue:
    file: str
    code: str
    version: str = ""

@dataclass
class Report:
    migrations: list[Migration]
    issues: list[Issue]

def _version_key(version: str) -> tuple[int, ...]:
    parts = [int(part) for part in version.split('.')]
    while len(parts) > 1 and parts[-1] == 0:
        parts.pop()
    return tuple(parts)

def audit_directory(directory: Path) -> Report:
    root = directory.resolve()
    sql_files = sorted((p for p in root.rglob('*') if p.is_file() and not p.is_symlink() and p.suffix.lower() == '.sql'), key=lambda p: p.as_posix().casefold())
    migrations: list[Migration] = []
    issues: list[Issue] = []
    seen: dict[tuple[int, ...], str] = {}
    for path in sql_files:
        relative = path.relative_to(root).as_posix()
        match = MIGRATION_RE.fullmatch(path.name)
        if not match:
            issues.append(Issue(relative, 'invalid_name'))
            continue
        version = match.group('version')
        key = _version_key(version)
        if key in seen:
            issues.append(Issue(relative, 'duplicate_version', version))
        else:
            seen[key] = relative
        migrations.append(Migration(relative, version))
    migrations.sort(key=lambda m: (_version_key(m.version), m.file.casefold()))
    issues.sort(key=lambda issue: (issue.file.casefold(), issue.code))
    return Report(migrations, issues)

def _render_json(value) -> str:
    rendered = json.dumps(value, ensure_ascii=False, indent=2)
    escaped = ''.join(
        f'\\u{ord(character):04x}' if 0xD800 <= ord(character) <= 0xDFFF else character
        for character in rendered
    )
    return escaped + '\n'

def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description='Inventory Flyway-style SQL migration filenames without reading SQL bodies.')
    parser.add_argument('directory', type=Path)
    args = parser.parse_args(argv)
    if not args.directory.is_dir():
        parser.error('directory must exist')
    try:
        report = audit_directory(args.directory)
    except OSError as exc:
        print(f'error: cannot scan directory ({exc.__class__.__name__})', file=sys.stderr)
        return 2
    print(_render_json(asdict(report)), end='')
    return 1 if report.issues else 0

if __name__ == '__main__':
    raise SystemExit(main())
