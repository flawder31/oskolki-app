"""Build a static, clearly labelled preview from the actual application UI.

No database, credentials, skill files, server logs or backend source enter the artifact.
"""
import argparse
import json
from pathlib import Path
import re
import hashlib
import subprocess

ROOT=Path(__file__).resolve().parents[1]
FILES=['assets/crystal-ruby.svg','assets/crystal-emerald.svg','theme.js','themes.css','startup-guard.js','bootstrap.js','app.css','app.js','design.css','social.css','social-ui.js','pilot.css','pilot.js','redesign.css','pages-preview.js','design-variants.html','variants.css','variants.js','assets/brand-logo.webp','assets/facets.svg','assets/facets-crimson.svg','assets/shard.svg','vendor/leaflet/leaflet.js','vendor/leaflet/leaflet.css','vendor/leaflet/LICENSE','assets/fonts/OFL-Golos.txt',*(f'assets/fonts/golos-{w}.ttf' for w in (400,500,600,700,800))]

def build(output,base):
    output=output.resolve()
    if not base.startswith('/') or not base.endswith('/') or not re.fullmatch(r'/[A-Za-z0-9_/-]*',base):raise ValueError('Base path must be an absolute URL path ending in /')
    output.mkdir(parents=True,exist_ok=True)
    def content(path):
        if path.suffix in ('.html','.css','.js'):
            return path.read_text(encoding='utf-8').replace('/static/',base+'static/').encode('utf-8')
        return path.read_bytes()
    for name in FILES:
        source=ROOT/'static'/name;target=output/'static'/name
        target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(content(source))
    subprocess.run(['node',str(ROOT/'scripts/build_browser.mjs'),str(output)],check=True,cwd=ROOT)
    html=(ROOT/'static/index.html').read_text(encoding='utf-8')
    html=html.replace('<script src="https://telegram.org/js/telegram-web-app.js"></script>','')
    html=html.replace('<script defer src="/static/app.js"></script>','<script defer src="/static/pages-preview.js"></script><script defer src="/static/app.js"></script>')
    # Do not let separate downloads or cached versions reorder the shared UI globals.
    for name in ('pages-preview.js','app.js','social-ui.js','pilot.js'):
        html=html.replace(f'<script defer src="/static/{name}"></script>','')
    html=html.replace('<script defer src="/static/bootstrap.js"></script>','<script defer src="/static/preview-client.js"></script>')
    html=html.replace('<title>OSKOLKI APP</title>','<title>Осколки — интерактивное превью MVP</title><meta name="description" content="Превью интерфейса Осколки: стена, знакомства, чаты и профиль. Все данные демонстрационные."><meta name="robots" content="noindex">')
    version=hashlib.sha256(b''.join((output/'static'/name).read_bytes() for name in [*FILES,'preview-client.js'])).hexdigest()[:12]
    html=re.sub(r'((?:src|href)="/static/[^"?]+\.(?:js|css))"',lambda m:m[1]+'?v='+version+'"',html)
    (output/'index.html').write_text(html.replace('/static/',base+'static/'),encoding='utf-8')
    (output/'.nojekyll').write_text('',encoding='utf-8')
    (output/'preview-manifest.json').write_text(json.dumps({'mode':'preview','base':base,'version':version,'files':[*FILES,'preview-client.js']},indent=2),encoding='utf-8')
    print(f'Pages preview built: {len(FILES)} assets -> {output}')

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--output',default='_site');p.add_argument('--base-path',default='/oskolki-app/');a=p.parse_args();build(ROOT/a.output,a.base_path)
