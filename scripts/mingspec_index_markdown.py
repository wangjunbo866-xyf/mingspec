"""The small Markdown subset used by Ming Index, independent of Checker.read."""

import re
from urllib.parse import unquote


LIST = re.compile(r'(?:[-+*]|\d+[.)])\s+')
FENCE = re.compile(r'(`{3,}|~{3,})(.*)')
TICKS = re.compile(r'`+')
LINK = re.compile(
    r'(?<![!\\])\[([^][]*)\]\(\s*(<[^>]+>|(?:[^()\s]|\([^()\s]*\))+)'
    r'''(?:\s+(?:"[^"]*"|'[^']*'|\([^()]*\)))?\s*\)''')


def links(line):
    """Yield visible Markdown links, with local path fragments removed."""
    for match in LINK.finditer(line):
        target = match[2].strip('<>').split('#', 1)[0]
        if target and not re.match(r'^(?:[a-zA-Z][\w+.-]*:|//)', target):
            yield match, unquote(target)


def registration_rows(lines, shapes):
    """Join indented continuation text to its list item, never to a sibling."""
    row = 0
    while row < len(lines):
        first = row
        line = shapes[first].expandtabs(4)
        content = line.lstrip(' ')
        marker = LIST.match(content)
        row += 1
        if marker:
            column = len(line) - len(content) + marker.end()
            while row < len(lines):
                next_line = shapes[row].expandtabs(4)
                text = next_line.lstrip(' ')
                if (not text or len(next_line) - len(text) < column
                        or LIST.match(text) or text.startswith(('#', '|'))):
                    break
                row += 1
        yield first + 1, '\n'.join(lines[first:row]), '\n'.join(shapes[first:row])


def closing_ticks(lines, row, match):
    """Within a paragraph only an equally long run closes an inline span."""
    for end in range(row, len(lines)):
        if end != row and not lines[end].strip():
            break
        for close in TICKS.finditer(lines[end], match.end() if end == row else 0):
            if close[0] != match[0]:
                continue
            # Inside a same-line code span a trailing backslash is literal,
            # e.g. `build\output\`. A lone opener must still not consume an
            # escaped backtick in prose on a later line.
            if end == row:
                return end, close.end()
            start = close.start()
            while start and lines[end][start - 1] == '\\':
                start -= 1
            if (close.start() - start) % 2 == 0:
                return end, close.end()
    return None


def markdown_lines(raw, *, lists=False):
    """Keep original offsets in two views.

    Visible lines retain literal inline code for titles, IDs and field parsing.
    The second view masks it as well, so anchors and links inside code cannot
    affect discovery. Keyword searches always use the original body.
    """
    visible, structural = [], []
    fence = comment = inline = None
    parents = []
    for row, line in enumerate(raw):
        visible.append('')
        structural.append('')
        if fence:
            if fence[0].fullmatch(line.expandtabs(4)):
                fence = None
            continue
        if not comment and not inline:
            content = line.lstrip(' \t')
            if not content:
                continue
            indent = len(line[:len(line) - len(content)].expandtabs(4))
            if lists:
                while parents and indent < parents[-1]:
                    parents.pop()
            if indent >= (parents[-1] if parents else 0) + 4:
                continue
            marker = LIST.match(content) if lists else None
            if marker:
                parents.append(indent + marker.end())
                content = content[marker.end():]
            opening = FENCE.fullmatch(content)
            if opening and not (opening[1][0] == '`' and '`' in opening[2]):
                base = parents[-1] if parents else 0
                close = re.compile(r' {0,' + str(base + 3) + '}' + opening[1][0]
                                   + '{' + str(len(opening[1])) + r',}\s*')
                fence = close, row + 1
                continue

        # Process code and comments in source order. A comment delimiter in
        # code or a backtick inside a comment has no effect outside it.
        shown, shape = list(line), list(line)
        pos = 0
        while pos < len(line):
            if comment:
                end = line.find('-->', pos)
                stop = len(line) if end < 0 else end + 3
                shown[pos:stop] = shape[pos:stop] = ' ' * (stop - pos)
                if end >= 0:
                    comment = None
                pos = stop
            elif inline:
                stop = inline[1] if row == inline[0] else len(line)
                shape[pos:stop] = '\0' * (stop - pos)
                if pos == 0 and row != inline[2]:
                    shown[:stop] = '\0' * stop
                if row == inline[0]:
                    inline = None
                pos = stop
            elif line.startswith('<!--', pos):
                comment = row + 1
            elif line[pos] == '\\':
                pos += 2
            elif line[pos] == '`':
                run = TICKS.match(line, pos)
                pair = closing_ticks(raw, row, run)
                if pair:
                    inline = (*pair, row)
                else:
                    pos = run.end()
            else:
                pos += 1
        visible[-1] = ''.join(shown)
        structural[-1] = ''.join(shape)
    if fence or comment:
        raise ValueError('围栏代码或 HTML 注释未闭合', comment or fence[1])
    return visible, structural


LINK_OPEN = re.compile(r'\(\s*')
LINK_END = re.compile(r'''(?:\s+(?:"[^"]*"|'[^']*'|\([^()]*\)))?\s*\)''')


def destination(text, pos):
    """Return the destination range and the end of the optional title."""
    opening = LINK_OPEN.match(text, pos)
    if not opening:
        return None
    start = stop = opening.end()
    if text.startswith('<', start):
        start += 1
        stop = text.find('>', start)
        if stop == -1 or '\n' in text[start:stop]:
            return None
        close = LINK_END.match(text, stop + 1)
    else:
        depth = 0
        while stop < len(text) and not text[stop].isspace():
            if text[stop] == '\\' and text[stop + 1:stop + 2] in ('(', ')', '\\'):
                stop += 2
                continue
            if text[stop] == '(':
                depth += 1
            elif text[stop] == ')':
                if depth == 0:
                    break
                depth -= 1
            stop += 1
        if depth:
            return None
        close = LINK_END.match(text, stop)
    if close and stop > start:
        return start, stop, close.end()
    return None


def inline_links(visible, shape):
    """Return visible links with their line offsets and prose without destinations.

    Context accepts balanced brackets in labels. P1 map registration keeps
    its original syntax. Both views preserve offsets for inline code.
    """
    links, prose, stack = [], [], []
    row = end = 0
    for token in re.finditer(r'\\.|!\[|\[|\]|\n', shape):
        if token[0] == '\n':
            row += 1
        elif token.start() < end or token[0].startswith('\\'):
            continue
        elif token[0] != ']':
            stack.append((token, row))
        elif stack:
            opening, line = stack.pop()
            target = destination(shape, token.end())
            if not target:
                continue
            start, stop, after = target
            prose.append(shape[end:token.end()])
            prose.append('\n' * shape.count('\n', token.end(), after))
            end = after
            if opening[0] == '[':
                label = visible[opening.end():token.start()]
                links.append((line, label, visible[start:stop]))
                stack.clear()  # A link cannot contain another link.
    prose.append(shape[end:])
    return links, ''.join(prose)


def task_body(doc, task):
    """Scan paragraphs without joining separate list items, fields or code."""
    lines = doc['structural']
    first, limit = task['line'], task['end_line']
    while first < limit:
        if not lines[first].strip():
            first += 1
            continue
        end = first + 1
        while end < limit and lines[end].strip():
            text = lines[end].lstrip()
            if LIST.match(text) or text.startswith('#'):
                break
            end += 1
        links, prose = inline_links('\n'.join(doc['visible'][first:end]), '\n'.join(lines[first:end]))
        yield first + 1, links, prose.split('\n')
        first = end
