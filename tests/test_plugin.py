"""dbcat's plugin (apps/plugin) in a CSW Studio server (corecat-server): found by its entry point as the server starts, as hubcat's is,
with the repository's version; the account's whole storage reached by it, each account's apart; and dbcat's pages, for a server's own
site, once built. No browser: test_app.py has that. Run: uv run python tests/test_plugin.py"""
import hashlib, json, os, pathlib, tempfile
for flag in ('CORECAT_NO_UPDATES', 'CORECAT_NO_DIALOG', 'CORECAT_NO_TAILSCALE', 'CORECAT_NO_MDNS'): os.environ.setdefault(flag, '1')
from fastapi.testclient import TestClient
from packaging.version import Version
from corecat import config as C
from corecat.server import create_app
import dbcat_server.plugin as plugin

ROOT = pathlib.Path(__file__).resolve().parents[1]
version = json.loads((ROOT / 'package.json').read_text())['version']
PASSWORD = 'correct horse'

c = TestClient(create_app(C.load(tempfile.mkdtemp())), follow_redirects=False, client=('127.0.0.1', 50000))  # (the apps installed: by entry point)
assert 'dbcat' in c.get('/api/core/hello').json()['apps']
assert Version(plugin.app.version) == Version(version), (plugin.app.version, version)  # (installed again since the version moved? uv sync)
c.post('/api/core/setup', json={'username': 'boss', 'password': PASSWORD}).raise_for_status()
apps = {a['name']: a for a in c.get('/api/core/admin/info').json()['apps']}; assert apps.get('dbcat', {}).get('on'), apps
# a folder, and a file in it: uploaded in blocks, found by name, read back as it was
assert [s['space'] for s in c.get('/api/dbcat/store/spaces').json()['spaces']][0] == 'files'
folder = c.post('/api/dbcat/store/folders', json={'name': 'Papers'}).json()['id']
raw = b'kept by dbcat'; h = hashlib.sha256(raw).hexdigest()
up = c.post('/api/dbcat/store/uploads', json={'name': 'a note.txt', 'size': len(raw), 'type': 'text/plain', 'blocks': [[h, len(raw)]], 'sha256': h, 'parent': folder}).json()
assert up['missing'] == [h], up
c.put(f"/api/dbcat/store/uploads/{up['upload']}/blocks/{h}", content=raw, headers={'Content-Type': 'application/octet-stream'}).raise_for_status()
node = c.post(f"/api/dbcat/store/uploads/{up['upload']}/done", json={}).json()['id']
assert c.get(f'/api/dbcat/store/{node}/content').content == raw
found = c.get('/api/dbcat/store/find', params={'q': 'note', 'everywhere': 1}).json()['nodes']; assert [n['id'] for n in found] == [node], found
# no one else's
c.post('/api/core/admin/users', json={'username': 'cat', 'password': PASSWORD}).raise_for_status()
other = TestClient(c.app, follow_redirects=False, client=('127.0.0.1', 50001)); other.post('/api/core/login', json={'username': 'cat', 'password': PASSWORD}).raise_for_status()
assert other.get(f'/api/dbcat/store/{node}').status_code == 404 and other.get('/api/dbcat/store').json()['nodes'] == []
# its pages, once built (a release's wheel can't be made without them: hatch_build.py)
web = plugin._web(); assert web is None or (web / 'index.html').is_file(), web
print('all passed' + ('' if web else ' (not built: no pages looked at)'))
