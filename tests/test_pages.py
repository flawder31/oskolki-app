"""Validate the public artifact separately from private runtime data."""
import importlib.util
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('build_pages',ROOT/'scripts/build_pages.py');builder=importlib.util.module_from_spec(spec);spec.loader.exec_module(builder)

def test_pages_paths_and_isolation(tmp_path):
    builder.build(tmp_path,'/oskolki-app/')
    html=(tmp_path/'index.html').read_text(encoding='utf-8')
    assert '/oskolki-app/static/' in html
    assert 'src="/static/' not in html and 'href="/static/' not in html
    assert 'preview-client.js?v=' in html
    assert 'src="/oskolki-app/static/app.js' not in html
    assert 'telegram.org/js' not in html
    assert 'startup-guard.js?v=' in html
    bundle=(tmp_path/'static/preview-client.js').read_text(encoding='utf-8')
    assert bundle.index('const originalFetch') < bundle.index('function startApp') < bundle.index('bootOskolki();')
    assert '?.' not in bundle and '??' not in bundle
    assert 'DOMContentLoaded' in (tmp_path/'static/bootstrap.js').read_text(encoding='utf-8')
    assert '(async()=>{try{cfg=' not in (tmp_path/'static/app.js').read_text(encoding='utf-8')
    for path in tmp_path.rglob('*'):
        assert path.suffix not in ('.py','.db','.bak','.log')
        assert path.name!='.env'
        if path.suffix in ('.css','.js'):
            assert "'/static/" not in path.read_text(encoding='utf-8')
    adapter=(tmp_path/'static/pages-preview.js').read_text(encoding='utf-8')
    assert 'localStorage' not in adapter and 'sessionStorage' not in adapter
    assert 'pages-preview-label' in adapter
    assert not (tmp_path/'data').exists()
