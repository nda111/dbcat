"""dbcat's right-click menus, by the shared rules (csw-studio/.claude/tasks/07_context_menus.md; dbcat's task 14): each menu's rows and
groups read, in order; Share ▸ opened by the mouse, by keys and on a phone; what moved out still reached. Only that: the commands
themselves are tested by test_app.py. Invented files only, as tests/news_pictures.py.
uv run python tests/test_menus.py [folder for pictures] [--no-build: the test build there is]   (--rows: print the rows, check nothing)"""
import functools, hashlib, http.server, json, os, pathlib, re, socket, subprocess, sys, tempfile, threading, time
import httpx
from playwright.sync_api import sync_playwright

for name in ('DISPLAY', 'WAYLAND_DISPLAY'): os.environ.pop(name, None)
ROOT = pathlib.Path(__file__).resolve().parent.parent
args = [a for a in sys.argv[1:] if not a.startswith('--')]
SHOTS = pathlib.Path(args[0]) if args else None
ROWS_ONLY = '--rows' in sys.argv
CHROME = pathlib.Path.home() / '.cache/ms-playwright/chromium-1255/chrome-linux64/chrome'
PASSWORD = 'correct horse'
failed = []


def check(cond, msg):
    print(('PASS ' if cond else 'FAIL ') + msg, flush=True)
    if not cond: failed.append(msg)


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass


def free():
    with socket.socket() as s:
        s.bind(('127.0.0.1', 0)); return s.getsockname()[1]


SERVER, HUB_PORT = free(), free()
SRV, HUB = f'http://127.0.0.1:{SERVER}', f'http://hub.csw.localhost:{HUB_PORT}'
env = {**os.environ, 'PATH': f"{ROOT / '.venv/bin'}:{os.environ['PATH']}"}
hub_out = pathlib.Path(tempfile.mkdtemp(prefix='dbcat-menus-hub-'))
if '--no-build' not in sys.argv:
    subprocess.run(['npm', 'run', 'build:test', '-w', '@dbcat/web'], cwd=ROOT, check=True, stdout=subprocess.DEVNULL, env=env)
subprocess.run(['node', 'node_modules/@corecat/client/test-hub/build.mjs', '--app', 'dbcat', '--out', str(hub_out)], cwd=ROOT, check=True, stdout=subprocess.DEVNULL, env=env)
(hub_out / '_corecat').mkdir(); (hub_out / '_corecat/site.json').write_text('{}')
hub_srv = http.server.ThreadingHTTPServer(('127.0.0.1', HUB_PORT), functools.partial(Quiet, directory=str(hub_out)))
threading.Thread(target=hub_srv.serve_forever, daemon=True).start()
web = http.server.ThreadingHTTPServer(('localhost', 0), functools.partial(Quiet, directory=ROOT / 'apps/web/dist-test'))
threading.Thread(target=web.serve_forever, daemon=True).start()
home = f'http://localhost:{web.server_port}/'
data = tempfile.mkdtemp(prefix='dbcat-menus-srv-')
SERVE = f"""
from corecat import config as C
from corecat.server import create_app
import dbcat_server.plugin as dbcat
import uvicorn
import corecat.core as K
K.API_PER_MINUTE = 100_000
cfg = C.load({data!r}, port={SERVER}, hub_origins={HUB!r})
uvicorn.run(create_app(cfg, apps=[dbcat.app]), host='127.0.0.1', port={SERVER}, log_level='warning')
"""
server = subprocess.Popen([str(ROOT / '.venv/bin/python'), '-c', SERVE], cwd=str(ROOT),
                          env={**env, 'CORECAT_NO_UPDATES': '1', 'CORECAT_NO_MDNS': '1', 'CORECAT_NO_TAILSCALE': '1', 'CORECAT_NO_DIALOG': '1'})
