#!/usr/bin/env python3
"""GitHub runs this repository on Python 3.11. Two things differ on newer versions
and pass unnoticed on a newer local install, so this looks for both:

  * f-strings that reuse their own quote, or hold a backslash or comment in a
    field. Legal from 3.12, a SyntaxError on 3.11. This broke the site check on
    2 January 2027.
  * sum() of floats, which adds with error compensation from 3.12. The pages are
    rebuilt with the 3.11 behaviour and must come out the same.

    python scripts/check_py311.py         (on 3.11 itself there is nothing to find)
"""
import builtins
import glob
import hashlib
import io
import os
import re
import sys
import tokenize

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
plain = lambda s: s.lstrip('rRbBfFuU')


def faults(src):
    stack, out = [], set()
    for t in tokenize.generate_tokens(io.StringIO(src).readline):
        kind = tokenize.tok_name[t.type]
        clash = lambda q: any(q == o or len(o) == 1 and q[0] == o for o in stack)
        if kind == 'FSTRING_START':
            if clash(plain(t.string)):
                out.add((t.start[0], 'reuses the outer quote'))
            stack.append(plain(t.string))
        elif kind == 'FSTRING_END':
            stack.pop()
        elif stack and kind == 'STRING':
            q = plain(t.string)
            if clash(q[:3] if q[:3] in ('"""', "'''") else q[0]):
                out.add((t.start[0], 'reuses the outer quote'))
            if '\\' in t.string:
                out.add((t.start[0], 'backslash in a field'))
        elif len(stack) > 1 and kind == 'FSTRING_MIDDLE' and '\\' in t.string:
            out.add((t.start[0], 'backslash in a field'))
        elif stack and kind == 'COMMENT':
            out.add((t.start[0], 'comment in a field'))
    return sorted(out)


def snapshot():
    out = {}
    for pat in ('*.html', '*/*.html', '*.xml', '*.txt', 'assets/*', 'data/*'):
        for p in glob.glob(os.path.join(ROOT, pat)):
            if os.path.isfile(p):
                with open(p, 'rb') as f:
                    out[os.path.relpath(p, ROOT)] = hashlib.sha256(f.read()).hexdigest()
    return out


def main():
    if sys.version_info < (3, 12):
        print('running on', sys.version.split()[0], '- nothing to emulate')
        return 0
    bad = [(f, *x) for f in sorted(glob.glob(os.path.join(HERE, '*.py')) + glob.glob(os.path.join(ROOT, 'quantmedia-research', '**', '*.py'), recursive=True)) for x in faults(open(f, encoding='utf-8').read())]
    import html
    import check_page_code
    for page, i, code in check_page_code.blocks():
        bad += [(f'{page} example {i}', *x) for x in faults(html.unescape(re.sub(r'\0', '', code)))]
    for f, line, why in bad:
        print(f'FAIL {os.path.relpath(f, ROOT) if os.path.isabs(f) else f}:{line} {why}')
    before = snapshot()

    def simple(values, start=0):
        for v in values:
            start = start + v
        return start
    real, builtins.sum = builtins.sum, simple
    try:
        import build_pages
        build_pages.main()
    finally:
        builtins.sum = real
    changed = [k for k, v in snapshot().items() if before.get(k) != v]
    for k in changed:
        print('FAIL', k, 'differs when sum() works as it does on Python 3.11')
    print(f'{len(bad)} syntax and {len(changed)} arithmetic differences from Python 3.11')
    return 1 if bad or changed else 0


if __name__ == '__main__':
    sys.path.insert(0, HERE)
    sys.exit(main())
