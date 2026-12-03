"""Check relative document links inside a resolved project root."""
import argparse
import re
import sys
from pathlib import Path
from urllib.parse import unquote, urlsplit

sys.dont_write_bytecode = True
from portable_paths import check_paths

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('root', help='project root')
parser.add_argument('--check', choices=('documents', 'paths', 'all'), default='documents',
                    help='documents: links/headings; paths: portable text/commands; all: both')
parser.add_argument('--files', nargs='+', help='explicit root-relative Markdown files')
args = parser.parse_args()
try:
    root = Path(args.root).resolve()
    if not root.is_dir():
        raise ValueError('root is not a directory')
except (OSError, RuntimeError, ValueError) as error:
    parser.exit(1, 'Cannot read project root: ' + str(error) + '\n')
errors = []
count = 0
skipped_external = 0
historical_lines = 0

def confined_path(candidate, entry, kind):
    try:
        resolved = candidate.resolve()
    except (OSError, RuntimeError, ValueError) as error:
        errors.append(f"{entry.relative_to(root)}: cannot resolve {kind}: {error}")
        return None
    try:
        resolved.relative_to(root)
    except ValueError:
        errors.append(f"{entry.relative_to(root)}: {kind} outside root: {candidate}")
        return None
    return resolved

def machine_path(value):
    # Check both native and Windows forms on every host, after URL decoding.
    return (value.startswith(("/", "\\"))
            or re.match(r"^[A-Za-z]:", value) is not None
            or value.lower().startswith("file:"))

def prose(path):
    return re.sub(r"^(`{3,}|~{3,}).*?^\1[^\n]*$", "", path.read_text(encoding="utf-8"), flags=re.M | re.S)

def anchors(path):
    text = prose(path)
    found = set(re.findall(r'<a\s+(?:id|name)=[\"\']([^\"\']+)', text))
    seen = {}
    for heading in re.findall(r"^#{1,6}\s+(.+?)\s*#*\s*$", text, re.M):
        slug = re.sub(r"[^\w\- ]", "", heading.lower()).replace(" ", "-")
        n = seen.get(slug, 0)
        seen[slug] = n + 1
        found.add(slug + ("-" + str(n) if n else ""))
    return found

entries = []
if args.files:
    for name in args.files:
        if machine_path(name) or Path(name).suffix.lower() != '.md':
            errors.append('expected root-relative Markdown file: ' + name)
        else:
            entries.append(root / name)
else:
    entries = sorted(root.rglob('*.md'))
seen = set()
for entry in entries:
    if ".git" in entry.relative_to(root).parts:
        continue
    path = confined_path(entry, entry, "document")
    if path is None or path in seen:
        continue
    seen.add(path)
    count += 1
    try:
        if args.check in ('paths', 'all'):
            findings, retained = check_paths(path.read_text(encoding='utf-8'))
            historical_lines += retained
            errors.extend(f'{entry.relative_to(root)}:{line}: {message}'
                          for line, message in findings)
        if args.check == 'paths':
            continue
        text = prose(path)
    except (OSError, UnicodeError, ValueError) as error:
        errors.append(f"{entry.relative_to(root)}: cannot read document: {error}")
        continue
    for n, line in enumerate(text.splitlines(), 1):
        if re.match(r"^#{1,6}\s", line) and re.search(r"[\u3400-\u9fff]", line):
            errors.append(f"{entry.relative_to(root)}: Chinese heading: {line}")
    for link in re.findall(r"\[[^\]\n]*\]\(([^)]+)\)", text):
        value = link.strip().strip("<>")
        decoded = unquote(value)
        # urlsplit removes some control characters; reject them before classification.
        if any(ord(char) < 32 or ord(char) == 127 for char in decoded):
            errors.append(f"{entry.relative_to(root)}: invalid link: control character: {link!r}")
            continue
        try:
            url = urlsplit(value)
        except ValueError as error:
            errors.append(f"{entry.relative_to(root)}: invalid link: {link}: {error}")
            continue
        local_path = unquote(url.path)
        if machine_path(decoded) or (not url.scheme and machine_path(local_path)):
            errors.append(f"{entry.relative_to(root)}: local link must be relative: {link}")
            continue
        if url.scheme or url.netloc:
            skipped_external += 1
            continue
        target = confined_path(path.parent / local_path if local_path else path, entry, "target")
        if target is None:
            continue
        try:
            if not target.exists():
                errors.append(f"{entry.relative_to(root)}: missing target: {link}")
            elif url.fragment and target.is_file() and target.suffix.lower() == ".md" and unquote(url.fragment) not in anchors(target):
                errors.append(f"{entry.relative_to(root)}: missing anchor: {link}")
        except (OSError, UnicodeError, ValueError) as error:
            errors.append(f"{entry.relative_to(root)}: cannot read target: {link}: {error}")
if not count and args.check in ('paths', 'all'):
    errors.append('no Markdown documents checked')
if args.check == 'paths':
    print(f'Checked {count} Markdown documents: portable paths in prose and code; no target/link availability checks.')
else:
    print(f"Checked {count} Markdown documents: local links, anchors, English headings (outside fenced examples).")
    print(f"Skipped external links: {skipped_external} (not checked)")
if args.check in ('paths', 'all'):
    print(f'Historical path lines retained: {historical_lines} (explicit markers; not portability-verified)')
for error in errors:
    print(error)
print(f"Findings: {len(errors)}")
sys.exit(bool(errors))