try:
    for _ in range(100):
        try:
            httpx.get(f'{SRV}/api/core/server'); break
        except httpx.HTTPError:
            time.sleep(.3)
    mina = httpx.Client(base_url=SRV, timeout=60)
    mina.post('/api/core/setup', json={'username': 'mina', 'password': PASSWORD}); mina.post('/api/core/login', json={'username': 'mina', 'password': PASSWORD})
    mina.post('/api/core/admin/users', json={'username': 'jun', 'password': PASSWORD})
    jun = httpx.Client(base_url=SRV, timeout=60); jun.post('/api/core/login', json={'username': 'jun', 'password': PASSWORD})

    def put(who, name, text, parent=None, replace=None):
        raw = text.encode(); h = hashlib.sha256(raw).hexdigest()
        u = who.post('/api/dbcat/store/uploads', json={'name': name, 'size': len(raw), 'type': 'text/plain', 'blocks': [[h, len(raw)]], 'sha256': h, **({'parent': parent} if parent else {}), **({'replace': replace} if replace else {})}).json()
        if h in u['missing']: who.put(f"/api/dbcat/store/uploads/{u['upload']}/blocks/{h}", content=raw, headers={'Content-Type': 'application/octet-stream'}).raise_for_status()
        return who.post(f"/api/dbcat/store/uploads/{u['upload']}/done", json={}).json()['id']

    def folder(who, name, parent=None):
        return who.post('/api/dbcat/store/folders', json={'name': name, **({'parent': parent} if parent else {})}).json()['id']

    folder(mina, 'Field notes'); put(mina, 'Reading list.txt', 'to read, more', replace=put(mina, 'Reading list.txt', 'to read')); put(mina, 'Whisker lengths.txt', 'long')
    gone = put(mina, 'Old draft.txt', 'old'); mina.delete(f'/api/dbcat/store/{gone}')
    trip = folder(jun, 'Lab trip'); put(jun, 'Whisker stills.txt', 'stills', trip); jun.put(f'/api/dbcat/store/{trip}/shares/mina', json={'role': 'viewer'}).raise_for_status()

    p = sync_playwright().start(); browser = p.chromium.launch(executable_path=str(CHROME))

    def browse(**kw):
        ctx = browser.new_context(**{'locale': 'en-US', 'viewport': {'width': 1200, 'height': 760}, **kw})
        ctx.add_init_script(f"if (location.href.startsWith({json.dumps(home)})) localStorage.setItem('dbcat:hub', {json.dumps(HUB)})")
        page = ctx.new_page(); page.on('pageerror', lambda e: print('  [page error]', e, flush=True)); page.goto(home)
        page.click('#connect'); page.wait_for_url(lambda u: u.startswith(f'{HUB}/connect/')); page.wait_for_load_state('load')
        page.fill('#server', SRV); page.click('button'); page.wait_for_url(lambda u: u.startswith(SRV), timeout=15_000)
        page.wait_for_selector('#username', state='visible'); page.fill('#username', 'mina'); page.fill('#password', PASSWORD); page.keyboard.press('Enter')
        page.wait_for_url(lambda u: u.startswith(f'{SRV}/connect?')); page.wait_for_selector('#go', state='visible'); page.click('#go')
        page.wait_for_url(lambda u: u.startswith(home), timeout=15_000); page.wait_for_selector('#list [data-place=here] [data-item][data-name="Field notes"]')
        return page

    def rows_of(page):
        """The open menu's rows as said, '|' between groups, '▸' after a row with a submenu"""
        page.wait_for_selector('[role=menu]'); page.wait_for_timeout(250)
        return page.evaluate("""() => { const m = [...document.querySelectorAll('[role=menu]')].at(-1), out = []
          for (const el of m.querySelectorAll('[role=menuitem], [role=separator]')) {
            if (el.closest('[role=menu]') !== m) continue
            if (el.getAttribute('role') === 'separator') { out.push('|'); continue }
            const label = el.dataset.item ?? el.textContent.trim(); out.push(label + (el.getAttribute('aria-haspopup') === 'menu' ? ' ▸' : '')) }
          return out.join(' · ').replaceAll(' · | · ', ' | ') }""")

    def shot(page, name):
        if SHOTS: page.screenshot(path=str(SHOTS / name))

    def menu_at(page, sel, name, shot_name):
        page.locator(sel).first.click(button='right'); got = rows_of(page); print(f'  {name}: {got}', flush=True); shot(page, shot_name)
        return got

    def close(page):
        page.keyboard.press('Escape'); page.wait_for_selector('[role=menu]', state='detached')

    row = lambda name: f'#list [data-place=here] [data-item][data-name="{name}"]'
    X = browse()
    got = {}
    got['file'] = menu_at(X, row('Reading list.txt'), 'a file', 'menu-file.png'); close(X)
    got['folder'] = menu_at(X, row('Field notes'), 'a folder', 'menu-folder.png'); close(X)
    X.click(row('Reading list.txt')); X.click(row('Whisker lengths.txt'), modifiers=['Control'])
    got['several'] = menu_at(X, row('Whisker lengths.txt'), 'several', 'menu-several.png'); close(X)
    X.keyboard.press('Escape')
    box = X.locator('#list').bounding_box(); X.mouse.click(box['x'] + box['width'] / 2, box['y'] + box['height'] - 30, button='right')
    got['place'] = rows_of(X); print(f"  the empty space: {got['place']}", flush=True); shot(X, 'menu-place.png'); close(X)
    X.click('#nav-shared'); X.wait_for_selector(row('Lab trip')); X.dblclick(row('Lab trip')); X.wait_for_selector(row('Whisker stills.txt'))
    got['read'] = menu_at(X, row('Whisker stills.txt'), 'a file shared to view', 'menu-read.png'); close(X)
    X.keyboard.press('Control+f'); X.wait_for_timeout(300); X.keyboard.type('whisker'); X.wait_for_selector(row('Whisker lengths.txt'))
    got['found'] = menu_at(X, row('Whisker lengths.txt'), 'a file found by a search', 'menu-found.png'); close(X)
    X.locator('#search input').focus(); X.keyboard.press('Escape')
    X.click('#nav-trash'); X.wait_for_selector(row('Old draft.txt'))
    got['trash'] = menu_at(X, row('Old draft.txt'), 'in the trash', 'menu-trash.png'); close(X)
    X.click('#nav-files'); X.wait_for_selector(row('Reading list.txt'))
    X.click(row('Reading list.txt')); X.keyboard.press('f'); X.wait_for_selector('[data-star]')
    X.locator('[data-star]').first.click(button='right'); got['star'] = rows_of(X); print(f"  a favourite: {got['star']}", flush=True); shot(X, 'menu-star.png'); close(X)
    X.click(row('Reading list.txt')); X.keyboard.press('f'); X.wait_for_selector('[data-star]', state='detached')  # (as it was)
    # (a phone: the row's ⋮)
    P = browse(viewport={'width': 390, 'height': 780}, is_mobile=True, has_touch=True)
    P.locator(f"{row('Reading list.txt')} [data-row-menu]").click(); got['phone'] = rows_of(P); print(f"  a phone, a file's ⋮: {got['phone']}", flush=True); shot(P, 'menu-phone.png'); close(P)

    if not ROWS_ONLY:
        WANT = {
            'file': 'Quick look · Download · Open · Info | Rename · Make a copy · Lock with my vault | Share ▸ · Move to… · Add to favourites | Move to trash',
            'folder': 'Open · Quick look · Info | Rename · Lock with my vault | Share ▸ · Move to… · Add to favourites | Move to trash',
            'several': 'Make a copy · Lock with my vault | Move to… · Add to favourites | Move to trash',
            'place': 'Show as a grid · Refresh | New folder · Upload · Upload locked… | Select all',
            'read': 'Quick look · Download · Open · Info | Add to favourites',
            'found': 'Quick look · Show in its folder · Download · Open · Info | Rename · Make a copy · Lock with my vault | Share ▸ · Move to… · Add to favourites | Move to trash',
            'trash': 'Info | Restore | Delete permanently',
            'star': 'Remove from favourites',
        }
        for k, want in WANT.items(): check(got[k] == want, f'{k}: {got[k]}')
        check(got['phone'].replace(' | ', ' · ') == WANT['file'].replace(' | ', ' · '), f"a phone's ⋮: the same rows ({got['phone']})")
        # (Share ▸: the mouse)
        X.locator(row('Reading list.txt')).click(button='right'); X.wait_for_selector('[role=menu]')
        X.get_by_role('menuitem', name=re.compile('^Share')).first.hover(); X.wait_for_timeout(600)
        sub = rows_of(X); check(sub == 'Share with accounts… · Share a link…', f'Share ▸ by the mouse: {sub}'); shot(X, 'menu-share-sub.png')
        X.get_by_role('menuitem', name='Share a link…').click(); X.wait_for_selector('#dialog-link'); check(True, '...and Share a link: the link window'); X.keyboard.press('Escape'); X.wait_for_selector('#dialog-link', state='detached')
        # (keys: → in, ← back, Esc out)
        X.locator(row('Reading list.txt')).click(button='right'); X.wait_for_selector('[role=menu]')
        X.get_by_role('menuitem', name=re.compile('^Share')).first.focus(); X.keyboard.press('ArrowRight'); X.wait_for_timeout(400)
        check(X.locator('[role=menu]').count() == 2 and X.evaluate("() => document.activeElement?.textContent.includes('Share with accounts')"), 'Share ▸ by keys: → opens it, on its first row')
        X.keyboard.press('ArrowLeft'); X.wait_for_timeout(400); check(X.locator('[role=menu]').count() == 1, '← back to the menu')
        X.keyboard.press('Escape'); X.wait_for_selector('[role=menu]', state='detached'); check(True, 'Esc: closed')
        # (S and L still, without the menu)
        X.click(row('Reading list.txt')); X.keyboard.press('s'); X.wait_for_selector('#node-share-user'); X.keyboard.press('Escape'); X.wait_for_selector('#node-share', state='detached')
        X.keyboard.press('l'); X.wait_for_selector('#dialog-link'); X.keyboard.press('Escape'); X.wait_for_selector('#dialog-link', state='detached'); check(True, 'S and L: as before')
        # (Versions: from Info; Select all: from the empty space)
        X.click(row('Reading list.txt')); X.keyboard.press('i'); X.wait_for_selector('#quick-look-about')
        X.locator('#quick-look-versions').click(); X.wait_for_selector('#dialog-versions'); check(True, 'Versions: from Info'); X.keyboard.press('Escape'); X.wait_for_timeout(500)
        X.keyboard.press('Escape'); X.wait_for_timeout(500)
        X.click(row('Reading list.txt')); X.keyboard.press('v'); X.wait_for_selector('#dialog-versions'); check(True, '...and by V, as before'); X.keyboard.press('Escape'); X.wait_for_selector('#dialog-versions', state='detached')
        X.mouse.click(box['x'] + box['width'] / 2, box['y'] + box['height'] - 30, button='right'); X.get_by_role('menuitem', name='Select all').click(); X.wait_for_timeout(300)
        check(X.locator('#list [data-place=here] [data-item][aria-selected=true]').count() == X.locator('#list [data-place=here] [data-item]').count(), 'Select all: from the empty space')
        # (a phone: Share ▸ in place, with Back)
        P.locator(f"{row('Reading list.txt')} [data-row-menu]").tap(); P.wait_for_selector('[role=menu]')
        P.get_by_role('menuitem', name=re.compile('^Share')).first.tap(); P.wait_for_timeout(600); sub = rows_of(P); shot(P, 'menu-phone-sub.png')
        check(sub == 'Share | Share with accounts… · Share a link…' and P.locator('[role=menu]').count() == 1, f'a phone: Share ▸ in place, its name a way back at its top ({sub})')
        P.get_by_role('menuitem', name='Share', exact=True).tap(); P.wait_for_timeout(600); back = rows_of(P)
        check(back == WANT['file'], f'...tapped: back to the menu ({back})')
        close(P)
        # (its ⋮ opens as the finger lets go, not as it touches; a finger that moves on from it, a scroll, opens nothing)
        b = P.locator(f"{row('Reading list.txt')} [data-row-menu]").bounding_box(); x, y = b['x'] + b['width'] / 2, b['y'] + b['height'] / 2
        cdp = P.context.new_cdp_session(P); finger = lambda kind, *at: cdp.send('Input.dispatchTouchEvent', {'type': kind, 'touchPoints': [{'x': at[0], 'y': at[1]}] if at else []})
        menus = lambda: P.locator('[role=menu]').count()
        finger('touchStart', x, y); P.wait_for_timeout(120); down = menus(); finger('touchEnd'); P.wait_for_selector('[role=menu]'); check(down == 0 and rows_of(P) == WANT['file'], 'a phone: ⋮ opens as the finger lets go, with all its rows')
        close(P)
        finger('touchStart', x, y)
        for k in range(1, 9): finger('touchMove', x, y + 6 * k)
        finger('touchEnd'); P.wait_for_timeout(400); check(menus() == 0, '...a scroll begun on it opens nothing')
    browser.close(); p.stop()
finally:
    server.terminate(); server.wait(10)
print('all passed' if not failed else f'{len(failed)} failed', flush=True)
sys.exit(1 if failed else 0)
