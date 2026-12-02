"""Section-level diff of two haproxy.cfg texts.

Both texts are normalised the same way: comments and blank lines dropped, whitespace
collapsed, section headers reduced to "<type> <name>". A bare "defaults" compares
equal to "defaults unnamed_defaults_<n>", the name dataplaneapi gives an anonymous
section when it rewrites the file; any other defaults name is part of the key. A
"from <name>" on a frontend/backend/listen header is kept as a line of that section
so a change of defaults inheritance is detected (except "from unnamed_defaults_<n>").
Lines inside a section are compared as a multiset, since dataplaneapi reorders
keywords when it rewrites the file. Individual keywords dataplaneapi rewrites in its
own canonical form are normalised by _normalise_line before comparison.
"""
import re

SECTION_RE = re.compile(r'^(global|defaults|frontend|backend|listen|userlist|resolvers|peers|cache|program|ring|http-errors|mailers)(?:\s+(\S+))?(?:\s+from\s+(\S+))?\s*$')
UNNAMED_DEFAULTS_RE = re.compile(r'^unnamed_defaults_\d+$')

# Options of the "cookie" keyword that take one argument; everything else is a flag.
COOKIE_VALUED = {'domain', 'maxidle', 'maxlife', 'attr'}
DENY_RE = re.compile(r'^(http-request|http-response) deny\b')


def _normalise_line(line):
    """Rewrite keywords dataplaneapi reorders or trims into one canonical form.

    cookie: the options after the name are order-independent in HAProxy and
    dataplaneapi writes them in its own order, so they are sorted (keeping each
    valued option with its argument).
    http-request/http-response deny with an errorfile: HAProxy takes the status
    from the file and ignores deny_status/status, and dataplaneapi drops it, so it
    is dropped here too.
    """
    tokens = line.split(' ')
    if tokens[0] == 'cookie' and len(tokens) > 2:
        groups, i = [], 2
        while i < len(tokens):
            if tokens[i] in COOKIE_VALUED and i + 1 < len(tokens):
                groups.append(tokens[i] + ' ' + tokens[i + 1])
                i += 2
            else:
                groups.append(tokens[i])
                i += 1
        return ' '.join(tokens[:2] + sorted(groups))
    if DENY_RE.match(line) and ' errorfile ' in line:
        return re.sub(r' (?:deny_status|status) \d+(?= )', '', line, count=1)
    return line


def _sections(text):
    out, key = {}, None
    for raw in text.splitlines():
        line = re.sub(r'\s+', ' ', raw.split('#', 1)[0] if not raw.lstrip().startswith('#') else '').strip()
        if not line:
            continue
        m = SECTION_RE.match(line)
        if m:
            kind, name, parent = m.group(1), m.group(2), m.group(3)
            if kind == 'global' or (kind == 'defaults' and (not name or UNNAMED_DEFAULTS_RE.match(name))):
                key = kind
            else:
                key = f'{kind} {name}'
            out.setdefault(key, [])
            if parent and not UNNAMED_DEFAULTS_RE.match(parent):
                out[key].append(f'from {parent}')
            continue
        if key is not None:
            out[key].append(_normalise_line(line))
    return out


def _multiset_diff(desired, live):
    d, l = list(desired), list(live)
    for x in list(d):
        if x in l:
            d.remove(x)
            l.remove(x)
    return d, l  # (missing from live, extra in live)


def haproxy_cfg_diff(desired_text, live_text):
    want, have = _sections(desired_text), _sections(live_text)
    result = {'create': [], 'delete': [], 'modify': {}, 'unchanged': []}
    for key in sorted(set(want) | set(have)):
        if key not in have:
            result['create'].append(key)
        elif key not in want:
            result['delete'].append(key)
        else:
            add, remove = _multiset_diff(want[key], have[key])
            if add or remove:
                result['modify'][key] = {'add': add, 'remove': remove}
            else:
                result['unchanged'].append(key)
    result['in_sync'] = not (result['create'] or result['delete'] or result['modify'])
    return result


class FilterModule(object):
    def filters(self):
        return {'haproxy_cfg_diff': haproxy_cfg_diff}
