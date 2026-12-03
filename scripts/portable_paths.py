"""Detect machine-bound paths without executing commands or rewriting history."""
import re
from urllib.parse import unquote, urlsplit


BEGIN = re.compile(r'<!-- mingspec:historical-paths begin: (.+?) -->')
END = '<!-- mingspec:historical-paths end -->'
# Deliberately bounded patterns: system paths and neutral placeholders are not
# evidence of a dependency on the author's machine. URLs are removed first.
PERSONAL = re.compile(
    r'(?<![\w/])(?:'
    r'/(?:home|Users)/[^\s/<>${}`\"\x27]+'
    r'|/mnt/[a-zA-Z]/Users/[^\s/<>${}`\"\x27]+'
    r'|/root(?:/|(?=[\s`\"\x27]|$))'
    r'|[a-zA-Z]:[\\/]'
    r'|\\\\[^\s\\]+\\[^\s\\]+'
    r'|//[^\s/]+/[^\s/]+'
    r'|file:/+)'
    , re.IGNORECASE)
# Preserve file URIs and single-letter Windows drives for detection. Other
# protocol URLs (including template hosts) are not local filesystem paths.
REMOTE = re.compile(r'\b(?!file:)[a-z][a-z0-9+.-]+://[^\s`\"\x27]*', re.IGNORECASE)


def active_lines(text):
    """Mask fenced and inline code, retaining newlines for diagnostics."""
    lines, fence = [], None
    for line in text.splitlines():
        mark = re.match(r'^ {0,3}(`{3,}|~{3,})(.*)$', line)
        if fence:
            if re.fullmatch(r' {0,3}' + re.escape(fence[0]) +
                            '{' + str(fence[1]) + r',}\s*', line):
                fence = None
            lines.append('')
        elif mark and (mark[1][0] != '`' or '`' not in mark[2]):
            fence = (mark[1][0], len(mark[1]))
            lines.append('')
        else:
            lines.append(line)
    # Code spans can cross lines within a paragraph, not Markdown block
    # boundaries. An escaped opening backtick is literal text.
    result, block = [], []

    def flush():
        value = '\n'.join(block)
        tokens = list(re.finditer(r'`+', value))
        masked = list(value)
        index = 0
        while index < len(tokens):
            opening = tokens[index]
            prefix = value[:opening.start()]
            slashes = len(prefix) - len(prefix.rstrip('\\'))
            closing = next((i for i in range(index + 1, len(tokens))
                            if tokens[i][0] == opening[0]), None)
            if slashes % 2 or closing is None:
                index += 1
                continue
            for pos in range(opening.start(), tokens[closing].end()):
                if masked[pos] != '\n':
                    masked[pos] = ' '
            index = closing + 1
        if block:
            result.extend(''.join(masked).split('\n'))
            block.clear()

    for line in lines:
        boundary = re.match(r'^ {0,3}(?:#{1,6}\s|>|[-+*]\s|\d+[.)]\s|<!--|[-*_]{3,}\s*$)', line)
        if not line.strip() or boundary:
            flush()
        block.append(line)
        if not line.strip() or re.match(r'^ {0,3}(?:#{1,6}\s|<!--)', line):
            flush()
    flush()
    return result


def check_paths(text):
    """Return (line-numbered findings, number of retained historical path lines)."""
    findings, retained = [], 0
    historical = None
    for number, (line, visible) in enumerate(zip(text.splitlines(), active_lines(text)), 1):
        stripped = visible.strip()
        if stripped:
            begin = BEGIN.fullmatch(stripped)
            if begin and begin[1].strip():
                if historical is not None:
                    findings.append((number, 'nested historical-paths marker'))
                else:
                    historical = number
                continue
            if stripped == END:
                if historical is None:
                    findings.append((number, 'unmatched historical-paths end'))
                historical = None
                continue
            if stripped.startswith('<!-- mingspec:historical-paths'):
                findings.append((number, 'invalid historical-paths marker; reason required'))
                continue
            # History permits raw paths, never active absolute Markdown links.
            links = re.findall(r'\[[^\]\n]*\]\(([^)]+)\)', visible)
            definition = re.match(r'^ {0,3}\[[^\]]+\]:\s*(?:<([^>]+)>|(\S+))', visible)
            if definition:
                links.append(definition[1] or definition[2])
            for link in links:
                value = unquote(link.strip().strip('<>'))
                try:
                    parsed = urlsplit(value)
                    absolute = (value.startswith(('/', '\\')) or
                                re.match(r'^[A-Za-z]:', value) or
                                parsed.scheme.lower() == 'file')
                except ValueError:
                    absolute = True
                if absolute:
                    findings.append((number, 'local link must be relative: ' + link))

        value = REMOTE.sub('', unquote(line))
        if PERSONAL.search(value):
            if historical is not None:
                retained += 1
            else:
                findings.append((number, 'personal or machine-specific path; use a project-relative '
                                 'entry or runtime configuration'))
    if historical is not None:
        findings.append((historical, 'unclosed historical-paths block'))
    return findings, retained
