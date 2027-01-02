#!/usr/bin/env python3
"""List of social preview cards, as JSON on standard output, for make_cards.js."""
import html
import json
import re
import sys

import brand
import catalog as K
import icons
import page_content_site as PS

LABEL = dict(study='Empirical study', experiment='Experiment', paper='Research note', report='Verification report', explainer='Explainer', tool='Free calculator', topic='Topic guide', index='Daily data')
TOPIC = '<svg viewBox="0 0 40 40"><path d="M6 8h28M6 16h28M6 24h18M6 32h12"/><path class="a" d="M28 24v10M23 29h10"/></svg>'
DATA = '<svg viewBox="0 0 40 40"><path d="M5 5v30h32"/><path class="f" d="M5 35V24l8-6 7 5 8-12 9 6v18z"/><path class="a" d="M5 24l8-6 7 5 8-12 9 6"/></svg>'


def name(url):
    return url.strip('/').replace('/', '-').replace('.html', '') + '.jpg'


def cards():
    for i in K.ITEMS:
        if i['kind'] not in LABEL:
            continue
        art = PS.ART.get(i['url'])
        yield dict(file=name(i['url']), kind=LABEL[i['kind']], title=html.unescape(re.sub(r'<[^>]+>', '', i['title'])), art=art[0] if art else None, logo=brand.lockup(50),
                   icon='' if art else icons.tool(i['url']) if i['kind'] == 'tool' else DATA if i['kind'] == 'index' else TOPIC)


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    json.dump(list(cards()), sys.stdout, ensure_ascii=False)
