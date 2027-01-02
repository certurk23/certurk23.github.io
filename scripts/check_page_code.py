#!/usr/bin/env python3
"""Run every Python example printed on the site.

Extracts each code block from the built pages, strips the highlighting and runs
it in an empty temporary directory. A block that only defines functions passes if
it executes; a block that prints must finish without an error. Blocks that need
the network are fed the local copy of the file they ask for.

    python scripts/check_page_code.py      (needs numpy, pandas, scipy)
"""
import glob
import html
import os
import re
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BLOCKS = re.compile(r'<div class="code-body"><pre>(.*?)</pre>|<div class="qm-formula">(.*?)</div>|<pre class="q-code[^>]*>(.*?)</pre>', re.S)
PY = re.compile(r'^(import |from \w+(\.\w+)* import |def )', re.M)
OFFLINE = '''import json as _j, io as _io, urllib.request as _u
_u.urlopen = lambda url, **k: open({root!r} + url.replace("https://quantmedia.io", ""), "rb")
'''


EXPECTED = 19


def blocks():
    for path in sorted(glob.glob(os.path.join(ROOT, '**', '*.html'), recursive=True)):
        with open(path, encoding='utf-8') as f:
            text = f.read()
        for i, m in enumerate(BLOCKS.finditer(text)):
            code = html.unescape(re.sub(r'<[^>]+>', '', next(g for g in m.groups() if g is not None)))
            if PY.search(code):
                yield os.path.relpath(path, ROOT).replace('\\', '/'), i, code


def main():
    failed = n = 0
    earlier = {}
    for page, i, code in blocks():
        n += 1
        src = OFFLINE.format(root=ROOT.replace('\\', '/')) + earlier.get(page, '') + code
        with tempfile.TemporaryDirectory() as tmp:
            r = subprocess.run([sys.executable, '-c', src], cwd=tmp, capture_output=True, text=True, timeout=120,
                               env={**os.environ, 'PYTHONIOENCODING': 'utf-8'}, encoding='utf-8')
        ok = r.returncode == 0
        failed += not ok
        if ok:                                   # later blocks may use earlier ones
            earlier[page] = earlier.get(page, '') + code + '\n'
        last = (r.stdout if ok else r.stderr).strip().splitlines()
        print(f"  [{'ok' if ok else 'FAIL'}] {page} #{i}" + (f': {last[-1][:110]}' if last else ''))
    print(f'{n - failed} of {n} code blocks ran')
    # A markup change once hid a block from this check, so the count is pinned.
    if n < EXPECTED:
        print(f'expected at least {EXPECTED} blocks - has the markup changed?')
    return 1 if failed or n < EXPECTED else 0


if __name__ == '__main__':
    sys.exit(main())
