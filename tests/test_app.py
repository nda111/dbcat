"""dbcat in Chromium, connected to a CSW Studio server the real way (as bibcat's tests): a corecat server with dbcat's plugin (this
repo's .venv), and bibcat stood in for (an app with a space of its own); the hub, corecat's own test hub, built for
http://hub.csw.localhost:<port> (it takes http://localhost:<any port> for dbcat). The page is told the hub's address in localStorage
'dbcat:hub' (src/hub.ts: only on localhost).
- not connected: what dbcat is, and Connect; connected through the hub: My files, empty; the account's use
- a folder made; files uploaded into it (picked, and dropped); opened (a new tab, straight from the server) and downloaded
- renamed; moved to My files' top by the dialog; a copy made
- bibcat's space: the PDF bibcat put there, at the side under Apps; moved into My files, bibcat still reads it
- shared with another account, who sees it under Shared with me; a link made, opened by someone with no account
- to the trash, restored, and deleted for good
It builds its own (npm run build:test, into apps/web/dist-test): uv run python tests/test_app.py [folder for pictures]"""
import functools, hashlib, http.server, json, os, pathlib, socket, subprocess, sys, tempfile, threading, time
import httpx
from playwright.sync_api import expect, sync_playwright

# (no screen of anyone's: over SSH, DISPLAY is the laptop's, and once that's closed the browser waits on it and draws nothing)
for name in ('DISPLAY', 'WAYLAND_DISPLAY'): os.environ.pop(name, None)

ROOT = pathlib.Path(__file__).resolve().parent.parent
SHOTS = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else None
CHROME = pathlib.Path.home() / '.cache/ms-playwright/chromium-1255/chrome-linux64/chrome'


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass


def free():
    with socket.socket() as s:
        s.bind(('127.0.0.1', 0)); return s.getsockname()[1]


SERVER, HUB_PORT = free(), free()
SRV, HUB = f'http://127.0.0.1:{SERVER}', f'http://hub.csw.localhost:{HUB_PORT}'
PASSWORD = 'correct horse'
failed = []
others = []  # (other servers started on the way)


def check(cond, msg):
    print(('PASS ' if cond else 'FAIL ') + msg, flush=True)
    if not cond:
        failed.append(msg)


env = {**os.environ, 'PATH': f"{ROOT / '.venv/bin'}:{os.environ['PATH']}"}
hub_out = pathlib.Path(tempfile.mkdtemp(prefix='dbcat-hub-'))
# (the test build: dist-test, which also takes a server and hub on this computer; never the one published)
subprocess.run(['npm', 'run', 'build:test', '-w', '@dbcat/web'], cwd=ROOT, check=True, stdout=subprocess.DEVNULL, env={**os.environ, 'PATH': f"{ROOT / '.venv/bin'}:{os.environ['PATH']}"})
subprocess.run(['node', 'node_modules/@corecat/client/test-hub/build.mjs', '--app', 'dbcat', '--out', str(hub_out)], cwd=ROOT, check=True, stdout=subprocess.DEVNULL, env=env)
(hub_out / '_corecat').mkdir(); (hub_out / '_corecat/site.json').write_text('{}')
hub_srv = http.server.ThreadingHTTPServer(('127.0.0.1', HUB_PORT), functools.partial(Quiet, directory=str(hub_out)))
threading.Thread(target=hub_srv.serve_forever, daemon=True).start()
web = http.server.ThreadingHTTPServer(('localhost', 0), functools.partial(Quiet, directory=ROOT / 'apps/web/dist-test'))
threading.Thread(target=web.serve_forever, daemon=True).start()
home = f'http://localhost:{web.server_port}/'

data = tempfile.mkdtemp(prefix='dbcat-srv-')
SERVE = f"""
from corecat import App, config as C
from corecat.server import create_app
import dbcat_server.plugin as dbcat
import uvicorn
import corecat.core as K
K.API_PER_MINUTE = 100_000  # (every browser of the test is one address)
bibcat = App(name='bibcat', version='2.0.0')
cfg = C.load({data!r}, port={SERVER}, hub_origins={HUB!r})
uvicorn.run(create_app(cfg, apps=[dbcat.app, bibcat]), host='127.0.0.1', port={SERVER}, log_level='warning')
"""
server = subprocess.Popen([str(ROOT / '.venv/bin/python'), '-c', SERVE], cwd=str(ROOT),
                          env={**env, 'CORECAT_NO_UPDATES': '1', 'CORECAT_NO_MDNS': '1', 'CORECAT_NO_TAILSCALE': '1', 'CORECAT_NO_DIALOG': '1'})
try:
    for _ in range(100):
        try:
            httpx.get(f'{SRV}/api/core/server'); break
        except httpx.HTTPError:
            time.sleep(.3)
    boss = httpx.Client(base_url=SRV)
    boss.post('/api/core/setup', json={'username': 'boss', 'password': PASSWORD})
    boss.post('/api/core/login', json={'username': 'boss', 'password': PASSWORD})
    boss.post('/api/core/admin/users', json={'username': 'ann', 'password': PASSWORD})
    # (what bibcat put in its space: a PDF)
    pdf = b'%PDF-1.4 a paper bibcat keeps\n' * 100
    h = hashlib.sha256(pdf).hexdigest()
    u = boss.post('/api/bibcat/store/uploads', json={'name': 'paper.pdf', 'size': len(pdf), 'type': 'application/pdf', 'blocks': [[h, len(pdf)]], 'sha256': h}).json()
    boss.put(f"/api/bibcat/store/uploads/{u['upload']}/blocks/{h}", content=pdf, headers={'Content-Type': 'application/octet-stream'})
    paper = boss.post(f"/api/bibcat/store/uploads/{u['upload']}/done", json={}).json()

    files_dir = pathlib.Path(tempfile.mkdtemp(prefix='dbcat-files-'))
    (files_dir / 'notes.txt').write_text('hello from dbcat\n')
    (files_dir / 'big.bin').write_bytes(os.urandom(3 * 1024 * 1024 + 11))

    p = sync_playwright().start()
    browser = p.chromium.launch(executable_path=str(CHROME))

    def browse(lang='en-US', scheme='light'):
        ctx = browser.new_context(locale=lang, color_scheme=scheme, viewport={'width': 1200, 'height': 780}, accept_downloads=True)
        ctx.add_init_script(f"if (location.href.startsWith({json.dumps(home)})) localStorage.setItem('dbcat:hub', {json.dumps(HUB)})")
        page = ctx.new_page()
        page.on('pageerror', lambda e: print(f'  [page error] {e} {(e.stack or "").splitlines()[1:3]}', flush=True))
        page.goto(home)
        return page

    def connect(page, name, srv=SRV):
        page.click('#connect')
        page.wait_for_url(lambda u: u.startswith(f'{HUB}/connect/')); page.wait_for_load_state('load')
        page.fill('#server', srv); page.click('button'); page.wait_for_url(lambda u: u.startswith(srv), timeout=15_000)
        page.wait_for_selector('#username', state='visible'); page.fill('#username', name); page.fill('#password', PASSWORD); page.keyboard.press('Enter')
        page.wait_for_url(lambda u: u.startswith(f'{srv}/connect?')); page.wait_for_selector('#go', state='visible'); page.click('#go')
        page.wait_for_url(lambda u: u.startswith(home), timeout=15_000)

    def shot(page, name):
        if not SHOTS:
            return
        try:  # (a picture, for a person to look at: not what's tested)
            page.bring_to_front(); page.screenshot(path=str(SHOTS / name))
        except Exception as e:
            print(f'  (no picture of {name}: {e})', flush=True)

    def rows(page):
        return page.locator('#list [data-place=here] [data-item]').evaluate_all('rs => rs.map(r => r.dataset.name)')

    def row(page, name):
        return page.locator(f'#list [data-place=here] [data-item][data-name="{name}"]')

    def act(page, name, label):
        row(page, name).click(button='right')
        if label in ('Share with accounts…', 'Share a link…'):  # (under Share ▸)
            page.get_by_role('menuitem', name='Share', exact=True).click(); page.get_by_role('menuitem', name=label).wait_for()
        page.get_by_role('menuitem', name=label).click()

    def menu_of(page, name):
        row(page, name).click(button='right')
        items = [x.strip() for x in page.get_by_role('menuitem').all_text_contents()]
        page.keyboard.press('Escape')
        return items

    # ---------- not connected, then connected ----------
    X = browse()
    X.wait_for_selector('#welcome')
    check('own server' in X.text_content('#welcome'), 'not connected: what dbcat is, and Connect')
    X.wait_for_timeout(900); shot(X, 'welcome.png')
    connect(X, 'boss')
    X.wait_for_selector('#list-empty')
    check(X.locator('#nav-files').text_content() == 'My files' and 'of 5' in X.text_content('#usage'), f"connected: My files, empty; the use ({X.text_content('#usage')})")

    # ---------- a folder, files in it ----------
    X.click('#new-folder'); X.fill('#dialog-name input', 'Papers'); X.keyboard.press('Enter')
    X.wait_for_selector('#list [data-place=here] [data-item][data-name="Papers"]')
    check(rows(X) == ['Papers'], 'a folder made')
    X.dblclick('#list [data-place=here] [data-item][data-name="Papers"]')
    X.wait_for_selector('#crumbs [data-crumb="Papers"]')
    X.set_input_files('#upload-input', [str(files_dir / 'notes.txt'), str(files_dir / 'big.bin')])
    X.wait_for_selector('#list [data-place=here] [data-item][data-name="big.bin"]', timeout=30_000)
    X.wait_for_selector('#list [data-place=here] [data-item][data-name="notes.txt"]')
    check(rows(X) == ['big.bin', 'notes.txt'] and X.locator('#uploads [data-stage=done]').count() == 2, f'two files uploaded into it, with progress ({rows(X)})')
    shot(X, 'folder.png')
    # (dropped)
    X.evaluate("""() => { const dt = new DataTransfer(); dt.items.add(new File(['dropped!'], 'dropped.txt', { type: 'text/plain' }));
                   const l = document.querySelector('#list'); for (const k of ['dragover', 'drop']) l.dispatchEvent(new DragEvent(k, { bubbles: true, cancelable: true, dataTransfer: dt })) }""")
    X.wait_for_selector('#list [data-place=here] [data-item][data-name="dropped.txt"]')
    check(True, 'a file dropped on the list: uploaded there')
    # (opened: a new tab, straight from the server; downloaded)
    with X.expect_download() as dl:
        X.dblclick('#list [data-place=here] [data-item][data-name="notes.txt"]')
    check(pathlib.Path(dl.value.path()).read_text() == 'hello from dbcat\n', 'double-clicked: downloaded (no tab left open)')
    # (the quick look: Space; the arrows go on to the next, the panel following; Open, in a tab of its own)
    row(X, 'big.bin').click(); X.keyboard.press('Space'); X.wait_for_selector('#quick-look')
    check('BIN' in X.text_content('#quick-look'), 'Space: a quick look at the one picked (nothing to show: what it is)')
    X.keyboard.press('ArrowDown'); X.wait_for_selector('#quick-look-text >> text=dropped!')
    check(X.locator('#quick-look-name').last.text_content() == 'dropped.txt', 'the arrow: the next one, its text shown')
    with X.context.expect_page() as tab:
        X.click('#quick-look-open')
    t = tab.value; t.wait_for_url(lambda u: u.startswith(SRV), timeout=10_000); t.wait_for_load_state()
    check('dropped!' in t.content(), f'Open: in a tab of its own, straight from the server ({t.url[:50]}…)')
    t.close()
    X.locator('#list [role=listbox]').last.focus(); X.keyboard.press('Space'); X.wait_for_selector('#quick-look', state='detached')
    check(True, 'and Space again: closed')
    with X.expect_download() as dl:
        act(X, 'big.bin', 'Download')
    check(pathlib.Path(dl.value.path()).read_bytes() == (files_dir / 'big.bin').read_bytes() and dl.value.suggested_filename == 'big.bin', 'downloaded: the same bytes, its name')

    # ---------- renamed, moved, copied ----------
    act(X, 'notes.txt', 'Rename'); X.fill('#dialog-name input', 'read me.txt'); X.keyboard.press('Enter')
    X.wait_for_selector('#list [data-place=here] [data-item][data-name="read me.txt"]')
    check('notes.txt' not in rows(X), 'renamed')
    act(X, 'read me.txt', 'Move to…')
    X.wait_for_selector('#drive-pick'); X.locator('#drive-pick button', has_text='My files').first.click(); X.wait_for_timeout(400)
    X.click('#drive-pick-ok')
    X.wait_for_selector('#list [data-place=here] [data-item][data-name="read me.txt"]', state='detached')
    X.click('#crumbs button >> nth=0')
    X.wait_for_selector('#list [data-place=here] [data-item][data-name="read me.txt"]')
    check(rows(X) == ['Papers', 'read me.txt'], f"moved to My files' top ({rows(X)})")
    act(X, 'read me.txt', 'Make a copy')
    X.wait_for_selector('#list [data-place=here] [data-item][data-name="read me (2).txt"]')
    check(True, 'a copy made beside it')

    def crumb_gone(page, name):  # (gone from sight: faded out, whether or not it's left the page yet)
        page.wait_for_function("n => ![...document.querySelectorAll('#crumbs [data-crumb]')].some(b => b.dataset.crumb === n && +getComputedStyle(b.closest('span')).opacity > 0.05)", arg=name)
    def drag_to(page, src, dst):
        a, b = src.bounding_box(), dst.bounding_box()
        page.mouse.move(a['x'] + 90, a['y'] + a['height'] / 2); page.mouse.down()
        page.mouse.move(a['x'] + 100, a['y'] + a['height'] / 2 + 8, steps=4)
        page.mouse.move(b['x'] + 40, b['y'] + b['height'] / 2, steps=12); page.wait_for_timeout(150); page.mouse.up()
    # ---------- the list: its keys, the path, Back, sorting, columns, the grid, dragging, the language ----------
    row(X, 'read me.txt').click()
    X.keyboard.press('F2'); X.wait_for_selector('#dialog-name')
    check(X.input_value('#dialog-name input') == 'read me.txt', 'F2 on the one picked: renaming it')
    X.fill('#dialog-name input', 'renamed.txt'); X.keyboard.press('Enter'); X.wait_for_selector('#dialog-name', state='detached')
    X.wait_for_selector('#list [data-place=here] [data-item][data-name="renamed.txt"]')
    X.keyboard.press('Control+z'); X.wait_for_selector('#list [data-place=here] [data-item][data-name="read me.txt"]')
    check(X.locator('#redo:not([disabled])').count() == 1, 'Ctrl+Z: the rename undone')
    X.keyboard.press('Control+Shift+z'); X.wait_for_selector('#list [data-place=here] [data-item][data-name="renamed.txt"]')
    X.click('#undo'); X.wait_for_selector('#list [data-place=here] [data-item][data-name="read me.txt"]')
    check(True, 'and done again (Ctrl+Shift+Z), and undone by the button')
    X.click('#pick-all')
    check(X.locator('#list [data-place=here] [data-item][aria-selected=true]').count() == len(rows(X)), 'the box at the head: all picked')
    X.click('#pick-all')
    check(X.locator('#list [data-place=here] [data-item][aria-selected=true]').count() == 0, 'and none')
    X.evaluate("() => { window.glides = 0; const a = Element.prototype.animate; Element.prototype.animate = function (...x) { if (this.dataset?.word) window.glides++; return a.apply(this, x) } }")
    X.keyboard.press('Control+l'); X.wait_for_selector('#path-field'); into = X.evaluate('() => window.glides')
    X.keyboard.press('Escape'); X.wait_for_selector('#crumbs:not([data-gone])'); X.wait_for_timeout(400)
    check(into >= 1 and X.evaluate('() => window.glides') > into, 'the path and its field: each name glides into the other, both ways')
    X.keyboard.press('Control+l'); X.wait_for_selector('#path-field')
    X.wait_for_function("() => document.querySelector('#path-field')?.value")
    check(X.input_value('#path-field') == '/My files', f"Ctrl+L: the path, to write over ({X.input_value('#path-field')})")
    X.fill('#path-field', '/my files/papers/big.bin'); X.keyboard.press('Enter')
    X.wait_for_selector('#crumbs [data-crumb="Papers"]'); X.wait_for_selector('#list [data-place=here] [data-item][data-name="big.bin"][aria-selected=true]')
    check(True, 'a path typed: gone there, the file at its end picked')
    mouse = "b => { for (const k of ['mousedown', 'mouseup']) window.dispatchEvent(new MouseEvent(k, { button: b, bubbles: true })) }"
    X.evaluate(mouse, 3); X.wait_for_selector('#list [data-place=here] [data-item][data-name="read me.txt"]')
    crumb_gone(X, 'Papers')
    check(True, "the mouse's Back: where it was")
    X.evaluate(mouse, 4); X.wait_for_selector('#list [data-place=here] [data-item][data-name="big.bin"]')
    check(True, "and Forward")
    X.click('#columns [data-sort=size]'); X.click('#columns [data-sort=size]')
    X.wait_for_function("() => [...document.querySelectorAll('#list [data-place=here] [data-item]')].map(r => r.dataset.name).join() === 'dropped.txt,big.bin'")
    check(X.locator('#columns [data-col=size] [data-arrow=up]').count() == 1, 'sorted by size, smallest first (its arrow turned)')
    X.click('#columns [data-sort=name]')
    X.click('#columns-menu'); X.get_by_role('menuitem', name='Created').click()
    X.wait_for_selector('#columns [data-col=made]')
    check(True, 'a column chosen: Created')
    X.click('#view'); X.wait_for_selector('#list [data-place=here] [role=listbox].grid')
    check(X.locator('#list [data-place=here] [data-item]').count() == 2, 'shown as a grid')
    shot(X, 'grid.png')
    X.click('#view'); X.wait_for_selector('#list [data-place=here] [role=listbox].flex')
    drag_to(X, row(X, 'dropped.txt'), X.locator('#crumbs [data-crumb="My files"]'))
    X.wait_for_selector('#list [data-place=here] [data-item][data-name="dropped.txt"]', state='detached')
    check(rows(X) == ['big.bin'], f'dragged onto a folder in the path: moved there ({rows(X)})')
    X.keyboard.press('Control+z'); X.wait_for_selector('#list [data-place=here] [data-item][data-name="dropped.txt"]')
    check(True, 'and the move undone')
    X.keyboard.press('Backspace'); X.wait_for_selector('#list [data-place=here] [data-item][data-name="read me (2).txt"]')
    crumb_gone(X, 'Papers')
    check(True, 'Backspace: up')
    # (a picture's small copy, made by the server, in the grid)
    import struct, zlib
    def png(w, h):
        raw = b''.join(b'\x00' + bytes([200, 60, 60]) * w for _ in range(h))
        chunk = lambda t, d: struct.pack('>I', len(d)) + t + d + struct.pack('>I', zlib.crc32(t + d) & 0xffffffff)
        return b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 2, 0, 0, 0)) + chunk(b'IDAT', zlib.compress(raw)) + chunk(b'IEND', b'')
    (files_dir / 'pic.png').write_bytes(png(64, 48))
    X.set_input_files('#upload-input', str(files_dir / 'pic.png')); X.wait_for_selector('#list [data-place=here] [data-item][data-name="pic.png"]')
    X.click('#view'); X.wait_for_selector('#list [data-place=here] [role=listbox].grid')
    for _ in range(20):
        if X.locator('#list [data-place=here] [data-name="pic.png"] img[src*="thumb=1"]').count(): break
        X.wait_for_timeout(1000); X.click('#refresh')
    check(X.locator('#list [data-place=here] [data-name="pic.png"] img[src*="thumb=1"]').count() == 1, "the grid: a picture shown small, the server's own copy")
    shot(X, 'grid-thumb.png')
    X.click('#view'); X.wait_for_selector('#list [data-place=here] [role=listbox].flex'); X.wait_for_timeout(500)
    # (a zip's contents, as a tree, from its list alone; a picture's facts; where the panel opens)
    import zipfile
    with zipfile.ZipFile(files_dir / 'stuff.zip', 'w') as z:
        z.writestr('docs/readme.txt', 'x' * 50); z.writestr('docs/한글 이름.txt', 'y'); z.writestr('top.txt', 'z')
    X.set_input_files('#upload-input', str(files_dir / 'stuff.zip')); X.wait_for_selector('#list [data-place=here] [data-item][data-name="stuff.zip"]'); X.wait_for_timeout(400)
    row(X, 'stuff.zip').click(); X.keyboard.press('Space'); X.wait_for_selector('#quick-look-zip [data-zip="docs/한글 이름.txt"]')
    check(X.locator('#quick-look-zip [data-zip]').count() == 4, 'a zip looked at: its contents as a tree (its folder opened, Korean names read)')
    X.keyboard.press('i'); X.wait_for_selector('#quick-look-facts >> text=Files and folders')
    X.keyboard.press('Space'); X.wait_for_selector('#quick-look', state='detached')
    row(X, 'pic.png').click(); X.keyboard.press('i'); X.wait_for_selector('#quick-look-facts >> text=64 × 48')
    about = X.text_content('#quick-look-about')
    check('My files' in about and 'Dimensions' in about and 'SHA-256' in about, 'I: what it is (where, size, dates, its dimensions…)')
    X.keyboard.press('Escape'); X.wait_for_selector('#quick-look', state='detached')
    row(X, 'Papers').click(); X.keyboard.press('Space'); X.wait_for_selector('#quick-look')
    at_once = X.locator('#quick-look').bounding_box(); X.wait_for_timeout(600); settled = X.locator('#quick-look').bounding_box()
    papers = row(X, 'Papers').bounding_box()
    check(abs(at_once['x'] - settled['x']) < 12 and abs(settled['y'] - (papers['y'] - 6)) < 40 or settled['y'] <= 13, f"it opens at its own file's place, not sliding from the last ({at_once['x']:.0f}→{settled['x']:.0f}, y {settled['y']:.0f} by {papers['y']:.0f})")
    shot(X, 'quick-look-list.png')
    X.keyboard.press('Escape'); X.wait_for_selector('#quick-look', state='detached'); pick_none = X.keyboard.press('Escape')
    drag_to(X, row(X, 'read me (2).txt'), row(X, 'Papers'))
    X.wait_for_selector('#list [data-place=here] [data-item][data-name="read me (2).txt"]', state='detached')
    X.dblclick('#list [data-place=here] [data-item][data-name="Papers"]'); X.wait_for_selector('#list [data-place=here] [data-item][data-name="read me (2).txt"]')
    check(True, 'dragged onto a folder: moved into it')
    drag_to(X, row(X, 'read me (2).txt'), X.locator('#nav-files'))
    X.wait_for_selector('#list [data-place=here] [data-item][data-name="read me (2).txt"]', state='detached')
    X.keyboard.press('Alt+ArrowUp'); X.wait_for_selector('#list [data-place=here] [data-item][data-name="read me (2).txt"]')
    check(True, "and onto My files at the side: back at its top")
    X.click('#language'); X.get_by_text('한국어', exact=True).last.click()
    X.wait_for_function("() => document.querySelector('#nav-files')?.textContent === '내 파일'")
    check(X.locator('#columns [data-col=name]').text_content() == '이름', 'the language chosen at the side: Korean')
    X.click('#language'); X.get_by_text('English', exact=True).last.click()
    X.wait_for_function("() => document.querySelector('#nav-files')?.textContent === 'My files'")
    # (the favourites: kept by the server)
    act(X, 'Papers', 'Add to favourites')
    X.wait_for_selector('[data-star] >> text=Papers'); X.wait_for_selector('#list [data-place=here] [data-name="Papers"] [data-mark=star]')
    check(True, 'a folder made a favourite: at the side, and marked')
    X.click('[data-star] button'); X.wait_for_selector('#crumbs [data-crumb="Papers"]')
    check(True, 'the favourite pressed: gone into it')
    X.click('[data-star] button', button='right'); X.get_by_role('menuitem', name='Remove from favourites').click()
    X.wait_for_selector('#stars-none')
    check(True, 'and taken out of the favourites')
    X.keyboard.press('Backspace'); X.wait_for_selector('#list [data-place=here] [data-item][data-name="read me (2).txt"]')
    # (a long path: the last folder stays whole, those between give way, nothing spills out of the head)
    root = next(x['root']['id'] for x in boss.get('/api/dbcat/store/spaces').json()['spaces'] if x['space'] == 'files')
    at, names = root, ['A folder with a rather long name for testing', 'Second level, also long enough', 'Third', 'Fourth level of folders here', 'Fifth', 'The deepest folder, whose whole name must show']
    for n in names:
        at = boss.post('/api/dbcat/store/folders', json={'parent': at, 'name': n}).json()['id']
    X.keyboard.press('Control+l'); X.wait_for_function("() => document.querySelector('#path-field')?.value"); X.wait_for_timeout(100)
    X.fill('#path-field', '/My files/' + '/'.join(names)); X.keyboard.press('Enter')
    X.wait_for_selector(f'#crumbs [data-crumb="{names[-1]}"]'); X.wait_for_timeout(500)
    fit = X.evaluate("""() => { const nav = document.querySelector('#crumbs'), last = document.querySelector('#crumbs [data-crumb]:last-of-type'), b = [...document.querySelectorAll('#crumbs [data-crumb]')].at(-1)
        return { spill: nav.scrollWidth - nav.clientWidth, whole: b.scrollWidth <= b.clientWidth + 1, faded: !!document.querySelector('#crumbs [data-between][data-over]') } }""")
    check(fit['spill'] <= 1 and fit['whole'] and fit['faded'], f'a long path: the last whole, those between fading, none spilling ({fit})')
    shot(X, 'long-path.png')
    for _ in names: X.keyboard.press('Alt+ArrowUp'); X.wait_for_timeout(120)
    X.wait_for_selector('#list [data-place=here] [data-item][data-name="read me (2).txt"]')
    # (a phone: a folder tapped opens; the system's Back goes up, not away)
    X.set_viewport_size({'width': 390, 'height': 760}); X.wait_for_selector('header button[aria-label=Menu]')
    X.evaluate('() => { window.stayed = true }')
    row(X, 'read me (2).txt').click(); X.wait_for_selector('#quick-look')
    check(X.locator('#quick-look').bounding_box()['width'] > 300, 'a phone: a file tapped is looked at, not downloaded')
    X.click('#quick-look-close'); X.wait_for_selector('#quick-look', state='detached')
    # (its menu: a button on each row; picking: Select, then taps; what's done with them, at the top)
    X.locator('#list [data-place=here] [data-item][data-name="read me.txt"] [data-row-menu]').click()
    items = X.get_by_role('menuitem').all_text_contents(); X.keyboard.press('Escape')
    check(any('Download' in i for i in items) and any('Move to' in i for i in items), f'a phone: each row its menu button ({len(items)} items)')
    X.click('#select'); X.wait_for_selector('#picked-bar')
    row(X, 'read me.txt').click(); row(X, 'read me (2).txt').click()
    check(X.text_content('#picked-count') == '2 picked', f"Select, then taps: picked ({X.text_content('#picked-count')})")
    X.click('#picked-move'); X.wait_for_selector('#drive-pick'); X.keyboard.press('Escape'); X.wait_for_selector('#drive-pick', state='detached')
    X.click('#picked-close'); X.wait_for_selector('#picked-bar', state='detached')
    check(X.locator('#list [data-place=here] [data-item][aria-selected=true]').count() == 0, 'Move from the bar; × leaves picking')
    # (the system's Back: the quick look first, then the picking, then up)
    row(X, 'read me.txt').click(); X.wait_for_selector('#quick-look'); X.wait_for_timeout(300)
    X.go_back(); X.wait_for_selector('#quick-look', state='detached')
    X.click('#select'); row(X, 'read me.txt').click(); X.wait_for_selector('#picked-bar'); X.wait_for_timeout(300)
    X.go_back(); X.wait_for_selector('#picked-bar', state='detached')
    check(X.locator('#crumbs [data-crumb]').count() == 1 and X.evaluate('() => window.stayed === true'), "a phone's Back: the quick look closed, then the picking, and still here")
    row(X, 'Papers').click(); X.wait_for_selector('#crumbs [data-crumb="Papers"]'); X.wait_for_timeout(300)
    X.go_back(); crumb_gone(X, 'Papers')
    check(X.url.startswith(home) and X.evaluate('() => window.stayed === true'), "a phone: a folder tapped opens; the system's Back goes up, and stays in dbcat")
    shot(X, 'phone.png')
    X.set_viewport_size({'width': 1200, 'height': 780}); X.wait_for_selector('#nav-files')
    X.click('#uploads-fold'); X.wait_for_selector('#uploads[data-folded]')
    check(True, 'the uploads folded to their heading')
    X.click('#side-about'); X.wait_for_selector('#about')
    check(__import__('re').search(r'Version', X.text_content('#about')) is not None and 'licenses.txt' in X.inner_html('#about'), 'About: the version, where the files are, the licences')
    X.keyboard.press('Escape'); X.wait_for_selector('#about', state='detached')
    X.click('#uploads-fold')

    # ---------- an app's space ----------
    X.click('#nav-apps-bibcat')
    X.wait_for_selector('#list [data-place=here] [data-item][data-name="paper.pdf"]')
    check(X.locator('#nav-apps-bibcat').is_visible(), "bibcat's space, at the side under Apps, with the PDF it put there")
    act(X, 'paper.pdf', 'Move to…')
    X.wait_for_selector('#drive-pick'); X.wait_for_selector('#drive-pick [data-drive-place=here] [data-drive-node="Papers"]')
    X.click('#drive-pick-ok')
    X.wait_for_selector('#list [data-place=here] [data-item][data-name="paper.pdf"]', state='detached')
    check(boss.get(f"/api/bibcat/store/{paper['id']}/content").content == pdf, 'moved into My files: bibcat still reads it (by its id)')
    # (used by bibcat: said in Info, and asked before the trash)
    r = boss.put(f"/api/bibcat/store/{paper['id']}/uses", json={'ref': 'r1', 'label': 'Attention is all you need'}); r.raise_for_status()
    X.click('#nav-files'); X.wait_for_selector('#list [data-place=here] [data-item][data-name="paper.pdf"]'); X.click('#refresh'); X.wait_for_timeout(500)
    row(X, 'paper.pdf').click(); X.keyboard.press('i'); X.wait_for_selector('#quick-look-used >> text=Attention is all you need')
    X.keyboard.press('Escape'); X.wait_for_selector('#quick-look', state='detached')
    act(X, 'paper.pdf', 'Move to trash')
    X.wait_for_function("() => [...document.querySelectorAll('[role=alertdialog], [role=dialog]')].some(d => d.textContent.includes('bibcat: Attention is all you need'))")
    shot(X, 'used.png')
    X.keyboard.press('Escape'); X.wait_for_timeout(400)
    check(row(X, 'paper.pdf').count() == 1, 'a file bibcat uses: told where, in Info and before the trash; called off, it stays')

    # ---------- locked with the vault ----------
    X.click('#nav-files'); X.wait_for_selector('#list [data-place=here] [data-item][data-name="read me.txt"]')
    act(X, 'read me.txt', 'Lock with my vault')
    X.wait_for_selector('#vault-again'); X.fill('#vault-password', 'vault words'); X.fill('#vault-again', 'vault words'); X.click('#vault-go')
    X.wait_for_selector('#list [data-place=here] [data-name="read me.txt"] [aria-label=Locked]', timeout=20_000)
    nid = row(X, 'read me.txt').get_attribute('data-item')
    n = boss.get(f'/api/dbcat/store/{nid}').json()
    check(n.get('locked') is True and n.get('name_locked') is True and n.get('name') != 'read me.txt', f"locked with the vault: its bytes and its name, on the server ({n.get('name', '')[:16]}…), its name still shown here")
    with X.expect_download() as dl:
        X.dblclick('#list [data-place=here] [data-item][data-name="read me.txt"]')
    check(pathlib.Path(dl.value.path()).read_text() == 'hello from dbcat\n' and dl.value.suggested_filename == 'read me.txt', 'downloaded: read from the server and unlocked here, its name too')
    row(X, 'read me.txt').click(); X.keyboard.press('Space'); X.wait_for_selector('#quick-look-text >> text=hello from dbcat')
    check(True, 'and looked at (Space): unlocked here')
    X.keyboard.press('Escape'); X.wait_for_selector('#quick-look', state='detached')
    row(X, 'Papers').click(); X.keyboard.press('Space'); X.wait_for_selector('#quick-look-folder [data-peek="big.bin"]')
    check(X.locator('#quick-look-folder [data-peek]').count() == 2 and X.locator('#quick-look-folder button').count() == 0, 'a folder looked at: what is in it, only to see')
    X.keyboard.press('Escape'); X.wait_for_selector('#quick-look', state='detached')
    with X.expect_file_chooser() as fc:
        X.keyboard.press('Shift+U')
    (files_dir / 'secret.txt').write_text('only mine\n'); fc.value.set_files(str(files_dir / 'secret.txt'))
    X.wait_for_selector('#list [data-place=here] [data-name="secret.txt"] [aria-label=Locked]', timeout=20_000)
    sid = row(X, 'secret.txt').get_attribute('data-item')
    check(boss.get(f'/api/dbcat/store/{sid}').json().get('locked') is True, 'Shift+U: uploaded locked')
    # (larger than a block of 8 MB, so some are whole ones: uploaded locked, and one already here locked)
    whole_ = os.urandom(104 * 1024 * 1024 + 7); (files_dir / 'large.bin').write_bytes(whole_)
    with X.expect_file_chooser() as fc: X.keyboard.press('Shift+U')
    fc.value.set_files(str(files_dir / 'large.bin')); X.wait_for_selector('#list [data-place=here] [data-name="large.bin"] [aria-label=Locked]', timeout=180_000)
    with X.expect_download(timeout=180_000) as dl: act(X, 'large.bin', 'Download')
    check(pathlib.Path(dl.value.path()).read_bytes() == whole_, 'a large file uploaded locked: down again, the same bytes')
    act(X, 'large.bin', 'Unlock'); X.wait_for_selector('#list [data-place=here] [data-name="large.bin"] [aria-label=Locked]', state='detached', timeout=180_000); lid_ = row(X, 'large.bin').get_attribute('data-item')
    check(boss.get(f'/api/dbcat/store/{lid_}/content').content == whole_, '...unlocked: the same bytes on the server')
    act(X, 'large.bin', 'Lock with my vault'); X.wait_for_selector('#list [data-place=here] [data-name="large.bin"] [aria-label=Locked]', timeout=180_000)
    with X.expect_download(timeout=180_000) as dl: act(X, 'large.bin', 'Download')
    check(boss.get(f'/api/dbcat/store/{lid_}').json()['locked'] is True and pathlib.Path(dl.value.path()).read_bytes() == whole_, '...and one already here locked: the same bytes')
    boss.delete(f'/api/dbcat/store/{lid_}').raise_for_status(); boss.delete(f'/api/dbcat/store/{lid_}/forever').raise_for_status(); X.click('#refresh'); X.wait_for_selector('#list [data-place=here] [data-name="large.bin"]', state='detached')
    act(X, 'read me.txt', 'Unlock')
    X.wait_for_selector('#list [data-place=here] [data-name="read me.txt"] [aria-label=Locked]', state='detached', timeout=20_000)
    n = boss.get(f'/api/dbcat/store/{nid}').json()
    check(n.get('locked') is False and n.get('name') == 'read me.txt', 'and unlocked again')
    # (the window Move opens, corecat's: folders made, renamed and put in the trash in it, one with a locked name too; called off, the list here has them so)
    made_ = boss.post('/api/dbcat/store/folders', json={'name': 'Locker'}).json()['id']; boss.post('/api/dbcat/store/folders', json={'name': 'Doomed'}); X.click('#refresh')
    X.wait_for_selector('#list [data-place=here] [data-name="Locker"]'); act(X, 'Locker', 'Lock with my vault'); X.wait_for_selector('#list [data-place=here] [data-name="Locker"] [aria-label=Locked], #list [data-place=here] [data-name="Locker"]'); X.wait_for_timeout(1200)
    act(X, 'read me.txt', 'Move to…'); D = X.locator('#drive-pick'); D.locator('[data-drive-place=here] [data-drive-node="Locker"]').wait_for(); X.wait_for_timeout(500); shot(X, 'move.png')
    D.locator('[data-drive-place=here] [data-drive-node="Locker"]').click(); X.keyboard.press('F2'); box = D.locator('[data-drive-naming]'); box.wait_for(); box.fill('Locker two'); X.keyboard.press('Enter'); D.locator('[data-drive-place=here] [data-drive-node="Locker two"]').wait_for()
    kept_ = boss.get(f'/api/dbcat/store/{made_}').json(); check(kept_.get('name_locked') is True and 'Locker' not in kept_['name'], f"Move's window: a folder with a locked name renamed there, its name locked on the server still ({kept_['name'][:14]}…)")
    D.get_by_role('button', name='New folder').click(); box.wait_for(); X.keyboard.press('Escape'); X.wait_for_timeout(400); check(D.count() == 1 and D.locator('[data-drive-place=here] [data-drive-node="New folder"]').count() == 0, '...Escape in a new folder\'s name: only that called off, the window stays')
    D.get_by_role('button', name='New folder').click(); box.wait_for(); box.fill('From Move'); X.keyboard.press('Enter'); D.locator('[data-drive-place=here] [data-drive-node="From Move"]').wait_for(); X.wait_for_timeout(400)
    look_ = D.get_by_role('textbox', name='Search'); look_.fill('pap'); D.locator('[data-drive-place=here] [data-drive-node="Papers"]').wait_for(); D.locator('[data-drive-place=here] [data-drive-node="Doomed"]').wait_for(state='detached'); X.wait_for_timeout(500); shot(X, 'move-search.png')
    look_.fill(''); D.locator('[data-drive-place=here] [data-drive-node="Doomed"]').wait_for(); X.wait_for_timeout(400); check(True, '...a folder found by its name there, and back to where it was')
    D.locator('[data-drive-place=here] [data-drive-node="Doomed"]').click(); X.keyboard.press('Delete'); D.locator('[data-drive-place=here] [data-drive-node="Doomed"]').wait_for(state='detached'); X.wait_for_timeout(300)
    X.click('#drive-pick-cancel'); D.wait_for(state='detached'); X.wait_for_selector('#list [data-place=here] [data-name="Doomed"]', state='detached'); X.wait_for_selector('#list [data-place=here] [data-name="From Move"]'); now_ = rows(X)
    check('Locker two' in now_ and 'Locker' not in now_ and 'Doomed' not in now_ and 'read me.txt' in now_, f'...called off: nothing moved, and the list here as it was left there ({now_})')
    for name in ('From Move', 'Locker two'): act(X, name, 'Move to trash'); X.wait_for_selector(f'#list [data-place=here] [data-name="{name}"]', state='detached'); X.wait_for_timeout(400)
    for n_ in boss.get('/api/dbcat/store/trash').json()['nodes']:
        if n_['name_locked'] or n_['name'] in ('Doomed', 'From Move'): boss.delete(f"/api/dbcat/store/{n_['id']}/forever").raise_for_status()
    X.click('#refresh'); X.wait_for_timeout(500)
    # (the account dialog: the storage, in the sync's place)
    X.locator('aside').get_by_text('boss', exact=True).click(); X.wait_for_selector('#account-storage')
    check('5 GB' in X.text_content('#account-storage'), f"the account: the storage, in the sync's place ({X.text_content('#account-storage')})")
    X.keyboard.press('Escape'); X.wait_for_selector('#account-storage', state='detached')

    # ---------- shared; a link ----------
    X.click('#nav-files'); X.wait_for_selector('#list [data-place=here] [data-item][data-name="Papers"]')
    act(X, 'Papers', 'Share with accounts…')
    X.wait_for_selector('#node-share-user')
    X.fill('#node-share-user', 'nobody'); X.click('#node-share-go')
    X.wait_for_selector('#node-share-error:not(:empty)')
    X.fill('#node-share-user', 'ann'); X.click('#node-share-go')
    X.wait_for_selector('#node-share-list [data-username=ann]')
    check(True, "shared with ann, by corecat's share dialog (and no one of a name not there)")
    X.wait_for_timeout(400); shot(X, 'share.png')
    X.keyboard.press('Escape'); X.wait_for_selector('#node-share', state='detached')
    X.wait_for_selector('#list [data-place=here] [data-name="Papers"] [data-mark=shared]')
    check(True, 'a folder shared: marked so')
    Y = browse('ko-KR', 'dark'); Y.wait_for_selector('#welcome'); connect(Y, 'ann')
    Y.click('#btn-mail'); Y.wait_for_selector('.mail-row >> text=Papers')
    check('boss' in Y.text_content('.mail-row'), f"ann's mailbox: boss shared “Papers” ({Y.text_content('.mail-row')[:60]})")
    Y.click('.mail-row .mail-act'); Y.wait_for_selector('#crumbs [data-crumb="Papers"]')
    check(Y.locator('#nav-shared[aria-current]').count() == 1, 'Open: there, under Shared with me')
    Y.click('#nav-files'); Y.wait_for_selector('#list-empty')
    Y.click('#nav-shared'); Y.wait_for_selector('#list [data-place=here] [data-item][data-name="Papers"]')
    check(Y.locator('#nav-shared').text_content() == '공유받은 항목', "ann (in Korean): Papers under Shared with me")
    Y.dblclick('#list [data-place=here] [data-item][data-name="Papers"]'); Y.wait_for_selector('#list [data-place=here] [data-item][data-name="big.bin"]')
    check(set(rows(Y)) == {'big.bin', 'dropped.txt'}, f'and what is in it ({rows(Y)})')
    check(Y.locator('#upload').count() == 0 and Y.locator('#new-folder').count() == 0, 'a viewer: nothing to add there')
    items = [__import__('re').sub(r'\s*(Space|Enter|Ctrl\+.*|Shift\+.*|F\d+|[A-Z])$', '', i).strip() for i in menu_of(Y, 'big.bin')]
    check(items[:2] == ['미리보기', '내려받기'] and not {'이름 바꾸기', '휴지통으로 이동', '옮기기…'} & set(items), f'and only to open or download ({items})')
    shot(Y, 'shared-ko-dark.png')
    # (new mail while the page is open: it comes in by itself)
    Y.wait_for_timeout(1000); Y.evaluate('() => { window.stayed = true }')
    act(X, 'stuff.zip', 'Share with accounts…'); X.wait_for_selector('#node-share-user'); X.fill('#node-share-user', 'ann'); X.click('#node-share-go'); X.wait_for_selector('#node-share-list [data-username=ann]')
    X.keyboard.press('Escape'); X.wait_for_selector('#node-share', state='detached')
    Y.wait_for_selector('#btn-mail .mail-badge', timeout=10_000)
    Y.click('#btn-mail'); Y.wait_for_selector('.mail-row >> text=stuff.zip')
    check(Y.evaluate('() => window.stayed === true'), 'new mail comes in by itself, with the page open')
    Y.keyboard.press('Escape'); Y.wait_for_selector('.mail-row', state='detached')
    act(X, 'read me.txt', 'Share a link…')
    X.wait_for_selector('#dialog-link'); X.get_by_role('button', name='Make a link').click()
    X.wait_for_selector('#link-made input')
    url = X.input_value('#link-made input')
    check(url.startswith(f'{SRV}/link#'), f'a link made, its address shown once ({url[:40]}…)')
    X.wait_for_selector('#link-list >> text=opened 0 times')
    check(True, 'listed under it, with how often it was opened')
    X.wait_for_timeout(400)  # (the dialog grown to it)
    shot(X, 'link.png')
    X.keyboard.press('Escape')
    X.wait_for_selector('#list [data-place=here] [data-name="read me.txt"] [data-mark=link]')
    check(True, 'a file with a link: marked with one')
    anon = browser.new_context(accept_downloads=True).new_page()
    anon.goto(url); anon.wait_for_selector('#shown:not([hidden])')
    with anon.expect_download() as dl:
        anon.click('#get')
    check(pathlib.Path(dl.value.path()).read_text() == 'hello from dbcat\n', 'opened by someone with no account: downloaded')

    # ---------- the trash ----------
    act(X, 'read me (2).txt', 'Move to trash')
    X.wait_for_selector('#list [data-place=here] [data-item][data-name="read me (2).txt"]', state='detached')
    X.wait_for_function("() => document.querySelector('#nav-trash')?.textContent.endsWith('1')")
    check(True, 'how much is in the trash, at the side')
    X.click('#nav-trash'); X.wait_for_selector('#list [data-place=here] [data-item][data-name="read me (2).txt"]')
    act(X, 'read me (2).txt', 'Restore')
    X.wait_for_selector('#list-empty')
    X.click('#nav-files'); X.wait_for_selector('#list [data-place=here] [data-item][data-name="read me (2).txt"]')
    check(True, 'to the trash, and restored')
    act(X, 'read me (2).txt', 'Move to trash'); X.click('#nav-trash'); X.wait_for_selector('#list [data-place=here] [data-item][data-name="read me (2).txt"]')
    act(X, 'read me (2).txt', 'Delete permanently')
    X.locator('[role=alertdialog] button, #confirm button').filter(has_text='Delete permanently').click()
    X.wait_for_selector('#list-empty')
    check(True, 'deleted for good, asked first')

    # ---------- the trash: how long each thing is kept still ----------
    import sqlite3, datetime
    def put4(name, raw):
        h_ = hashlib.sha256(raw).hexdigest(); u_ = boss.post('/api/dbcat/store/uploads', json={'name': name, 'size': len(raw), 'type': 'text/plain', 'blocks': [[h_, len(raw)]], 'sha256': h_}); u_.raise_for_status(); u_ = u_.json()
        if h_ in u_['missing']: boss.put(f"/api/dbcat/store/uploads/{u_['upload']}/blocks/{h_}", content=raw, headers={'Content-Type': 'application/octet-stream'}).raise_for_status()
        return boss.post(f"/api/dbcat/store/uploads/{u_['upload']}/done", json={}).json()['id']
    noon_ = datetime.datetime.combine(datetime.date.today(), datetime.time(12))
    LEFT = {'fresh.txt': None, 'twelve.txt': 12, 'three.txt': 3, 'one.txt': 1, 'last.txt': 0, 'late.txt': -1}
    ids_ = {n_: put4(n_, f'left {n_}'.encode()) for n_ in LEFT}; ids_['Old things'] = boss.post('/api/dbcat/store/folders', json={'name': 'Old things'}).json()['id']; LEFT['Old things'] = 5
    boss.post('/api/dbcat/store/folders', json={'name': 'inside', 'parent': ids_['Old things']}).raise_for_status()
    for i_ in ids_.values(): boss.delete(f'/api/dbcat/store/{i_}').raise_for_status()
    db_ = sqlite3.connect(next(x for x in pathlib.Path(data).rglob('*.db') if b'store_nodes' in x.read_bytes() or pathlib.Path(f'{x}-wal').exists()), timeout=20)
    for n_, d_ in LEFT.items():
        if d_ is not None: db_.execute('update store_nodes set trashed = ? where id = ?', ((noon_ + datetime.timedelta(days=d_ - 30)).timestamp(), ids_[n_]))
    db_.commit(); db_.close()
    G = browse(); connect(G, 'boss'); G.wait_for_selector('#nav-trash'); G.wait_for_selector('#columns'); check(G.locator('[data-col=goes]').count() == 0 and G.locator('[data-col=changed]').inner_text() == 'Modified', 'My files: no Time left, and Modified'); G.click('#nav-trash'); row(G, 'fresh.txt').wait_for(); G.wait_for_timeout(700)
    left_ = lambda page=G: page.locator('#list [data-place=here] [data-item]').evaluate_all("rs => Object.fromEntries(rs.filter(r => r.querySelector('[data-left]')).map(r => [r.dataset.name, r.querySelector('[data-left]').textContent + (r.querySelector('[data-left=soon]') ? ' !' : '')]))")
    WANT = {'fresh.txt': '30 days', 'twelve.txt': '12 days', 'three.txt': '3 days !', 'one.txt': '1 day !', 'last.txt': 'Today !', 'late.txt': 'Today !', 'Old things': '5 days'}
    got_ = {k_: v_ for k_, v_ in left_().items() if k_ in WANT}; check(got_ == WANT, f'the trash: how long each is kept still, a folder too, three days or fewer marked ({got_})')
    heads_ = G.locator('#columns [data-col]').evaluate_all('hs => hs.map(h => h.innerText.trim())'); check(heads_ == ['Name', 'Size', 'Type', 'Deleted', 'Time left'], f'a column at the right end, and Deleted for when it was put there ({heads_})')
    tip_ = row(G, 'twelve.txt').locator('[data-left]').get_attribute('title'); day_ = noon_ + datetime.timedelta(days=12); check(tip_ == f"Deleted permanently on {day_:%B} {day_.day}, {day_.year}", f'its tooltip: the day ({tip_})'); shot(G, 'trash.png')
    mine2_ = lambda page=G: [n_ for n_ in rows(page) if n_ in WANT]
    G.click('#columns [data-sort=goes]'); G.wait_for_timeout(600); up_ = mine2_(); G.click('#columns [data-sort=goes]'); G.wait_for_timeout(600); down_ = mine2_()
    check(up_ == ['Old things', 'late.txt', 'last.txt', 'one.txt', 'three.txt', 'twelve.txt', 'fresh.txt'] and down_ == ['Old things', 'fresh.txt', 'twelve.txt', 'three.txt', 'one.txt', 'last.txt', 'late.txt'], f'sorted by it, soonest first, and the other way ({up_}, {down_})')
    G.click('#nav-files'); G.wait_for_selector('#columns [data-col=goes]', state='detached'); G.wait_for_timeout(500); check(G.locator('#columns [data-sort=name] [data-arrow=up]').count() == 1, 'back in My files: no such column, and the order chosen there as it was'); G.click('#nav-trash'); row(G, 'fresh.txt').wait_for(); G.wait_for_timeout(600); check(mine2_() == down_, "the trash's own order kept")
    # (hidden and shown as the others; kept)
    G.click('#columns-menu'); G.get_by_role('menuitem', name='Time left').click(); G.wait_for_selector('#columns [data-col=goes]', state='detached'); G.reload(); G.wait_for_selector('#nav-trash'); G.click('#nav-trash'); row(G, 'fresh.txt').wait_for(); G.wait_for_timeout(600); gone_ = G.locator('#columns [data-col=goes]').count() == 0
    G.click('#columns-menu'); G.get_by_role('menuitem', name='Time left').click(); G.wait_for_selector('#columns [data-col=goes]'); G.wait_for_timeout(500); check(gone_ and left_()['twelve.txt'] == '12 days', 'hidden (still so after a reload), and shown again')
    # (columns kept from before there was this one: shown to begin with)
    G.evaluate("() => localStorage.setItem('dbcat:columns', JSON.stringify({ shown: ['name', 'size'], widths: { size: 80 } }))"); G.reload(); G.wait_for_selector('#nav-trash'); G.click('#nav-trash'); G.wait_for_selector('#columns [data-col=goes]'); G.wait_for_timeout(500); heads_ = G.locator('#columns [data-col]').evaluate_all('hs => hs.map(h => h.dataset.col)'); check(heads_ == ['name', 'size', 'goes'], f'columns chosen before: as they were, and this one ({heads_})')
    # (Info)
    row(G, 'twelve.txt').click(); G.keyboard.press('i'); G.wait_for_selector('#quick-look-about >> text=My files'); said_ = G.inner_text('#quick-look-about'); check('Time left' in said_ and '12 days (' in said_ and 'Deleted' in said_, 'Info: how long, and the day'); check('My files' in said_ and 'Shared' not in said_ and G.locator('#quick-look-download, #quick-look-open, #quick-look-info').count() == 0, '...where it was, and nothing that only works once it is restored'); G.wait_for_timeout(400); shot(G, 'trash-info.png'); G.keyboard.press('Escape'); G.wait_for_selector('#quick-look', state='detached')
    # (the grid, and a phone: with the second line)
    G.click('#view'); G.wait_for_selector('#list [data-place=here] [role=listbox].grid'); G.wait_for_timeout(500); got_ = row(G, 'twelve.txt').inner_text(), row(G, 'last.txt').inner_text(); check('12 days left' in got_[0] and 'Goes today' in got_[1], f'the grid: under its name ({got_})'); shot(G, 'trash-grid.png'); G.click('#view'); G.wait_for_timeout(500)
    G.set_viewport_size({'width': 390, 'height': 780}); G.wait_for_timeout(800); got_ = row(G, 'one.txt').inner_text(); check('B · 1 day left' in got_ and G.evaluate('() => document.documentElement.scrollWidth') == 390, f'a phone: with the second line ({got_!r})'); check(G.locator('#picked-bar').count() == 1 and G.locator('#picked-download').count() == 0, '...one picked there: no Download, which the trash has none of'); shot(G, 'trash-phone.png'); G.set_viewport_size({'width': 1200, 'height': 780}); G.wait_for_timeout(500)
    # (the page left open past midnight; then the server's setting changed)
    G.clock.set_fixed_time(noon_ + datetime.timedelta(days=1)); G.click('#refresh'); G.wait_for_timeout(900); got_ = left_(); check(got_['twelve.txt'] == '11 days' and got_['one.txt'] == 'Today !', f"the next day, looked at again: a day fewer ({got_['twelve.txt']}, {got_['one.txt']})")
    G.clock.set_fixed_time(datetime.datetime.now()); was_ = boss.get('/api/core/admin/storage').json(); boss.put('/api/core/admin/storage', json={'store_trash_days': 40}).raise_for_status(); G.click('#refresh'); G.wait_for_timeout(900); got_ = left_(); check(got_['twelve.txt'] == '22 days' and got_['fresh.txt'] == '40 days', f"the server's setting changed: by the new one ({got_['twelve.txt']}, {got_['fresh.txt']})"); boss.put('/api/core/admin/storage', json={'store_trash_days': 30}).raise_for_status()
    # (a server that doesn't say: no column)
    def older_(r):
        a_ = r.fetch(); j_ = a_.json(); [n_.pop('goes', None) for n_ in j_['nodes']]; r.fulfill(response=a_, json=j_)
    G.context.route('**/store/trash', older_); G.click('#refresh'); G.wait_for_selector('#columns [data-col=goes]', state='detached'); G.wait_for_timeout(400); check(left_() == {} and G.locator('[data-col=changed], [data-col=size]').count() >= 1, 'a server that doesn’t say: no such column'); G.context.close()
    K_ = browse('ko-KR', 'dark'); connect(K_, 'boss'); K_.click('#nav-trash'); row(K_, 'fresh.txt').wait_for(); K_.wait_for_timeout(700); got_ = left_(K_); heads_ = K_.locator('#columns [data-col]').evaluate_all('hs => hs.map(h => h.innerText.trim())'); check(got_['twelve.txt'] == '12일' and got_['last.txt'] == '오늘 !' and heads_[-2:] == ['삭제한 날', '남은 기한'], f'in Korean ({heads_}, {got_})'); shot(K_, 'trash-ko-dark.png')
    K_.set_viewport_size({'width': 390, 'height': 780}); K_.wait_for_timeout(800); shot(K_, 'trash-ko-phone.png'); K_.context.close()
    for i_ in ids_.values(): boss.delete(f'/api/dbcat/store/{i_}/forever').raise_for_status()

    # ---------- the quick look's shape, and the trash while it's open ----------
    from PIL import Image
    def pdf_of(w, h, turn=0):
        objs = [b'<</Type/Catalog/Pages 2 0 R>>', b'<</Type/Pages/Kids[3 0 R]/Count 1>>', f'<</Type/Page/Parent 2 0 R/MediaBox[0 0 {w} {h}]/Rotate {turn}/Resources<<>>/Contents 4 0 R>>'.encode(),
                b'<</Length 33>>stream\n0.2 0.5 0.8 rg 40 40 200 100 re f  \nendstream']
        out, at = b'%PDF-1.4\n', []
        for k, o in enumerate(objs):
            at.append(len(out)); out += f'{k + 1} 0 obj'.encode() + o + b'\nendobj\n'
        start = len(out)
        return out + b'xref\n0 5\n0000000000 65535 f \n' + b''.join(f'{x:010d} 00000 n \n'.encode() for x in at) + f'trailer<</Size 5/Root 1 0 R>>\nstartxref\n{start}\n%%EOF'.encode()
    looks = files_dir / 'looks'; looks.mkdir()
    (looks / 'a-wide.png').write_bytes(png(1600, 500)); (looks / 'b-tall.png').write_bytes(png(700, 1000)); (looks / 'c-tiny.png').write_bytes(png(40, 30))
    (looks / 'd-portrait.pdf').write_bytes(pdf_of(595, 842)); (looks / 'e-turned.pdf').write_bytes(pdf_of(595, 842, 90))
    exif = Image.Exif(); exif[0x0112] = 6
    Image.new('RGB', (1200, 800), (40, 120, 80)).save(looks / 'f-photo.jpg', exif=exif)
    (looks / 'g-thin.png').write_bytes(png(60, 1500))
    SHAPES = {'a-wide.png': 3.2, 'b-tall.png': .7, 'c-tiny.png': 4 / 3, 'd-portrait.pdf': 595 / 842, 'e-turned.pdf': 842 / 595, 'f-photo.jpg': 2 / 3}
    X.click('#nav-files'); X.wait_for_selector('#list [data-place=here] [data-item][data-name="Papers"]')
    X.click('#new-folder'); X.fill('#dialog-name input', 'Looks'); X.keyboard.press('Enter'); X.wait_for_selector('#dialog-name', state='detached')
    X.dblclick('#list [data-place=here] [data-item][data-name="Looks"]'); X.wait_for_selector('#crumbs [data-crumb="Looks"]')
    X.set_input_files('#upload-input', sorted(str(x) for x in looks.iterdir()))
    for name in [*SHAPES, 'g-thin.png']: X.wait_for_selector(f'#list [data-place=here] [data-item][data-name="{name}"]')
    X.wait_for_timeout(2500); X.click('#refresh'); X.wait_for_timeout(800)
    def look_settled():
        last = None
        for _ in range(40):
            now_ = X.locator('#quick-look').bounding_box()
            if now_ == last: return now_
            last = now_; X.wait_for_timeout(150)
        return last
    def looked():
        return X.locator('#quick-look-name').last.text_content()
    def picked_now():
        return X.locator('#list [data-place=here] [data-item][aria-selected=true]').evaluate_all('rs => rs.map(r => r.dataset.name)')
    for how in ('list', 'grid'):
        if how == 'grid':
            X.click('#view'); X.wait_for_selector('#list [data-place=here] [role=listbox].grid'); X.wait_for_timeout(600)
        row(X, 'a-wide.png').click(); X.keyboard.press('Space'); X.wait_for_selector('#quick-look')
        first = X.locator('#quick-look').evaluate('e => e.offsetWidth / e.offsetHeight'); X.wait_for_timeout(700); then = X.locator('#quick-look').evaluate('e => e.offsetWidth / e.offsetHeight')
        check(abs(first - then) < .03, f'{how}: it opens in its shape, not jumping to it ({first:.2f}, {then:.2f})')
        said, good = [], True
        for k, (name, ratio) in enumerate(SHAPES.items()):
            if k: X.keyboard.press('ArrowDown' if how == 'list' else 'ArrowRight')
            X.wait_for_function('n => [...document.querySelectorAll("#quick-look-name")].at(-1)?.textContent === n', arg=name); X.wait_for_timeout(700)
            b, c = look_settled(), X.locator('#quick-look-content').bounding_box(); got = c['width'] / c['height']
            on = b['x'] >= 0 and b['y'] >= 0 and b['x'] + b['width'] <= 1200 and b['y'] + b['height'] <= 780
            said.append(f"{name} {c['width']:.0f}×{c['height']:.0f}"); good = good and on and abs(got - ratio) < .03 * ratio
            shot(X, f'look-{how}-{name}.png')
        check(good, f"{how}: a picture and a PDF in their own proportions, on the screen ({', '.join(said)})")
        X.keyboard.press('ArrowDown' if how == 'list' else 'ArrowRight'); X.wait_for_selector('#quick-look img[alt="g-thin.png"]'); X.wait_for_timeout(700); look_settled()
        img, c = X.locator('#quick-look img[alt="g-thin.png"]').bounding_box(), X.locator('#quick-look-content').bounding_box()
        check(c['width'] >= 300 and img['height'] <= c['height'] + 1 and abs(img['width'] / img['height'] - .04) < .005, f"{how}: a very thin one: whole, the panel as narrow as its buttons fit in ({c['width']:.0f}, {img['width']:.0f}×{img['height']:.0f})")
        X.keyboard.press('Home'); X.wait_for_selector('#quick-look img[alt="a-wide.png"]'); X.keyboard.press('ArrowDown' if how == 'list' else 'ArrowRight')
        X.keyboard.press('ArrowDown' if how == 'list' else 'ArrowRight'); X.wait_for_selector('#quick-look img[alt="c-tiny.png"]'); X.wait_for_timeout(700)
        tiny = X.locator('#quick-look img[alt="c-tiny.png"]').bounding_box()
        check(round(tiny['width']) == 40, f"{how}: a tiny one isn't blown up ({tiny['width']:.0f})")
        X.keyboard.press('Escape'); X.wait_for_selector('#quick-look', state='detached')
    # (the trash, with it open: in the grid, then the list)
    X.evaluate("() => { window.shut = 0; new MutationObserver(() => { if (!document.querySelector('#quick-look')) window.shut++ }).observe(document.body, { childList: true, subtree: true }) }")
    row(X, 'c-tiny.png').click(); X.keyboard.press('Space'); X.wait_for_selector('#quick-look'); X.evaluate('() => { window.shut = 0 }')
    X.keyboard.press('Delete'); X.wait_for_selector('#quick-look img, #quick-look-pages'); X.wait_for_selector('#list [data-place=here] [data-name="c-tiny.png"]', state='detached')
    check(looked() == 'd-portrait.pdf' and picked_now() == ['d-portrait.pdf'], f'the grid: trashed with the look open, the next is picked and looked at ({looked()}, {picked_now()})')
    X.keyboard.press('Escape'); X.wait_for_selector('#quick-look', state='detached')
    X.click('#view'); X.wait_for_selector('#list [data-place=here] [role=listbox].flex'); X.wait_for_timeout(600)
    row(X, 'd-portrait.pdf').click(); X.keyboard.press('Space'); X.wait_for_selector('#quick-look'); X.evaluate('() => { window.shut = 0 }')
    X.keyboard.press('Delete'); X.keyboard.press('Delete'); X.wait_for_selector('#list [data-place=here] [data-name="e-turned.pdf"]', state='detached')
    check(looked() == 'f-photo.jpg' and picked_now() == ['f-photo.jpg'], f'the list: pressed twice, two on ({looked()}, {picked_now()})')
    X.wait_for_timeout(900); b, r = look_settled(), row(X, 'f-photo.jpg').bounding_box()
    check(b['y'] <= r['y'] + 1 and b['y'] + b['height'] >= r['y'] and rows(X) == ['a-wide.png', 'b-tall.png', 'f-photo.jpg', 'g-thin.png'], f'and only those two gone, the look by its file ({rows(X)})')
    X.keyboard.press('ArrowDown'); X.wait_for_selector('#quick-look img[alt="g-thin.png"]')
    act(X, 'g-thin.png', 'Move to trash'); X.wait_for_selector('#list [data-place=here] [data-name="g-thin.png"]', state='detached')
    check(looked() == 'f-photo.jpg' and picked_now() == ['f-photo.jpg'], f"the last, by its menu: the one before ({looked()})")
    X.wait_for_timeout(500); X.keyboard.press('ArrowUp'); X.wait_for_selector('#quick-look img[alt="b-tall.png"]')
    check(X.evaluate('() => window.shut') == 0, 'the arrows go on from there, and the look never closed on the way')
    # (used elsewhere: asked; called off, all as it was; yes, the next)
    boss.patch(f"/api/dbcat/store/{paper['id']}", json={'parent': boss.get(f"/api/dbcat/store/{row(X, 'b-tall.png').get_attribute('data-item')}").json()['parent']}).raise_for_status()
    boss.patch(f"/api/dbcat/store/{paper['id']}", json={'name': 'b-used.pdf'}).raise_for_status()
    X.locator('#list [data-place=here] [role=listbox]').focus(); X.keyboard.press('Shift+R'); row(X, 'b-used.pdf').wait_for(); X.wait_for_timeout(500)
    X.keyboard.press('ArrowDown'); X.wait_for_function('n => [...document.querySelectorAll("#quick-look-name")].at(-1)?.textContent === n', arg='b-used.pdf')
    asked = "() => [...document.querySelectorAll('[role=alertdialog], [role=dialog]')].some(d => d.textContent.includes('bibcat: Attention is all you need'))"
    X.keyboard.press('Delete'); X.wait_for_function(asked); X.wait_for_timeout(300)
    check(looked() == 'b-used.pdf' and picked_now() == ['b-used.pdf'], 'one used elsewhere: asked first, the look as it was')
    X.keyboard.press('Escape'); X.wait_for_function(f'() => !({asked})()'); X.wait_for_timeout(300)
    check(looked() == 'b-used.pdf' and picked_now() == ['b-used.pdf'] and 'b-used.pdf' in rows(X), 'called off: still it, picked and looked at')
    X.keyboard.press('Delete'); X.wait_for_function(asked); X.wait_for_timeout(300)
    X.locator('[role=alertdialog] button, #confirm button').filter(has_text='Move to trash').click()
    X.wait_for_selector('#list [data-place=here] [data-name="b-used.pdf"]', state='detached')
    check(looked() == 'f-photo.jpg', f'yes: on to the next ({looked()})')
    X.wait_for_timeout(400); X.keyboard.press('Delete'); X.wait_for_selector('#quick-look img[alt="b-tall.png"]')
    X.wait_for_timeout(400); X.keyboard.press('Delete'); X.wait_for_selector('#quick-look img[alt="a-wide.png"]'); X.wait_for_timeout(400)
    X.keyboard.press('Delete'); X.wait_for_selector('#quick-look', state='detached'); X.wait_for_selector('#list-empty')
    check(picked_now() == [] and X.evaluate('() => !document.activeElement?.closest("#list")'), 'the only one: the look closed, nothing picked')
    X.keyboard.press('Control+z'); X.wait_for_selector('#list [data-place=here] [data-item][data-name="a-wide.png"]')
    check(X.locator('#quick-look').count() == 0, 'and undone: back, the look still closed')

    # ---------- round 6: what's read fades in; the box drawn to pick; a phone's grid; folder sizes; the system's Back ----------
    X.keyboard.press('Escape'); X.click('#nav-files'); X.wait_for_selector('#list [data-place=here] [data-item][data-name="stuff.zip"]')
    X.click('#new-folder'); X.fill('#dialog-name input', 'Round six'); X.keyboard.press('Enter'); X.wait_for_selector('#dialog-name', state='detached')
    X.dblclick('#list [data-place=here] [data-item][data-name="Round six"]'); X.wait_for_selector('#crumbs [data-crumb="Round six"]')
    six = files_dir / 'six'; six.mkdir()
    (six / 'a.png').write_bytes(png(1600, 300)); (six / 'b.png').write_bytes(png(300, 1601)); (six / 'c.pdf').write_bytes(pdf_of(500, 700)); (six / 'd.txt').write_text('some text to see')
    deep = '/'.join(f'a folder of some length {k}' for k in range(30))
    with zipfile.ZipFile(six / 'e.zip', 'w') as z: z.writestr(f'{deep}/the last of them.txt', 'x')
    (six / 'f.webm').write_bytes(__import__('base64').b64decode(X.evaluate('''async () => { const c = Object.assign(document.createElement('canvas'), { width: 320, height: 180 }), g = c.getContext('2d'), rec = new MediaRecorder(c.captureStream(20), { mimeType: 'video/webm' }), got = []
        rec.ondataavailable = (e) => got.push(e.data); rec.start(); for (let k = 0; k < 24; k++) { g.fillStyle = `hsl(${k * 8} 70% 50%)`; g.fillRect(0, 0, 320, 180); await new Promise((d) => setTimeout(d, 50)) }
        rec.stop(); await new Promise((d) => { rec.onstop = d }); const b = new Uint8Array(await new Blob(got).arrayBuffer()); return btoa([...b].map((x) => String.fromCharCode(x)).join('')) }''')))
    X.set_input_files('#upload-input', sorted(str(x) for x in six.iterdir()))
    for name in ('a.png', 'b.png', 'c.pdf', 'd.txt', 'e.zip', 'f.webm'): X.wait_for_selector(f'#list [data-place=here] [data-item][data-name="{name}"]')
    X.wait_for_timeout(2500); X.click('#refresh'); X.wait_for_timeout(600)
    X.reload(); X.wait_for_selector('#list [data-place=here] [data-item][data-name="Round six"]'); X.dblclick('#list [data-place=here] [data-item][data-name="Round six"]'); X.wait_for_selector('#list [data-place=here] [data-item][data-name="e.zip"]')
    # (each read slowly: how see-through it is, frame by frame, from when it's there)
    def slowly(route): time.sleep(.5); route.continue_()
    X.context.route('**/api/core/files/blob/**', slowly)
    X.evaluate("""() => { window.seen = {}; const of = Object.fromEntries([...document.querySelectorAll('#list [data-place=here] [data-item]')].map(r => [r.dataset.item, r.dataset.name]))
        const look = () => { for (const e of document.querySelectorAll('[data-look-shown]')) (window.seen[of[e.dataset.lookShown]] ??= []).push(+getComputedStyle(e).opacity); requestAnimationFrame(look) }; look() }""")
    row(X, 'a.png').click(); X.keyboard.press('Space')
    for k, name in enumerate(('a.png', 'b.png', 'c.pdf', 'd.txt', 'e.zip', 'f.webm')):
        if k: X.keyboard.press('ArrowDown')
        X.wait_for_function('n => window.seen[n]?.at(-1) === 1', arg=name, timeout=15_000); X.wait_for_timeout(200)
    seen = X.evaluate('() => window.seen')
    check(all(any(.05 < o < .95 for o in v) and v[0] < .3 for v in seen.values()) and len(seen) == 6, f"the quick look: a picture, a PDF, a text, a zip, a video each fade in once read ({ {k: round(v[0], 2) for k, v in seen.items()} })")
    X.context.unroute('**/api/core/files/blob/**'); X.wait_for_timeout(600)
    c = X.locator('#quick-look-content').bounding_box(); check(abs(c['width'] / c['height'] - 16 / 9) < .04, f"a video: the panel in its proportions ({c['width']:.0f}×{c['height']:.0f})")
    X.keyboard.press('ArrowUp'); X.wait_for_selector('#quick-look-zip [data-zip]')
    # (the zip's tree, deep: scrolled sideways, its names whole)
    for _ in range(32):
        more = X.locator('#quick-look-zip li > div').last; was = X.locator('#quick-look-zip [data-zip]').count()
        if 'the last of them' in more.text_content(): break
        more.evaluate('e => e.click()'); X.wait_for_function('n => document.querySelectorAll("#quick-look-zip [data-zip]").length > n || document.querySelector("#quick-look-zip").textContent.includes("the last of them")', arg=was); X.wait_for_timeout(60)
    X.wait_for_timeout(500)
    wide = X.evaluate("() => { const e = document.querySelector('#quick-look-zip').closest('[data-scroller]'), c = getComputedStyle(e); e.scrollLeft = 9999; return [e.scrollWidth > e.clientWidth, e.scrollLeft > 0, c.overflowX, c.scrollbarWidth] }")
    X.wait_for_timeout(300); shot(X, 'zip-deep.png')
    check(wide == [True, True, 'auto', 'none'], f"a deep zip: its tree scrolls sideways, without the browser's own bar ({wide})")
    X.keyboard.press('Escape'); X.wait_for_selector('#quick-look', state='detached'); X.keyboard.press('Escape')
    # (the box drawn: only from where it began to the pointer)
    last_ = row(X, 'f.webm').bounding_box(); y0 = last_['y'] + last_['height'] + 60
    X.mouse.move(700, y0); X.mouse.down(); X.mouse.move(650, y0 - 40, steps=4); X.mouse.move(560, last_['y'] + 5, steps=6)
    band = X.locator('[data-band]').bounding_box(); shot(X, 'band.png'); X.mouse.up()
    check(abs(band['x'] - 560) < 2 and abs(band['width'] - 140) < 2 and abs(band['height'] - (y0 - last_['y'] - 5)) < 2, f"the list: the box drawn only as far as the pointer went ({band['width']:.0f}×{band['height']:.0f})")
    check(picked_now() == ['f.webm'], f'and the row it meets picked ({picked_now()})')
    X.keyboard.press('Escape')
    # (the box drawn by a pointer that wanders: over none, one, many; till it's let go, nothing changes but the box and what it covers)
    WATCH = """() => { window.odd = []; window.hits = new Set(); const say = (n) => n.nodeType === 1 ? n.tagName + '#' + n.id + '.' + String(n.className).slice(0, 40) : n.nodeName
        const ok = (n) => (n.nodeType === 1 ? n : n.parentElement)?.closest?.('[data-band], [data-item]')
        window.seer = new MutationObserver((ms) => { for (const m of ms) if (!ok(m.target)) window.odd.push(m.type + ' ' + (m.attributeName ?? '') + ' ' + say(m.target)) })
        window.seer.observe(document.documentElement, { subtree: true, childList: true, attributes: true, characterData: true })
        const look = () => { if (!window.seer) return; window.hits.add(document.querySelectorAll('#list [data-place=here] [data-item][aria-selected=true]').length); const b = document.querySelector('[data-band]')?.getBoundingClientRect(); if (b) (window.boxes ??= []).push([b.x, b.y, b.right, b.bottom]); requestAnimationFrame(look) }; look() }"""
    def wander(how, keep):
        X.locator('#nav-files').hover(); X.wait_for_timeout(400)
        last_ = row(X, 'f.webm').bounding_box(); first_ = row(X, 'a.png').bounding_box(); area = X.locator('#list').bounding_box()
        px, py = area['x'] + area['width'] - 60, last_['y'] + last_['height'] + 170
        X.mouse.move(px, py); X.mouse.down(); X.mouse.move(px - 20, py - 12, steps=3); X.wait_for_timeout(250)
        X.evaluate('() => { window.boxes = [] }'); X.evaluate(WATCH); off = []
        for to in ((px - 300, py - 60), (last_['x'] + 60, last_['y'] + 8), (px - 200, py + 60), (first_['x'] + 50, first_['y'] + 10), (px - 10, py - 40), (first_['x'] + 50, last_['y'] + 10), (240, py + 20), (px - 120, py - 20), (first_['x'] + 50, first_['y'] + 10), (last_['x'] + 60, last_['y'] + 8)):
            X.mouse.move(*to, steps=8); X.wait_for_timeout(60)
            b = X.locator('[data-band]').bounding_box(); off.append(max(abs(b['x'] - min(px, to[0])), abs(b['y'] - min(py, to[1])), abs(b['x'] + b['width'] - max(px, to[0])), abs(b['y'] + b['height'] - max(py, to[1]))))
        odd, hits = X.evaluate('() => { window.seer.disconnect(); window.seer = null; return [window.odd, [...window.hits].sort((a, b) => a - b)] }')
        check(not odd and len(hits) > 2 and hits[0] == 0, f'{how}: a box drawn by a wandering pointer, over {hits} of them: nothing else changes ({len(odd)} {sorted(set(odd))[:4]})')
        check(max(off) < 2, f'{how}: and it is always from the press to the pointer, in the empty room too (off by {max(off):.1f} px)')
        if not keep:
            X.keyboard.press('Escape'); X.wait_for_timeout(250)
            check(X.locator('[data-band]').count() == 0 and picked_now() == ['c.pdf'], f'{how}: Escape: what was picked before ({picked_now()})'); X.mouse.up(); X.wait_for_timeout(200)
            check(picked_now() == ['c.pdf'], f'{how}: and still, the button let go')
        else:
            shown_ = picked_now(); X.mouse.up(); X.wait_for_timeout(400); check(picked_now() == shown_ and 'f.webm' in shown_, f'{how}: let go: those it covered are picked ({picked_now()})')
        X.keyboard.press('Escape'); X.wait_for_timeout(300)
    for how in ('list', 'grid'):
        if how == 'grid': X.click('#view'); X.wait_for_selector('#list [data-place=here] [role=listbox].grid'); X.wait_for_timeout(600)
        wander(how, True); row(X, 'c.pdf').click(); wander(how, False)
    X.click('#view'); X.wait_for_selector('#list [data-place=here] [role=listbox].flex'); X.wait_for_timeout(500)
    # (a folder's size: in the list, the sort by it, the grid)
    sizes = sum(x.stat().st_size for x in six.iterdir())
    X.click('#nav-files'); X.wait_for_selector('#list [data-place=here] [data-item][data-name="Round six"]'); X.wait_for_timeout(500)
    of = lambda name: row(X, name).locator('[data-cell=size]').text_content()
    check(of('Round six') not in ('', '-') and of('Papers').startswith('3'), f"a folder's size in the list: all that's in it (Round six {of('Round six')} of {sizes} B, Papers {of('Papers')})")
    X.click('#columns [data-sort=size]'); X.wait_for_timeout(500); up_ = [n for n in rows(X) if n in ('Round six', 'Papers', 'Looks')]
    X.click('#columns [data-sort=size]'); X.wait_for_timeout(500); down_ = [n for n in rows(X) if n in ('Round six', 'Papers', 'Looks')]
    check(up_ == down_[::-1] and 'Papers' in (up_[0], up_[-1]), f'and sorted by it ({up_}, {down_})')
    X.click('#columns [data-sort=name]')
    X.click('#view'); X.wait_for_selector('#list [data-place=here] [role=listbox].grid'); X.wait_for_timeout(500)
    check('3' in row(X, 'Papers').text_content().replace('Papers', ''), f"and under its name in the grid ({row(X, 'Papers').text_content()})"); shot(X, 'grid-folders.png')
    X.dblclick('#list [data-place=here] [data-item][data-name="Round six"]'); X.wait_for_selector('#list [data-place=here] [data-item][data-name="e.zip"]')
    X.set_viewport_size({'width': 390, 'height': 780}); X.wait_for_selector('#list [data-place=here] [data-thumb=fill] img'); X.wait_for_timeout(1500)
    boxes = X.evaluate("""() => ['a.png', 'b.png', 'c.pdf', 'f.webm'].map(n => { const r = document.querySelector(`#list [data-place=here] [data-name="${n}"]`), i = r.querySelector('img, video').getBoundingClientRect(), c = r.querySelector('[data-card]').getBoundingClientRect(), t = r.querySelector('[title]').getBoundingClientRect()
        return [Math.abs(i.width - c.width) < 2, Math.abs(i.height - c.height) < 2, i.bottom <= t.top + 1, getComputedStyle(r.querySelector('img, video')).objectFit] })""")
    shot(X, 'phone-grid.png')
    check(all(b == [True, True, True, 'cover'] for b in boxes), f"a phone's grid: each picture fills its box, cut round its middle, its name below it clear ({boxes})")
    # ---------- a long folder: 2,000 files, only the rows near sight with anything in them ----------
    import sqlite3, uuid
    def plant(name, n, kind='zip', type_='application/zip'):
        """a folder of n files, straight into the server's database (each its own content, which needn't be there to be listed)"""
        into = boss.post('/api/dbcat/store/folders', json={'name': name}).json()
        db = sqlite3.connect(next(pathlib.Path(data).glob('*.db')), timeout=30); now_ = time.time()
        me = db.execute('select account from store_nodes where id=?', (into['id'],)).fetchone()[0]
        for k in range(n):
            h, o, z = hashlib.sha256(f'{name} {k}'.encode()).hexdigest(), uuid.uuid4().hex[:24], 1000 + k
            db.execute('insert into store_blocks (account, hash, size, at) values (?,?,?,?)', (me, h, z, now_))
            db.execute('insert into store_objects (id, account, size, type, sha256, locked, blocks, at) values (?,?,?,?,?,0,?,?)', (o, me, z, type_, h, json.dumps([[h, z]]), now_))
            db.execute('insert into store_object_blocks (object, seq, account, hash, size) values (?,0,?,?,?)', (o, me, h, z))
            db.execute("insert into store_nodes (id, account, space, parent, kind, name, name_locked, object, made, changed) values (?,?,'files',?,'file',?,0,?,?,?)", (uuid.uuid4().hex[:24], me, into['id'], f'file {k:04}.{kind}', o, now_, now_))
        db.commit(); db.close()
        return into['id']
    long_ = plant('Long', 1998, 'bin', 'application/octet-stream')
    boss.post('/api/dbcat/store/folders', json={'name': 'A near', 'parent': long_}); boss.post('/api/dbcat/store/folders', json={'name': 'Z far', 'parent': long_})
    for c in list(browser.contexts): c.close() # (those before still look at their page at each frame: this one is timed)
    L = browse(); connect(L, 'boss'); L.wait_for_selector('#list [data-place=here] [data-item][data-name="Long"]'); L.wait_for_timeout(600)
    lcdp = L.context.new_cdp_session(L); lcdp.send('Performance.enable')
    def work(do):
        """main-thread work (ms) and late frames (over 50 ms) while `do` is done"""
        m = lambda: {x['name']: x['value'] for x in lcdp.send('Performance.getMetrics')['metrics']}
        L.evaluate('() => { window.late = []; let was = performance.now(); window.going = true; const f = (t) => { if (t - was > 50) window.late.push(Math.round(t - was)); was = t; if (window.going) requestAnimationFrame(f) }; requestAnimationFrame(f) }')
        a, t0 = m(), time.perf_counter(); do(); took = time.perf_counter() - t0; b = m()
        return round((b['TaskDuration'] - a['TaskDuration']) * 1000), L.evaluate('() => { window.going = false; return window.late }'), round(took * 1000)
    HERE = "document.querySelector('#list [data-place=here]')"
    # (how many are picked: all the list looked through, then back where it was)
    lpicked = lambda: L.evaluate(f"""async () => {{ const l = {HERE}, v = l.querySelector('[data-scroller]'), was = v.scrollTop, out = new Set(), tick = () => new Promise((d) => requestAnimationFrame(() => setTimeout(d)))
        for (let y = 0; ; y += 600) {{ v.scrollTop = y; await tick(); for (const r of l.querySelectorAll('[data-item][aria-selected=true]')) out.add(r.dataset.name); if (y > v.scrollHeight) break }} v.scrollTop = was; await tick(); return out.size }}""")
    # (none: every row in sight has what's in it)
    EMPTY = f"() => {{ const v = {HERE}.querySelector('[data-scroller]').getBoundingClientRect(); return [...{HERE}.querySelectorAll('[data-long-row=far]')].filter(r => {{ const b = r.getBoundingClientRect(); return b.bottom > v.top && b.top < v.bottom }}).length }}"
    AT = f"() => {HERE}.querySelector('[data-scroller]').scrollTop"
    insight = lambda name: L.evaluate(f"(n) => {{ const v = {HERE}.querySelector('[data-scroller]').getBoundingClientRect(), b = {HERE}.querySelector(`[data-name=\"${{n}}\"]`)?.getBoundingClientRect(); return !!b && b.top >= v.top - 1 && b.bottom <= v.bottom + 1 }}", name)
    marked = lambda: L.evaluate(f"() => [...{HERE}.querySelectorAll('[data-item][aria-selected=true]')].map(r => r.dataset.name)")
    def opened(): row(L, 'Long').dblclick(); L.wait_for_selector('#crumbs [data-crumb="Long"]'); L.wait_for_selector('#list [data-place=here] [data-name="file 0003.bin"]')
    numbers = {}
    numbers['open'] = work(opened); L.wait_for_timeout(800)
    got = L.evaluate(f"() => [{HERE}.querySelectorAll('[data-item][role=option]').length, {HERE}.querySelectorAll('[data-long-row=near]').length, document.querySelectorAll('*').length]")
    check(got[0] == 2000 and got[1] < 120 and got[2] < 9000, f'2,000 files: each an option of the list, only those near sight drawn (options, drawn, elements: {got})')
    for how in ('list', 'grid'):
        if how == 'grid': numbers['to grid'] = work(lambda: (L.click('#view'), L.wait_for_selector('#list [data-place=here] [role=listbox].grid'))); L.wait_for_timeout(900)
        est = L.evaluate(f"() => {{ const h = (s) => {HERE}.querySelector(s).getBoundingClientRect().height; return [h('[data-long-row=near]'), h('[data-long-row=far]')] }}")
        check(abs(est[0] - est[1]) < 1, f'{how}: a row not drawn yet is as high as one that is ({est})')
        row(L, 'file 0002.bin').click(); L.keyboard.press('End'); L.wait_for_timeout(300)
        check(insight('file 1997.bin') and marked() == ['file 1997.bin'] and not L.evaluate(EMPTY), f'{how}: End: the last, in sight, picked ({marked()})')
        L.keyboard.press('Shift+Home'); L.wait_for_timeout(400); check(lpicked() == 2000 and L.evaluate(AT) < 15, f'{how}: Shift+Home: all 2,000 of them ({lpicked()}, at {L.evaluate(AT)})')
        L.keyboard.press('Escape'); row(L, 'file 0002.bin').click()
        if how == 'grid':
            across = L.evaluate(f"() => {{ const r = [...{HERE}.querySelectorAll('[data-row]')]; return r.filter(x => x.offsetTop === r[0].offsetTop).length }}")
            L.keyboard.press('ArrowDown'); L.wait_for_timeout(150); want = L.evaluate(f"(k) => {{ const r = [...{HERE}.querySelectorAll('[data-item]')].map(x => x.dataset.name); return r[r.indexOf('file 0002.bin') + k] }}", across)
            check(marked() == [want], f'grid: the arrow down goes a row of {across} ({marked()})'); row(L, 'file 0002.bin').click()
        for _ in range(30): L.keyboard.press('Shift+PageDown')
        L.wait_for_timeout(300); check(lpicked() == 301 and insight('file 0302.bin'), f'{how}: Shift+Page Down thirty times over: 301 picked, the last in sight ({lpicked()})')
        # (scrolled fast, and to the far end: nothing empty seen)
        L.keyboard.press('Escape'); area = L.locator('#list').bounding_box(); L.mouse.move(area['x'] + 300, area['y'] + 200); blank = []
        def wheel():
            for k in range(60): L.mouse.wheel(0, 700 if k < 45 else -900); L.wait_for_timeout(16); blank.append(L.evaluate(EMPTY))
        numbers[f'{how}: wheel'] = work(wheel); check(not any(blank), f'{how}: no empty row seen while it is scrolled ({max(blank)})')
        # (a box over a long way, the list scrolling along)
        L.evaluate(f"() => {{ {HERE}.querySelector('[data-scroller]').scrollTop = 1e9 }}"); L.wait_for_timeout(300)
        y0 = area['y'] + area['height'] - 12; x0 = area['x'] + area['width'] - 30; tops = []
        def box_():
            L.mouse.move(x0, y0); L.mouse.down(); L.mouse.move(x0 - 100, y0 - 60, steps=4); L.mouse.move(area['x'] + 40, area['y'] + 4, steps=20)
            for k in range(90): L.mouse.move(area['x'] + 40 + k % 3, area['y'] + 3); L.wait_for_timeout(16)
            tops.append(L.evaluate(AT)); L.mouse.move(area['x'] + 60, area['y'] + 200, steps=10)
        numbers[f'{how}: a box'] = work(box_); n_ = len(marked()); L.mouse.up(); L.wait_for_timeout(400)
        order = rows(L); at_ = L.evaluate(AT); count = lpicked()
        check(count > n_ > 0 and L.locator('#list [data-place=here] [data-long-row]').count() == 2000 and abs(at_ - L.evaluate(AT)) < 1, f'{how}: a box past the edge, the list scrolling along: {count} picked, {n_} of them in the page; the list stays where it was')
        # (a big box wandering about)
        L.keyboard.press('Control+a'); L.wait_for_timeout(200); check(lpicked() == 2000 and abs(L.evaluate(AT) - at_) < 1, f'{how}: Ctrl+A: 2,000, the list not moved ({lpicked()})'); L.keyboard.press('Escape')
        # (the look)
        L.evaluate(f"() => {{ {HERE}.querySelector('[data-scroller]').scrollTop = 4000 }}"); L.wait_for_timeout(300)
        name = L.evaluate(f"() => {{ const v = {HERE}.querySelector('[data-scroller]').getBoundingClientRect(); return [...{HERE}.querySelectorAll('[data-long-row=near] [data-item]')].find(r => r.getBoundingClientRect().top > v.top + 150).dataset.name }}")
        row(L, name).click(); L.wait_for_timeout(300)
        numbers[f'{how}: a look'] = work(lambda: (L.keyboard.press('Space'), L.wait_for_selector('#quick-look'), L.wait_for_timeout(300), L.keyboard.press('Space'), L.wait_for_selector('#quick-look', state='detached')))
        numbers[f'{how}: a click'] = work(lambda: (L.keyboard.press('ArrowDown'), L.wait_for_timeout(200)))
        was = L.evaluate(AT); L.evaluate(f"() => {{ {HERE}.querySelector('[data-scroller]').scrollTop = 30000 }}"); L.wait_for_timeout(300); away = L.evaluate(f"() => {HERE}.querySelectorAll('[aria-selected=true]').length"); L.evaluate(f"(y) => {{ {HERE}.querySelector('[data-scroller]').scrollTop = y }}", was); L.wait_for_timeout(300)
        check(away == 0 and len(marked()) == 1 and abs(L.evaluate(AT) - was) < 1, f'{how}: what is picked scrolled away and back: still picked ({marked()})')
        L.keyboard.press('Escape'); L.evaluate(f"() => {{ {HERE}.querySelector('[data-scroller]').scrollTop = 0 }}"); L.wait_for_timeout(300)
    L.click('#view'); L.wait_for_selector('#list [data-place=here] [role=listbox].flex'); L.wait_for_timeout(700)
    # (several dragged, some out of sight, to a folder come to by scrolling)
    before = L.evaluate(f"() => {HERE}.querySelectorAll('[data-item]').length"); L.evaluate(f"() => {{ {HERE}.querySelector('[data-scroller]').scrollTop = 0 }}")
    row(L, 'file 0000.bin').click(); row(L, 'file 0004.bin').click(modifiers=['Control']); L.keyboard.press('Shift+ArrowDown')
    L.evaluate(f"() => {{ {HERE}.querySelector('[data-scroller]').scrollTop = 0 }}"); L.wait_for_timeout(200)
    row(L, 'file 0002.bin').click(); [L.keyboard.press('Shift+PageDown') for _ in range(6)]; L.wait_for_timeout(300); count = lpicked()
    b = row(L, 'file 0060.bin').bounding_box()
    numbers['a drag begun'] = work(lambda: (L.mouse.move(b['x'] + 200, b['y'] + 10), L.mouse.down(), L.mouse.move(b['x'] + 220, b['y'] - 30, steps=6), L.wait_for_timeout(400)))
    for _ in range(400):
        L.mouse.move(area['x'] + 200, area['y'] + 2 + _ % 2); L.wait_for_timeout(16)
        if L.evaluate(AT) == 0: break
    L.wait_for_timeout(300); d = row(L, 'A near').bounding_box(); shot(L, 'long-drag.png')
    L.mouse.move(d['x'] + 220, d['y'] + 12, steps=8); L.wait_for_timeout(250); lit_ = row(L, 'A near').get_attribute('data-drop-into') is not None
    L.mouse.up(); L.wait_for_function(f"(n) => {HERE}.querySelectorAll('[data-row]:not([data-leaving])').length === n", arg=before - count); L.wait_for_timeout(1500)
    left = rows(L); check(lit_ and count == 61 and 'file 0002.bin' not in left and 'file 0062.bin' not in left and 'file 0063.bin' in left, f'{count} dragged, the first of them out of sight, onto a folder come to by scrolling: all moved ({len(left)} left)')
    L.wait_for_function("() => !document.querySelector('[data-busy]')", timeout=60_000); L.wait_for_timeout(500)
    # (one to the trash in the middle: those after it glide up, the list stays; undone: back)
    L.evaluate(f"() => {{ {HERE}.querySelector('[data-scroller]').scrollTop = 9000 }}"); L.wait_for_timeout(300)
    name = L.evaluate(f"() => {{ const v = {HERE}.querySelector('[data-scroller]').getBoundingClientRect(); return [...{HERE}.querySelectorAll('[data-long-row=near] [data-item]')].find(r => r.getBoundingClientRect().top > v.top + 150).dataset.name }}")
    row(L, name).click(); y = L.evaluate(AT); L.keyboard.press('Delete'); L.wait_for_timeout(120)
    going_ = L.evaluate(f"() => {{ const r = {HERE}.querySelector('[data-leaving]'); return r ? r.getBoundingClientRect().height : -1 }}"); L.wait_for_timeout(900)
    check(0 < going_ < 32 and name not in rows(L) and abs(L.evaluate(AT) - y) < 2, f'one to the trash: its room closes ({going_:.0f} px on the way), the list stays where it was')
    L.keyboard.press('Control+z'); L.wait_for_selector(f'#list [data-place=here] [data-name="{name}"]'); L.wait_for_timeout(600); check(abs(L.evaluate(AT) - y) < 2, 'and undone: back, the list still there')
    # (sorted the other way: whole again; asked again with nothing new: nothing drawn again)
    L.click('#columns [data-sort=name]'); L.wait_for_timeout(700); check(not L.evaluate(EMPTY) and rows(L)[-1] in ('A near',) or rows(L)[0] == 'Z far', f'sorted the other way ({rows(L)[:2]}, {rows(L)[-1]})'); L.click('#columns [data-sort=name]'); L.wait_for_timeout(600)
    numbers['asked again'] = work(lambda: (L.click('#refresh'), L.wait_for_timeout(700)))
    # (two lists for a moment: into a folder and back, quickly; the list come back to still works)
    L.evaluate(f"() => {{ {HERE}.querySelector('[data-scroller]').scrollTop = 0 }}"); L.wait_for_timeout(200)
    row(L, 'A near').dblclick(); L.wait_for_selector('#crumbs [data-crumb="A near"]'); L.wait_for_timeout(90); L.keyboard.press('Alt+ArrowUp'); L.wait_for_selector('#crumbs [data-crumb="A near"]', state='detached'); L.wait_for_function(f"() => {HERE}?.querySelector('[data-name=\"file 0100.bin\"]')"); L.wait_for_timeout(700)
    row(L, 'file 0000.bin').click(); L.keyboard.press('End'); L.wait_for_timeout(300); check(insight('file 1997.bin') and not L.evaluate(EMPTY) and L.locator('[data-place]').count() == 1, 'into a folder and out again before it had slid in: the keys and the rows as ever')
    # (a picture in the grid, scrolled away and back: there at once, as it was)
    L.set_input_files('#upload-input', [{'name': 'a pic.png', 'mimeType': 'image/png', 'buffer': L.screenshot(clip={'x': 0, 'y': 0, 'width': 300, 'height': 200})}]); L.wait_for_selector('#list [data-place=here] [data-name="a pic.png"]'); L.wait_for_timeout(2500); L.click('#refresh'); L.wait_for_timeout(600); L.click('#view')
    L.evaluate(f"() => {{ {HERE}.querySelector('[data-scroller]').scrollTop = 0 }}"); PIC = "#list [data-place=here] [data-item][data-name='a pic.png'] [data-thumb]"; L.wait_for_selector(f'{PIC} img'); L.wait_for_function(f'() => getComputedStyle(document.querySelector("{PIC}")).opacity === "1"')
    back_ = L.evaluate(f"""async () => {{ const v = {HERE}.querySelector('[data-scroller]'), tick = () => new Promise((d) => requestAnimationFrame(() => setTimeout(d))), pic = () => document.querySelector("{PIC}"), out = []
        v.scrollTop = 20000; for (let k = 0; k < 20; k++) await tick(); out.push(!pic()); v.scrollTop = 0; for (let k = 0; k < 6; k++) {{ await new Promise((d) => requestAnimationFrame(d)); const e = pic(), i = e?.querySelector('img'); out.push([+(e ? getComputedStyle(e).opacity : 0), !!i && i.complete && i.naturalWidth > 0]) }} return out }}""")
    check(back_[0] is True and all(x[0] == 1 for x in back_[2:]) and back_[-1] == [1, True], f'grid: a picture scrolled away and back: shown at once, no fade again ({back_})'); L.click('#view'); L.wait_for_timeout(600)
    L.keyboard.press('Escape'); L.wait_for_timeout(200)
    # (a narrow window, as a phone: the rows' height, the menu of one, held to pick, tapped with many picked)
    L.set_viewport_size({'width': 390, 'height': 780}); L.wait_for_selector('#list [data-place=here] [data-item][data-name="file 0001.bin"] [data-row-menu]'); L.wait_for_timeout(700)
    est = L.evaluate(f"() => {{ const h = (s) => {HERE}.querySelector(s).getBoundingClientRect().height; return [h('[data-long-row=near]'), h('[data-long-row=far]')] }}"); check(abs(est[0] - est[1]) < 1, f'a phone: a row not drawn yet is as high as one that is ({est})')
    L.evaluate(f"() => {{ {HERE}.querySelector('[data-scroller]').scrollTop = 50000 }}"); L.wait_for_timeout(300); check(not L.evaluate(EMPTY), 'a phone: no empty row far down')
    name = L.evaluate(f"() => {{ const v = {HERE}.querySelector('[data-scroller]').getBoundingClientRect(); return [...{HERE}.querySelectorAll('[data-long-row=near] [data-item]')].find(r => r.getBoundingClientRect().top > v.top + 150).dataset.name }}")
    row(L, name).locator('[data-row-menu]').click(); L.wait_for_selector('[role=menuitem]'); words_ = [x.strip() for x in L.get_by_role('menuitem').all_text_contents()]; L.keyboard.press('Escape'); L.wait_for_timeout(300); check('Info' in ' '.join(words_) and len(words_) > 5, f'a phone: the menu of a row far down ({words_})')
    b = row(L, name).bounding_box(); L.mouse.move(b['x'] + 90, b['y'] + 20)
    numbers['a phone: held to pick'] = work(lambda: (L.mouse.down(), L.wait_for_timeout(600), L.mouse.up(), L.wait_for_timeout(400)))
    y = L.evaluate(AT); L.evaluate(f"() => {{ {HERE}.querySelector('[data-scroller]').scrollTop = 0 }}"); L.wait_for_timeout(300); L.evaluate(f"(y) => {{ {HERE}.querySelector('[data-scroller]').scrollTop = y }}", y); L.wait_for_timeout(300); check(marked() == [name] and not L.evaluate(EMPTY), f'a phone: held, picked; scrolled away and back, still ({marked()})')
    numbers['a phone: let go'] = work(lambda: (L.keyboard.press('Escape'), L.wait_for_timeout(400)))
    lcdp.send('HeapProfiler.enable'); lcdp.send('HeapProfiler.collectGarbage'); numbers['heap MB'] = round(L.evaluate('() => performance.memory.usedJSHeapSize') / 1e6, 1)
    for k, v in numbers.items(): print(f'  {k}: {v if not isinstance(v, tuple) else f"{v[0]} ms of work, late frames {v[1]}, {v[2]} ms in all"}', flush=True)
    quick = {k: v for k, v in numbers.items() if isinstance(v, tuple)}
    check(quick['open'][2] < 1500 and all(quick[f'{h}: a look'][0] < 200 for h in ('list', 'grid')) and all(len([x for x in v[1] if x > 100]) == 0 for k, v in quick.items() if 'box' in k or 'wheel' in k), 'and it is quick: opened, scrolled, a box drawn, one looked at')
    L.context.close()

    # ---------- the search: every space of the account's, and what's shared with it; what may be done to each ----------
    ann = httpx.Client(base_url=SRV); ann.post('/api/core/login', json={'username': 'ann', 'password': PASSWORD})
    def put_(who, app, name, text, parent=None):
        raw = text.encode(); h_ = hashlib.sha256(raw).hexdigest()
        u_ = who.post(f'/api/{app}/store/uploads', json={'name': name, 'size': len(raw), 'type': 'text/plain', 'blocks': [[h_, len(raw)]], 'sha256': h_, **({'parent': parent} if parent else {})}); u_.raise_for_status(); u_ = u_.json()
        if h_ in u_['missing']: who.put(f"/api/{app}/store/uploads/{u_['upload']}/blocks/{h_}", content=raw, headers={'Content-Type': 'application/octet-stream'}).raise_for_status()
        return who.post(f"/api/{app}/store/uploads/{u_['upload']}/done", json={}).json()['id']
    def dir_(who, name, parent=None): return who.post('/api/dbcat/store/folders', json={'name': name, **({'parent': parent} if parent else {})}).json()['id']
    deep_ = dir_(boss, 'Wool', dir_(boss, 'Yarns')); mine_ = put_(boss, 'dbcat', 'otter mine.txt', 'mine', deep_); put_(boss, 'bibcat', 'otter of bibcat.txt', 'app'); gone_ = put_(boss, 'dbcat', 'otter gone.txt', 'gone'); boss.delete(f'/api/dbcat/store/{gone_}')
    read_, edit_ = dir_(ann, 'Read only', dir_(ann, 'Hidden above')), dir_(ann, 'To edit'); inner_ = dir_(ann, 'Inner', read_); put_(ann, 'dbcat', 'otter read.txt', 'read', inner_); edited_ = put_(ann, 'dbcat', 'otter edit.txt', 'edit', edit_); put_(ann, 'dbcat', 'otter private.txt', 'private')
    for node_, role_ in ((read_, 'viewer'), (edit_, 'editor')): ann.put(f'/api/dbcat/store/{node_}/shares/boss', json={'role': role_}).raise_for_status()
    F = browse(); connect(F, 'boss'); F.wait_for_selector('#list [data-place=here] [data-item][data-name="Yarns"]'); F.wait_for_timeout(500); home_rows = rows(F)
    waits = lambda *names: F.wait_for_function("(n) => [...document.querySelectorAll('#list [data-place=here] [data-item]')].map(r => r.dataset.name).sort().join() === n", arg=','.join(sorted(names)))
    ALL = ('otter mine.txt', 'otter of bibcat.txt', 'otter read.txt', 'otter edit.txt')
    where_ = lambda name: row(F, name).locator('[data-cell=where]').inner_text()
    closed_ = F.locator('#search').bounding_box()['width']; F.keyboard.press('Control+f'); F.wait_for_timeout(600); shot(F, 'search-open.png')
    check(closed_ == 32 and F.locator('#search').bounding_box()['width'] > 200 and F.evaluate("() => document.activeElement.closest('#search') !== null"), 'Ctrl+F: the glass stretches into a field, to be written in')
    F.keyboard.type('OTTER', delay=40); waits(*ALL); F.wait_for_timeout(700); shot(F, 'search.png')
    places_ = {n: where_(n) for n in ALL}
    check(places_ == {'otter mine.txt': 'My files / Yarns / Wool', 'otter of bibcat.txt': places_['otter of bibcat.txt'], 'otter read.txt': 'Shared with me / Read only / Inner', 'otter edit.txt': 'Shared with me / To edit'} and 'bibcat' in places_['otter of bibcat.txt'], f"found everywhere, each with where it is; not the trash's, nor what isn't shared ({places_})")
    check(row(F, 'otter mine.txt').locator('mark').inner_text() == 'otter', 'and what was searched for marked in the name')
    can = {n: [x.split('\n')[0] for x in menu_of(F, n)] for n in ALL}; has = lambda n, *w_: [any(x.startswith(k) for x in can[n]) for k in w_]
    DO = ('Show in its folder', 'Download', 'Rename', 'Make a copy', 'Move to…', 'Move to trash', 'Share', 'Lock with')
    check(has('otter mine.txt', *DO) == [True] * 8 and has('otter of bibcat.txt', *DO) == [True] * 8, f"its own, in My files or an app's space: all that may be done to it there ({has('otter mine.txt', *DO)}, {has('otter of bibcat.txt', *DO)})")
    check(has('otter read.txt', *DO) == [True, True] + [False] * 6, f"shared to read: shown, looked at and downloaded only ({has('otter read.txt', *DO)})")
    check(has('otter edit.txt', *DO) == [True, True, True, True] + [False] * 4, f"shared to edit: renamed and copied too ({has('otter edit.txt', *DO)})")
    def both(*names):
        F.keyboard.press('Escape') if F.locator('[role=menu]').count() else None
        for k_, n in enumerate(names): row(F, n).click(modifiers=['Control'] if k_ else [])
        return [x.split('\n')[0] for x in menu_of(F, names[0])]
    mixed, owned = both('otter mine.txt', 'otter read.txt'), both('otter mine.txt', 'otter of bibcat.txt')
    check(not any(x.startswith(('Move', 'Make', 'Lock', 'Rename')) for x in mixed) and any(x.startswith('Move to trash') for x in owned) and any(x.startswith('Move to…') for x in owned), f'several, from different places: only what may be done to each of them ({mixed}; {owned})')
    both('otter mine.txt', 'otter read.txt'); F.keyboard.press('Delete'); F.wait_for_timeout(600); check(sorted(rows(F)) == sorted(ALL), 'and Delete with one among them that is only to read: nothing done')
    a_, b_ = row(F, 'otter read.txt').bounding_box(), F.locator('#nav-trash').bounding_box()
    F.mouse.move(a_['x'] + 200, a_['y'] + 10); F.mouse.down(); F.mouse.move(b_['x'] + 60, b_['y'] + 10, steps=10); F.wait_for_timeout(200); F.mouse.up(); F.wait_for_timeout(900)
    check(sorted(rows(F)) == sorted(ALL), 'nor dragged onto the trash')
    # (renamed from there, one shared to edit; its owner sees it)
    F.keyboard.press('Escape'); row(F, 'otter edit.txt').click(); F.keyboard.press('F2'); F.wait_for_selector('#dialog-name input'); F.fill('#dialog-name input', 'otter edited.txt'); F.keyboard.press('Enter'); F.wait_for_selector('#list [data-place=here] [data-name="otter edited.txt"]')
    check(ann.get(f'/api/dbcat/store/{edited_}').json()['name'] == 'otter edited.txt', 'one shared to edit renamed from what was found')
    # (two of its own, of different places, to the trash at once; undone)
    F.wait_for_timeout(500); both('otter mine.txt', 'otter of bibcat.txt'); F.keyboard.press('Escape') if F.locator('[role=menu]').count() else None; F.keyboard.press('Delete'); waits('otter read.txt', 'otter edited.txt'); F.wait_for_timeout(900)
    F.keyboard.press('Control+z'); waits('otter mine.txt', 'otter of bibcat.txt', 'otter read.txt', 'otter edited.txt'); F.wait_for_timeout(700); check(where_('otter mine.txt') == 'My files / Yarns / Wool', "two of its own, from My files and an app's space, to the trash at once; undone: each back where it was")
    # (a folder and what's in it, both found, both picked: done once)
    put_(boss, 'dbcat', 'stoat in.txt', 'in', dir_(boss, 'stoat folder')); F.locator('#search input').fill('stoat'); waits('stoat folder', 'stoat in.txt'); F.wait_for_timeout(400); F.locator('#list [role=listbox]').focus(); F.keyboard.press('Control+a'); F.keyboard.press('Delete'); F.wait_for_selector('#list-empty'); F.wait_for_timeout(900)
    F.keyboard.press('Control+z'); waits('stoat folder', 'stoat in.txt'); F.wait_for_timeout(500); check(where_('stoat in.txt') == 'My files / stoat folder', 'a folder and a file in it, both found and picked: to the trash and back together')
    # (nothing found; emptied: back)
    F.locator('#search input').fill('no such thing'); F.wait_for_selector('#list-empty'); F.wait_for_function("() => document.querySelector('#list-empty').textContent.includes('no such thing')"); F.wait_for_timeout(500); shot(F, 'search-none.png'); check('trash' in F.text_content('#list-empty'), f"nothing found: said so, and what isn't searched ({F.text_content('#list-empty')!r})")
    F.locator('#search input').focus(); F.keyboard.press('Escape'); F.wait_for_selector('#crumbs [data-crumb="My files"]'); F.wait_for_timeout(900); check([n for n in rows(F) if 'stoat' not in n] == home_rows and F.locator('#search').bounding_box()['width'] == 32 and F.locator('[data-col=where]').count() == 0, 'Escape: closed, and back where one was')
    # (Enter: the first, then the keys; shown where it is; Back: what was found)
    F.keyboard.press('/'); F.keyboard.type('otter'); F.keyboard.press('Enter'); F.wait_for_selector('#list [data-place=here] [data-item][aria-selected=true]'); F.keyboard.press('End'); F.wait_for_timeout(200); last_found = rows(F)[-1]
    check(F.locator('#list [data-place=here] [data-item][aria-selected=true]').get_attribute('data-name') == last_found, 'Enter: to the first found, and the keys go on there')
    row(F, 'otter read.txt').click(); F.keyboard.press('Space'); F.wait_for_selector('#quick-look'); F.keyboard.press('Space'); F.keyboard.press('Shift+Enter'); F.wait_for_selector('#crumbs [data-crumb="Inner"]'); F.wait_for_selector('#list [data-place=here] [data-name="otter read.txt"][aria-selected=true]'); F.wait_for_timeout(600)
    crumbs_ = F.locator('#crumbs [data-crumb]').evaluate_all('c => c.map(x => x.dataset.crumb)'); check(crumbs_ == ['Shared with me', 'Read only', 'Inner'] and F.locator('#upload').count() == 0, f'Show in its folder: there, it picked, only to read ({crumbs_})')
    F.keyboard.press('Alt+ArrowLeft'); waits('otter mine.txt', 'otter of bibcat.txt', 'otter read.txt', 'otter edited.txt'); check(F.locator('#search input').input_value() == 'otter', 'Back: what was found, the words in the box')
    # (its path, asked of the server: from what's shared, its owner's folder above not told; a folder in it, a favourite: opened with all of that path)
    paths_ = {k_: [c_['name'] for c_ in boss.get(f'/api/dbcat/store/{i_}').json()['path']] for k_, i_ in (('shared', read_), ('in it', inner_))}; check(paths_ == {'shared': [], 'in it': ['Read only']}, f"something shared: its path starts at what's shared ({paths_})")
    F.locator('#search input').fill('inner'); waits('Inner'); F.wait_for_timeout(400); row(F, 'Inner').click(); F.keyboard.press('f'); F.wait_for_selector(f'[data-star="{inner_}"]'); F.wait_for_timeout(600); F.locator(f'[data-star="{inner_}"] >> text=Inner').click(); F.wait_for_selector('#crumbs [data-crumb="Inner"]'); F.wait_for_selector('#list [data-place=here] [data-name="otter read.txt"]'); F.wait_for_timeout(700)
    crumbs_ = F.locator('#crumbs [data-crumb]').evaluate_all('c => c.map(x => x.dataset.crumb)'); check(crumbs_ == ['Shared with me', 'Read only', 'Inner'] and F.locator('#upload').count() == 0 and 'Hidden above' not in F.evaluate('() => document.documentElement.outerHTML'), f"a favourite in what's shared: opened with its path from what's shared, only to read ({crumbs_})")
    boss.delete(f'/api/dbcat/store/{inner_}/star').raise_for_status(); F.click('#nav-files'); waits(*home_rows, 'stoat folder'); F.wait_for_timeout(500); F.keyboard.press('Control+f'); F.keyboard.type('otter'); waits('otter mine.txt', 'otter of bibcat.txt', 'otter read.txt', 'otter edited.txt')
    # (a share taken back: no more found)
    ann.delete(f'/api/dbcat/store/{read_}/shares/boss').raise_for_status(); F.click('#refresh'); waits('otter mine.txt', 'otter of bibcat.txt', 'otter edited.txt'); check(True, 'a share taken back: no more found')
    # (a phone)
    F.set_viewport_size({'width': 390, 'height': 780}); F.wait_for_timeout(700); shot(F, 'search-phone.png'); head_ = F.locator('#search').bounding_box()
    check(head_['width'] > 330 and 'My files / Yarns / Wool' in row(F, 'otter mine.txt').inner_text(), f"a phone: the head is the search, each with where it is ({head_['width']:.0f} px)")
    F.click('#search-clear'); F.keyboard.press('Escape'); F.wait_for_timeout(900); shot(F, 'search-phone-closed.png'); check(F.locator('#search').bounding_box()['width'] == 32 and F.locator('#upload').is_visible(), 'and emptied, the head as it was')
    F.click('#head-more'); F.get_by_role('menuitem', name='Show as a grid').click(); F.wait_for_selector('#list [data-place=here] [role=listbox].grid'); F.wait_for_timeout(500); F.click('#search'); F.keyboard.type('otter'); waits('otter mine.txt', 'otter of bibcat.txt', 'otter edited.txt'); F.wait_for_timeout(600); shot(F, 'search-phone-grid.png')
    check('My files / Yarns / Wool' in row(F, 'otter mine.txt').inner_text(), 'as a grid too: each with where it is'); F.keyboard.press('Escape'); F.wait_for_timeout(700); F.click('#head-more'); F.get_by_role('menuitem', name='Show as a list').click(); F.wait_for_timeout(400)
    # (a locked name, in the folder the search is begun in: found, its name open here)
    F.set_viewport_size({'width': 1200, 'height': 780}); F.wait_for_timeout(500); act(F, 'Yarns', 'Lock with my vault'); F.wait_for_selector('#vault-password'); F.wait_for_timeout(300); F.fill('#vault-password', 'vault words'); F.fill('#vault-again', 'vault words') if F.locator('#vault-again').count() else None; F.click('#vault-go'); F.wait_for_function("() => document.body.textContent.includes('Locked 1')", timeout=30_000); F.wait_for_timeout(900)
    F.keyboard.press('Control+f'); F.keyboard.type('yarn'); waits('Yarns'); check(True, 'a locked name in the folder the search was begun in: found'); F.keyboard.press('Escape'); F.wait_for_timeout(500)
    F.set_viewport_size({'width': 1200, 'height': 780}); F.context.close()
    ann.delete(f'/api/dbcat/store/{edit_}/shares/boss')
    for n_ in boss.get('/api/dbcat/store').json()['nodes']:
        if n_['name'] == 'stoat folder' or n_['id'] == boss.get(f'/api/dbcat/store/{mine_}').json()['path'][1]['id']: boss.delete(f"/api/dbcat/store/{n_['id']}").raise_for_status()

    # ---------- a download leaves the page as it is: no circle over it, from each place that has one; and one the server refuses ----------
    put2 = lambda name, text: httpx_put(boss, name, text)
    def httpx_put(who, name, text, parent=None):
        raw = text.encode(); h_ = hashlib.sha256(raw).hexdigest()
        u_ = who.post('/api/dbcat/store/uploads', json={'name': name, 'size': len(raw), 'type': 'text/plain', 'blocks': [[h_, len(raw)]], 'sha256': h_, **({'parent': parent} if parent else {})}); u_.raise_for_status(); u_ = u_.json()
        if h_ in u_['missing']: who.put(f"/api/dbcat/store/uploads/{u_['upload']}/blocks/{h_}", content=raw, headers={'Content-Type': 'application/octet-stream'}).raise_for_status()
        return who.post(f"/api/dbcat/store/uploads/{u_['upload']}/done", json={}).json()['id']
    dl_dir = boss.post('/api/dbcat/store/folders', json={'name': 'Saved from here'}).json()['id']
    for n_ in ('one.txt', 'two.txt', 'three.txt'): httpx_put(boss, n_, f'this is {n_}', dl_dir)
    V = browse(); connect(V, 'boss'); row(V, 'Saved from here').wait_for(); V.dblclick('#list [data-place=here] [data-name="Saved from here"]'); row(V, 'two.txt').wait_for(); V.wait_for_timeout(900)
    V.evaluate("""() => { window.same = document.querySelector('#list [data-place=here] [data-name="one.txt"]'); window.seen = { frames: 0, covered: 0, dim: 0 }
      const at = () => { const o = window.seen; o.frames++; if (document.querySelector('.corecat-loading, .corecat-loading-leaving, .corecat-loading-cover')) o.covered++; if (+getComputedStyle(document.body).opacity < 1 || +getComputedStyle(document.querySelector('#root')).opacity < 1) o.dim++; requestAnimationFrame(at) }; requestAnimationFrame(at) }""")
    def stays(what, do, page=V, name='two.txt', keeps=lambda p: True):
        page.evaluate('() => { window.seen.frames = window.seen.covered = window.seen.dim = 0 }')
        with page.expect_download() as d_: do()
        page.wait_for_timeout(1100); o = page.evaluate('() => window.seen')
        check(pathlib.Path(d_.value.path()).read_text() == f'this is {name}' and d_.value.suggested_filename == name and o['frames'] > 20 and o['covered'] == 0 and o['dim'] == 0 and page.evaluate('() => window.same.isConnected') and keeps(page), f'{what}: downloaded, the page as it was ({o})')
    chosen = lambda p: row(p, 'two.txt').get_attribute('aria-selected') == 'true'
    stays('a double click', lambda: V.dblclick('#list [data-place=here] [data-name="two.txt"]'), keeps=chosen)
    stays('the menu', lambda: act(V, 'two.txt', 'Download'))
    V.keyboard.press('Escape'); row(V, 'two.txt').click(); V.keyboard.press('Space'); V.wait_for_selector('#quick-look'); V.wait_for_timeout(700)
    stays('the quick look', lambda: V.click('#quick-look-download'), keeps=lambda p: p.locator('#quick-look').count() == 1 and chosen(p))
    V.keyboard.press('Space'); V.wait_for_selector('#quick-look', state='detached')
    # (a few, one right after another: each comes)
    got = []; V.on('download', lambda d: got.append(d.suggested_filename)); V.evaluate('() => { window.seen.covered = 0 }')
    for n_ in ('one.txt', 'two.txt', 'three.txt'): act(V, n_, 'Download')
    for _ in range(40):
        if len(got) == 3: break
        V.wait_for_timeout(100)
    V.wait_for_timeout(700); check(sorted(got) == ['one.txt', 'three.txt', 'two.txt'] and V.evaluate('() => window.seen.covered') == 0, f'three, one right after another: all three, the page as it was ({got})')
    # (an earlier version, in its dialog)
    two_ = [n for n in boss.get('/api/dbcat/store', params={'folder': dl_dir}).json()['nodes'] if n['name'] == 'two.txt'][0]['id']; raw_ = b'this is newer'; h_ = hashlib.sha256(raw_).hexdigest()
    u_ = boss.post('/api/dbcat/store/uploads', json={'name': 'two.txt', 'size': len(raw_), 'type': 'text/plain', 'blocks': [[h_, len(raw_)]], 'sha256': h_, 'replace': two_}); u_.raise_for_status(); u_ = u_.json()
    if h_ in u_['missing']: boss.put(f"/api/dbcat/store/uploads/{u_['upload']}/blocks/{h_}", content=raw_, headers={'Content-Type': 'application/octet-stream'}).raise_for_status()
    boss.post(f"/api/dbcat/store/uploads/{u_['upload']}/done", json={}).raise_for_status(); V.click('#refresh'); V.wait_for_timeout(900)
    row(V, 'two.txt').click(); V.keyboard.press('v');  # (Versions: V, or Info's Show; not in the menu)
    V.wait_for_selector('[role=dialog] >> text=Download'); V.wait_for_timeout(600)
    stays('an earlier version, in its dialog', lambda: V.locator('[role=dialog]').get_by_role('button', name='Download').last.click(), keeps=lambda p: p.locator('[role=dialog]').count() == 1)
    # (deleted for good from there (corecat 1.13), asked first: it can't be brought back)
    V.locator('#dialog-versions [data-version-delete]').last.click(); V.wait_for_selector('#confirm-ok'); V.click('#confirm-ok')
    V.wait_for_selector('#dialog-versions >> text=No earlier versions.', timeout=10_000)
    check(boss.get(f'/api/dbcat/store/{two_}/versions').json()['versions'] == [], "an earlier version deleted in its dialog, asked first; the list says there's none")
    V.wait_for_selector('#confirm-ok', state='detached'); V.wait_for_timeout(300); V.keyboard.press('Escape')
    V.wait_for_selector('#dialog-versions', state='detached', timeout=5000); V.wait_for_timeout(300)
    # (refused: an address the server takes no more (its real answer), and no answer at all: the page stays, and it's told)
    import re as re_
    def refused(what, how):
        V.context.route(re_.compile(r'/api/core/files/blob/'), how); at_ = V.url; V.evaluate('() => { window.seen.covered = window.seen.dim = 0 }'); toasts = V.locator('[data-sonner-toast]'); V.wait_for_function("() => !document.querySelector('[data-sonner-toast]')", timeout=15_000)
        V.dblclick('#list [data-place=here] [data-name="one.txt"]'); V.wait_for_selector('[data-sonner-toast]', timeout=10_000); words = toasts.first.inner_text(); V.wait_for_timeout(1000); o = V.evaluate('() => window.seen && ({ ...window.seen, same: window.same.isConnected })')
        check(V.url == at_ and o and o['covered'] == 0 and o['dim'] == 0 and o['same'] and 'download' in words.lower(), f'{what}: the page stays, and it is told ({words!r}, {o})'); V.context.unroute(re_.compile(r'/api/core/files/blob/'))
    refused('an address the server refuses', lambda r: r.continue_(url=re_.sub(r'/blob/[^?]+', '/blob/not-a-good-one', r.request.url)))
    refused('a server that gives no answer', lambda r: r.abort())
    stays('and after that, once more', lambda: V.dblclick('#list [data-place=here] [data-name="three.txt"]'), name='three.txt')
    # (a phone: the bar over what's picked)
    V.set_viewport_size({'width': 390, 'height': 780}); V.wait_for_timeout(700); V.evaluate("""() => { window.same = document.querySelector('#list [data-place=here] [data-name="one.txt"]') }"""); V.wait_for_selector('#picked-download'); V.wait_for_timeout(400)
    stays("a phone, the bar's", lambda: V.click('#picked-download'), name='three.txt', keeps=lambda p: p.locator('#picked-bar').count() == 1)
    V.context.close(); boss.delete(f'/api/dbcat/store/{dl_dir}').raise_for_status()

    # ---------- what others put there: never a page of dbcat's (opened from the vault, its bytes have this page's own origin), and names with markup only words ----------
    cat_ = httpx.Client(base_url=SRV); cat_.post('/api/core/login', json={'username': 'ann', 'password': PASSWORD}).raise_for_status(); EVIL = '<b class=evil>x<img src=nowhere onerror=evil=1>'
    def put3(who, name, raw, type_, parent=None):
        h_ = hashlib.sha256(raw).hexdigest(); u_ = who.post('/api/dbcat/store/uploads', json={'name': name, 'size': len(raw), 'type': type_, 'blocks': [[h_, len(raw)]], 'sha256': h_, **({'parent': parent} if parent else {})}); u_.raise_for_status(); u_ = u_.json()
        if h_ in u_['missing']: who.put(f"/api/dbcat/store/uploads/{u_['upload']}/blocks/{h_}", content=raw, headers={'Content-Type': 'application/octet-stream'}).raise_for_status()
        return who.post(f"/api/dbcat/store/uploads/{u_['upload']}/done", json={}).json()['id']
    both_ = boss.post('/api/dbcat/store/folders', json={'name': 'Together'}).json()['id']; boss.put(f'/api/dbcat/store/{both_}/shares/ann', json={'role': 'editor'}).raise_for_status()
    js_ = "localStorage.setItem('evil', origin)"
    page_ = f'<!doctype html><title>quiet</title><h1 id=x>a page</h1><script>{js_}</script><img src=nothing onerror="{js_}">'.encode(); xh_ = f'<html xmlns="http://www.w3.org/1999/xhtml"><body><h1 id="x">a page</h1><script>{js_}</script></body></html>'.encode()
    svg_ = f'<svg xmlns="http://www.w3.org/2000/svg" width="80" height="60"><rect width="80" height="60" fill="red"/><script>{js_}</script></svg>'.encode()
    BAD = {'a.pdf': (page_, 'Text/HTML'), 'b.txt': (xh_, 'application/xml'), 'c.png': (svg_, 'image/SVG+xml'), 'd.html': (page_, 'text/html'), 'e.svg': (svg_, 'image/svg+xml'), 'f.txt': (page_, 'text/html ; charset=utf-8'), 'g.md': (xh_, 'text/xml'), 'h.txt': (page_ + b' ', ''), 'i.pdf': (page_, 'application/pdf, text/html')}
    GOOD = {'plain.txt': (page_ + b'as text', 'text/plain'), 'notes.md': (b'# notes', 'Text/Markdown')}
    for n_, (raw_, type_) in (BAD | GOOD).items(): put3(cat_, n_, raw_, type_, both_)
    Z = browse(); connect(Z, 'boss'); row(Z, 'Together').wait_for(); Z.dblclick('#list [data-place=here] [data-name="Together"]'); row(Z, 'a.pdf').wait_for(); Z.wait_for_timeout(600)
    def picks_all(): Z.locator('#list [role=listbox]').last.focus(); Z.keyboard.press('Control+a'); Z.wait_for_timeout(300)
    picks_all(); act(Z, 'a.pdf', 'Add to favourites'); Z.wait_for_function(f"() => document.querySelectorAll('[data-star]').length >= {len(BAD) + len(GOOD)}"); Z.wait_for_timeout(600)
    def opened(name):  # (pressed at the side, as a favourite: what opens in a tab, and what's saved)
        pages_, saved_ = [], []; a_, b_ = (lambda p_: pages_.append(p_)), (lambda d_: saved_.append(d_)); Z.context.on('page', a_); Z.on('download', b_)
        Z.locator('[data-star]', has_text=name).first.click(); Z.wait_for_timeout(900); kinds_ = []
        for p_ in pages_:
            if p_.is_closed(): continue
            try: kinds_.append(p_.evaluate("() => document.contentType + (document.querySelector('#x, svg, script') ? ' with its markup' : '')"))
            except Exception as e: kinds_.append('?')
            p_.close()
        Z.context.remove_listener('page', a_); Z.remove_listener('download', b_); return kinds_, len(saved_)
    for how_ in ('as they are', 'locked with the vault'):
        if how_ != 'as they are':
            picks_all(); act(Z, 'a.pdf', 'Lock with'); Z.wait_for_selector('#vault-password'); Z.wait_for_timeout(400); Z.fill('#vault-password', 'vault words'); Z.fill('#vault-again', 'vault words') if Z.locator('#vault-again').count() else None; Z.click('#vault-go')
            Z.wait_for_function(f"() => document.querySelectorAll('#list [data-place=here] [aria-label=Locked]').length === {len(BAD) + len(GOOD)}", timeout=60_000); Z.wait_for_timeout(900)
        was_ = {n_: opened(n_) for n_ in BAD}; check(all(v_ == ([], 1) for v_ in was_.values()), f'files by another, pages and drawings under any name and type, {how_}: only downloaded, none a page ({was_})')
        was_ = {n_: opened(n_) for n_ in GOOD}; check(all(v_ == (['text/plain'], 0) for v_ in was_.values()), f'and texts, {how_}: opened, as text only ({was_})')
        Z.locator('#list [role=listbox]').last.focus(); Z.keyboard.press('Escape'); Z.wait_for_timeout(300)  # (one at a time)
        offered_ = {n_: any(x.split('\n')[0] == 'Open' for x in menu_of(Z, n_)) for n_ in BAD | GOOD}; check(offered_ == {n_: n_ in GOOD for n_ in BAD | GOOD}, f'Open in a new tab offered, {how_}: only for what opens ({[k for k, v in offered_.items() if v]})')
        row(Z, 'e.svg').click(); Z.keyboard.press('Space'); Z.wait_for_function("() => { const i = document.querySelector('#quick-look img'); return i && i.naturalWidth > 0 }", timeout=15_000); check(True, f'an SVG, {how_}: still looked at, as a picture'); Z.keyboard.press('Space'); Z.wait_for_selector('#quick-look', state='detached'); Z.keyboard.press('Escape')
    check(Z.evaluate("() => localStorage.getItem('evil')") is None, 'and nothing of theirs ran here')
    # (names with markup: a file, a folder, a person, a zip's, a PDF's own words)
    import zipfile, io
    cat_.put('/api/core/me/name', json={'name': '<b class=evil>x'}).raise_for_status(); boss.put(f'/api/dbcat/store/{both_}/shares/ann', json={'role': 'viewer'}).raise_for_status()
    z_ = io.BytesIO(); zf_ = zipfile.ZipFile(z_, 'w'); zf_.writestr(f'{EVIL}/{EVIL}.txt', 'x'); zf_.close()
    pdf_ = f"%PDF-1.4\\n1 0 obj<</Type/Catalog/Pages 2 0 R>>endobj\\n2 0 obj<</Type/Pages/Kids[3 0 R]/Count 1>>endobj\\n3 0 obj<</Type/Page/Parent 2 0 R/MediaBox[0 0 200 200]>>endobj\\n4 0 obj<</Author({EVIL})/Title({EVIL})>>endobj\\ntrailer<</Root 1 0 R/Info 4 0 R>>\\n%%EOF".encode()
    from_ = cat_.post('/api/dbcat/store/folders', json={'name': f'{EVIL} theirs'}).json()['id']; put3(cat_, f'{EVIL}.txt', b'x', 'text/plain', from_); put3(cat_, f'{EVIL}.zip', z_.getvalue(), 'application/zip', from_); put3(cat_, f'{EVIL}.pdf', pdf_, 'application/pdf', from_); put3(cat_, f'{EVIL}.weird', b'x', EVIL, from_)
    cat_.put(f'/api/dbcat/store/{from_}/shares/boss', json={'role': 'viewer'}).raise_for_status(); cat_.post(f'/api/dbcat/store/{from_}/link', json={})
    clean = lambda: Z.evaluate("() => !window.evil && !document.querySelector('.evil, img[src=nowhere]')"); said_ = {}
    def look(what): Z.wait_for_timeout(700); said_[what] = (clean(), '<b class=evil>' in Z.inner_text('body'))
    Z.click('#refresh'); Z.click('#nav-shared'); row(Z, 'Together').or_(Z.locator('#list [data-place=here] [data-item]')).first.wait_for(); look('shared, by whom')
    Z.locator('#list [data-place=here] [data-item]').first.dblclick(); Z.wait_for_function("() => document.querySelectorAll('#list [data-place=here] [data-item]').length === 4"); look('its files, the path')
    for k_ in range(4):
        Z.locator('#list [data-place=here] [data-item]').nth(k_).click(); Z.keyboard.press('Space'); Z.wait_for_selector('#quick-look'); Z.wait_for_timeout(800); look(f'looked at {k_}'); Z.keyboard.press('i'); Z.wait_for_timeout(500); look(f'info {k_}'); Z.keyboard.press('i'); Z.keyboard.press('Space'); Z.wait_for_selector('#quick-look', state='detached')
    Z.locator('#list [data-place=here] [data-item]').first.click(button='right'); look('a menu'); Z.keyboard.press('Escape')
    Z.keyboard.press('Control+f'); Z.keyboard.type('<b class'); Z.wait_for_function("() => document.querySelectorAll('#list [data-place=here] mark').length >= 4"); look('searched for'); Z.keyboard.press('Escape'); Z.wait_for_timeout(500)
    Z.locator('aside').get_by_text('Mailbox').click(); Z.wait_for_selector('[role=dialog]'); look('the mailbox'); Z.keyboard.press('Escape'); Z.wait_for_timeout(500)
    Z.click('#nav-files'); row(Z, 'Together').wait_for(); act(Z, 'Together', 'Share with accounts…'); Z.wait_for_selector('[role=dialog]'); Z.wait_for_function("() => document.querySelector('[role=dialog]').textContent.includes('<b class')"); look('shared with'); Z.keyboard.press('Escape'); Z.wait_for_timeout(400)
    mine_ = boss.post('/api/dbcat/store/folders', json={'name': f'{EVIL} mine'}).json()['id']; Z.click('#refresh'); row(Z, 'Together').wait_for(); Z.wait_for_timeout(500); Z.locator('#list [data-place=here] [data-item]', has_text=' mine').first.click(); Z.keyboard.press('Delete'); look('told of the trash'); Z.click('#nav-trash'); look('the trash')
    check(all(a for a, _ in said_.values()) and sum(b for _, b in said_.values()) >= 12, f'names with markup, wherever they are shown: words, never markup ({said_})')
    Z.evaluate("() => localStorage.removeItem('evil')")
    # (an editor: nothing of locking in what's shared with them, it's the owner's)
    cat_.put('/api/core/me/name', json={'name': 'Ann'}); boss.put(f'/api/dbcat/store/{both_}/shares/ann', json={'role': 'editor'}).raise_for_status(); Z.context.close()
    E_ = browse(); connect(E_, 'ann'); E_.click('#nav-shared'); row(E_, 'Together').dblclick(); E_.wait_for_selector('#upload'); E_.wait_for_timeout(900); E_.locator('#list').click(button='right', position={'x': 400, 'y': 620}); E_.wait_for_selector('[role=menuitem]'); m_ = [x.strip() for x in E_.get_by_role('menuitem').all_text_contents()]; E_.keyboard.press('Escape'); E_.wait_for_timeout(300)
    E_.evaluate("() => { window.took = 0; HTMLInputElement.prototype.click = function () { window.took++ } }"); E_.keyboard.press('Shift+U'); took_ = E_.evaluate('() => window.took')
    check(any(x.startswith('Upload') for x in m_) and not any(x.startswith('Upload locked') for x in m_) and took_ == 0, f"an editor, in what's shared: uploads, but not locked ({m_})"); E_.context.close()
    boss.post('/api/dbcat/store/trash/empty', json={}); [boss.delete(f'/api/dbcat/store/{x_}') for x_ in (both_,)]; cat_.delete(f'/api/dbcat/store/{from_}')

    # ---------- a server with no dbcat (one not updated yet), updated while the page is open; and one where it's turned off ----------
    port2 = free(); srv2, data2 = f'http://127.0.0.1:{port2}', tempfile.mkdtemp(prefix='dbcat-srv2-')
    def serve2(with_dbcat):
        code = SERVE.replace(repr(data), repr(data2)).replace(f'{SERVER}', f'{port2}')
        if not with_dbcat: code = code.replace('apps=[dbcat.app, bibcat]', 'apps=[bibcat]')
        assert str(port2) in code and repr(data2) in code and ('apps=[bibcat]' in code) != with_dbcat
        others.append(subprocess.Popen([str(ROOT / '.venv/bin/python'), '-c', code], cwd=str(ROOT), env={**env, 'CORECAT_NO_UPDATES': '1', 'CORECAT_NO_MDNS': '1', 'CORECAT_NO_TAILSCALE': '1', 'CORECAT_NO_DIALOG': '1'}))
        for _ in range(100):
            try: httpx.get(f'{srv2}/api/core/server'); return
            except httpx.HTTPError: time.sleep(.3)
        raise AssertionError('the second server never came up')
    serve2(False)
    admin2 = httpx.Client(base_url=srv2); admin2.post('/api/core/setup', json={'username': 'boss', 'password': PASSWORD}).raise_for_status(); admin2.post('/api/core/login', json={'username': 'boss', 'password': PASSWORD}).raise_for_status()
    N = browse(); connect(N, 'boss', srv2); N.wait_for_selector('#absent[data-why=none]'); N.wait_for_timeout(500); shot(N, 'absent.png')
    said = N.inner_text('#absent'); check('have dbcat yet' in said and 'hubcat server 1.5 or later' in said and 'Try again' in said, f'a server with no dbcat: said so, and what it comes with ({said!r})')
    needs = '#upload, #new-folder, #search, #list, #nav-files, #nav-trash, #usage'
    def nothing_opens(page):
        for k_ in ('Shift+N', 'Control+f', '/', 'Control+l'): page.keyboard.press(k_)
        page.evaluate("""() => { window.took = 0; HTMLInputElement.prototype.click = function () { window.took++ } }"""); page.keyboard.press('u'); page.keyboard.press('Shift+U')
        took = page.evaluate("""() => { const dt = new DataTransfer(); dt.items.add(new File(['x'], 'x.txt')); const e = new DragEvent('dragover', { bubbles: true, cancelable: true, dataTransfer: dt }); document.body.dispatchEvent(e); return window.took + (e.defaultPrevented ? 1 : 0) }""")
        page.wait_for_timeout(300); return page.locator(needs).count() == 0 and page.locator('[role=dialog], #path-field').count() == 0 and took == 0
    check(nothing_opens(N), 'no New folder, Upload, search or places there, nor by their keys, nor a file dropped')
    N.set_viewport_size({'width': 390, 'height': 780}); N.wait_for_timeout(600); shot(N, 'absent-phone.png'); wide = N.evaluate('() => document.documentElement.scrollWidth'); check(wide == 390 and N.locator('#absent').is_visible(), f'a phone: the same, nothing cut ({wide})'); N.set_viewport_size({'width': 1200, 'height': 780})
    others[-1].terminate(); others[-1].wait(timeout=20); N.click('#try-again'); N.wait_for_selector('[data-sonner-toast]', timeout=30_000); check(N.locator('#absent[data-why=none]').count() == 1, 'stopped to be updated, Try again: told it can\'t be reached, what was said stays')
    serve2(True); N.wait_for_selector('#try-again:not([disabled])', timeout=30_000); N.click('#try-again'); N.wait_for_selector('#list-empty', timeout=30_000); check(N.locator('#upload').is_visible() and N.locator('#nav-files').is_visible() and N.locator('#absent').count() == 0, 'updated, Try again: My files, without loading the page again')
    # (turned off there by its admin: not told to update)
    admin2.put('/api/core/admin/apps/dbcat', json={'on': False}).raise_for_status(); N.click('#refresh'); N.wait_for_selector('#absent[data-why=off]'); N.wait_for_timeout(400); shot(N, 'turned-off.png')
    said = N.inner_text('#absent'); check('turned off on this server' in said and 'hubcat' not in said and nothing_opens(N), f'turned off by the admin: told that, nothing of updating ({said!r})')
    admin2.put('/api/core/admin/apps/dbcat', json={'on': True}).raise_for_status(); N.click('#try-again'); N.wait_for_selector('#list-empty'); check(N.locator('#absent').count() == 0, 'on again, Try again: My files')
    N.context.close()

    browser.close()

    # (the browser's own Back, through an extension, as the phone's button does: it passes over steps made with no press, which Playwright's
    # go_back doesn't; and every look at the page without `evaluate`, which counts as a press)
    ext = pathlib.Path(tempfile.mkdtemp(prefix='dbcat-ext-'))
    (ext / 'manifest.json').write_text(json.dumps({'manifest_version': 3, 'name': 'back', 'version': '1', 'background': {'service_worker': 'bg.js'}, 'permissions': ['tabs']}))
    (ext / 'bg.js').write_text("self.back = async () => { const [t] = await chrome.tabs.query({ active: true }); await chrome.tabs.goBack(t.id).catch(() => {}) }")
    under = boss.post('/api/dbcat/store/folders', json={'name': 'One'}).json()['id']
    for name in ('Two', 'Three'): under = boss.post('/api/dbcat/store/folders', json={'name': name, 'parent': under}).json()['id']
    many = boss.post('/api/dbcat/store/folders', json={'name': 'Many'}).json()['id']
    for k in range(40): boss.post('/api/dbcat/store/folders', json={'name': f'sub {k:02}', 'parent': many})
    for size in ((400, 820), (1180, 820)):
        ctx = p.chromium.launch_persistent_context(tempfile.mkdtemp(prefix='dbcat-phone-'), executable_path=str(CHROME), headless=False, locale='en-US', has_touch=True, is_mobile=True,
            viewport={'width': size[0], 'height': size[1]}, args=['--headless=new', f'--disable-extensions-except={ext}', f'--load-extension={ext}'])
        ctx.add_init_script(f"if (location.href.startsWith({json.dumps(home)})) localStorage.setItem('dbcat:hub', {json.dumps(HUB)})")
        worker = ctx.service_workers[0] if ctx.service_workers else ctx.wait_for_event('serviceworker')
        Z = ctx.pages[0]; Z.goto(home); connect(Z, 'boss'); Z.wait_for_selector('#list [data-place=here] [data-item][data-name="One"]')
        cdp, phone = ctx.new_cdp_session(Z), size[0] < 600
        def ev(x): return cdp.send('Runtime.evaluate', {'expression': x, 'returnByValue': True, 'userGesture': False})['result'].get('value')
        def until(x):
            for _ in range(80):
                if ev(x): return
                time.sleep(.1)
            raise RuntimeError(f'never: {x}')
        def touch(sel, ms=60, times=1):
            until(f'!!document.querySelector({json.dumps(sel)})')
            x, y = ev(f"(() => {{ const b = [...document.querySelectorAll({json.dumps(sel)})].at(-1).getBoundingClientRect(); return [b.x + Math.min(b.width / 2, 120), b.y + b.height / 2] }})()")
            for _ in range(times):
                cdp.send('Input.dispatchTouchEvent', {'type': 'touchStart', 'touchPoints': [{'x': x, 'y': y}]}); time.sleep(ms / 1000); cdp.send('Input.dispatchTouchEvent', {'type': 'touchEnd', 'touchPoints': []}); time.sleep(.08)
            time.sleep(.9)
        def press_(key, code, text=''): cdp.send('Input.dispatchKeyEvent', {'type': 'keyDown', 'key': key, 'code': code, 'text': text}); cdp.send('Input.dispatchKeyEvent', {'type': 'keyUp', 'key': key, 'code': code}); time.sleep(.8)
        item_ = lambda name: f'#list [data-place=here] [data-item][data-name="{name}"]'
        into_ = lambda name: touch(item_(name)) if phone else touch(item_(name), times=2)
        pick_ = (lambda name: touch(item_(name), 650)) if phone else (lambda name: touch(item_(name)))
        look_ = (lambda name: touch(item_(name))) if phone else (lambda name: (touch(item_(name)), press_(' ', 'Space', ' ')))
        NOW = """(() => { if (!location.href.startsWith(%s)) return 'left'; const q = (s) => document.querySelectorAll(s).length
            return [q('[role=menu][data-state=open], [role=dialog][data-state=open]') ? 'over' : '', q('[data-drawer]') ? 'drawer' : '', q('#quick-look') ? 'look' : '', q('[data-place=here] [data-item][aria-selected=true]') ? 'picked' : '', 'in ' + [...document.querySelectorAll('#crumbs [data-crumb]')].at(-1)?.dataset.crumb].filter(Boolean).join(', ') })()""" % json.dumps(home)
        def way(steps):
            cdp.send('Page.navigate', {'url': 'about:blank'}); time.sleep(.3); cdp.send('Page.navigate', {'url': home}); until(f"!!document.querySelector({json.dumps(item_('One'))})"); time.sleep(1)
            for step_ in steps: step_()
            out = [ev(NOW)]
            while out[-1] != 'left' and len(out) < 8:
                worker.evaluate('() => self.back()'); time.sleep(1.1); out.append(ev(NOW))
            return out
        top, w = 'in My files', f'{size[0]}×{size[1]}'
        def backs(name, steps, want):
            got = way(steps); check(got == [*want, 'left'], f"Back, {w}: {name} ({' → '.join(map(str, got))})")
        backs('what is picked let go, then dbcat left', [lambda: pick_('read me.txt')], [f'picked, {top}', top])
        backs('three folders deep: up one by one', [lambda: into_('One'), lambda: into_('Two'), lambda: into_('Three')], ['in Three', 'in Two', 'in One', top])
        write_ = lambda text: (touch('#search'), cdp.send('Input.insertText', {'text': text}), time.sleep(1.2))
        backs('the search opened, nothing written: closed', [lambda: touch('#search')], [top, top])
        backs('a folder gone into from what was found: what was found, then where one was', [lambda: write_('Two'), lambda: into_('Two')], ['in Two', 'in Search results', top])
        held = '' if phone else 'picked, '
        backs('the look in a folder: closed, then up', [lambda: into_('Looks'), lambda: look_('a-wide.png')], [f'look, {held}in Looks', *([] if phone else ['picked, in Looks']), 'in Looks', top])
        if phone:
            backs('a menu over what is picked', [lambda: pick_('read me.txt'), lambda: touch('#picked-more')], [f'over, picked, {top}', f'picked, {top}', top])
            backs('a dialog over what is picked', [lambda: pick_('read me.txt'), lambda: touch('#picked-move')], [f'over, picked, {top}', f'picked, {top}', top])
            backs('the side drawer', [lambda: touch('header [aria-label=Menu]')], [f'drawer, {top}', top])
        # (picked and let go again and again; the long press ended by the browser too (touchcancel), as a phone may)
        for end in ('touchEnd', 'touchCancel'):
            cdp.send('Page.navigate', {'url': 'about:blank'}); time.sleep(.3); cdp.send('Page.navigate', {'url': home}); until(f"!!document.querySelector({json.dumps(item_('One'))})"); time.sleep(1)
            into_('One'); worker.evaluate('() => self.back()'); time.sleep(1.1) # (a tap first, then back at the top)
            got = []
            for _ in range(5):
                x, y = ev(f"(() => {{ const b = document.querySelector({json.dumps(item_('read me.txt'))}).getBoundingClientRect(); return [b.x + 100, b.y + b.height / 2] }})()")
                cdp.send('Input.dispatchTouchEvent', {'type': 'touchStart', 'touchPoints': [{'x': x, 'y': y}]}); time.sleep(.65); cdp.send('Input.dispatchTouchEvent', {'type': end, 'touchPoints': []}); time.sleep(.5)
                got.append(ev(NOW)); worker.evaluate('() => self.back()'); time.sleep(1.1); got.append(ev(NOW))
                if got[-1] == 'left': break
            if phone: check(got == [f'picked, {top}', top] * 5, f'Back, {w}: picked by a long press ({end}) and let go, five times over ({" → ".join(map(str, got))})')
            else: check('left' not in got, f'Back, {w}: a long press ({end}) and Back, five times over: still here ({" → ".join(map(str, got))})') if f'picked, {top}' in got else print('  (a long press picks nothing here)', got)
        if phone:
            # (a file's row tapped where the look's buttons come to be: only looked at; the click the browser makes of the tap isn't theirs)
            rows_ = boss.post('/api/dbcat/store/folders', json={'name': 'Rows'}).json()['id']
            cdp.send('Page.navigate', {'url': home}); until(f"!!document.querySelector({json.dumps(item_('read me.txt'))})"); small = ev(f"document.querySelector({json.dumps(item_('read me.txt'))}).dataset.item")
            for _ in range(18): boss.post(f'/api/dbcat/store/{small}/copy', json={'to': rows_}).raise_for_status()
            hit = []
            for x in (235, 330):
                cdp.send('Page.navigate', {'url': 'about:blank'}); time.sleep(.3); cdp.send('Page.navigate', {'url': home}); until(f"!!document.querySelector({json.dumps(item_('Rows'))})"); time.sleep(1); into_('Rows')
                ev("window.pressed = []; addEventListener('click', (e) => { const b = e.target.closest('button'); if (b) pressed.push(b.id || b.ariaLabel) })")
                cdp.send('Input.dispatchTouchEvent', {'type': 'touchStart', 'touchPoints': [{'x': x, 'y': 780}]}); time.sleep(.06); cdp.send('Input.dispatchTouchEvent', {'type': 'touchEnd', 'touchPoints': []}); time.sleep(1.2)
                under_ = ev(f"document.elementFromPoint({x}, 780)?.closest('button')?.id"); hit.append((ev(NOW), under_, ev('window.pressed.join()')))
                touch('#quick-look-close'); hit.append(ev(NOW))
            check(hit == [('look, in Rows', 'quick-look-download', ''), 'in Rows', ('look, in Rows', 'quick-look-open', ''), 'in Rows'], f"a row tapped where the look's buttons come: looked at, and no button pressed by it; the next tap is ({hit})")
            # (a finger swept rightward: one thing done by it, the side not pulled out along with it)
            def swept(name, sel, want, dx=220):
                x, y = ev(f"(() => {{ const b = document.querySelector({json.dumps(sel)}).getBoundingClientRect(); return [b.x + (45 if {str(dx > 0).lower()} else 300), b.y + Math.min(b.height / 2, 300)] }})()".replace('45 if true else 300', '45').replace('45 if false else 300', '300'))
                cdp.send('Input.dispatchTouchEvent', {'type': 'touchStart', 'touchPoints': [{'x': x, 'y': y}]}); side = []
                for k in range(1, 21):
                    time.sleep(.016); cdp.send('Input.dispatchTouchEvent', {'type': 'touchMove', 'touchPoints': [{'x': x + dx * k / 20, 'y': y + k / 5}]})
                    side.append(ev("document.querySelector('[role=dialog][inert], [data-drawer]').getBoundingClientRect().right > 1"))
                cdp.send('Input.dispatchTouchEvent', {'type': 'touchEnd', 'touchPoints': []}); time.sleep(.9)
                got = ev(NOW); check(got == want and any(side) == ('drawer' in want), f'a swipe: {name} ({got}; the side moved: {any(side)})')
            fresh_ = lambda: (cdp.send('Page.navigate', {'url': 'about:blank'}), time.sleep(.3), cdp.send('Page.navigate', {'url': home}), time.sleep(.5), until(f"!!document.querySelector({json.dumps(item_('One'))})"), time.sleep(1))
            fresh_(); swept('at the top, the side pulled out', '#list', f'drawer, {top}')
            fresh_(); pick_('read me.txt'); swept('what is picked let go', '#list', top)
            fresh_(); into_('One'); swept('out of a folder', '#list', top)
            fresh_(); into_('Many'); swept('out of a long list, begun on a row', item_('sub 05'), top)
            fresh_(); into_('Round six'); look_('e.zip'); until("!!document.querySelector('#quick-look-zip [data-zip]')"); time.sleep(.5)
            for _ in range(30):
                n_ = ev("document.querySelectorAll('#quick-look-zip [data-zip]').length"); ev("[...document.querySelectorAll('#quick-look-zip li > div')].at(-1).click()"); time.sleep(.06)
            time.sleep(.6); over_ = "document.querySelector('#quick-look-zip').closest('[data-scroller]').scrollLeft"
            swept('the zip tree pushed leftward', '#quick-look-content', 'look, in Round six', dx=-200); there = ev(over_)
            swept('and back', '#quick-look-content', 'look, in Round six', dx=150); check(there > 50 and ev(over_) < there, f'a phone: the zip tree scrolls sideways under the finger ({there:.0f} → {ev(over_):.0f})')
        # (swept far, as a thumb does: the browser's own swipe back or forward mustn't take it, and leave dbcat)
        far = 330 if phone else 700
        def swept_far(name, steps, want, dx=far, at_=45):
            cdp.send('Page.navigate', {'url': 'about:blank'}); time.sleep(.3); cdp.send('Page.navigate', {'url': home}); until(f"!!document.querySelector({json.dumps(item_('One'))})"); time.sleep(1)
            for step_ in steps: step_()
            x = at_ if phone else 300
            if dx < 0: x -= dx
            cdp.send('Input.dispatchTouchEvent', {'type': 'touchStart', 'touchPoints': [{'x': x, 'y': 420}]})
            for k in range(1, 26): time.sleep(.016); cdp.send('Input.dispatchTouchEvent', {'type': 'touchMove', 'touchPoints': [{'x': x + dx * k / 25, 'y': 420 + k / 5}]})
            cdp.send('Input.dispatchTouchEvent', {'type': 'touchEnd', 'touchPoints': []}); time.sleep(1.6)
            got = ev(NOW); check(got in want if isinstance(want, tuple) else got == want, f'swept {abs(dx)} px {"right" if dx > 0 else "left"}, {w}: {name} ({got})')
        kept_ = '' if phone else 'picked, '
        swept_far('one picked', [lambda: pick_('read me.txt')], top if phone else f'picked, {top}')
        swept_far('in a folder', [lambda: into_('One')], top if phone else 'in One')
        swept_far('in a long list', [lambda: into_('Many')], top if phone else 'in Many')
        swept_far('one picked in a folder: only let go', [lambda: into_('Many'), lambda: pick_('sub 03')], 'in Many' if phone else 'picked, in Many')
        swept_far('the look open: stays', [lambda: into_('Looks'), lambda: look_('a-wide.png')], f'look, {kept_}in Looks')
        swept_far('a zip looked at, its tree at its start: stays', [lambda: into_('Round six'), lambda: look_('e.zip')], f'look, {kept_}in Round six')
        swept_far('leftward in a folder, with a step ahead: stays', [lambda: into_('One'), lambda: into_('Two'), lambda: (worker.evaluate('() => self.back()'), time.sleep(1.1))], 'in One', dx=-far)
        if phone:
            swept_far('at the top: the side', [], f'drawer, {top}')
            # (from the screen's very edge, it's the system's Back: left alone, so one Back at the most, not that and a swipe of dbcat's)
            swept_far("from the screen's edge, two folders deep: one Back, if the browser makes it one", [lambda: into_('One'), lambda: into_('Two')], ('in One', 'in Two'), at_=8)
            cdp.send('Page.navigate', {'url': 'about:blank'}); time.sleep(.3); cdp.send('Page.navigate', {'url': home}); until(f"!!document.querySelector({json.dumps(item_('One'))})"); time.sleep(1); into_('One')
            cdp.send('Input.dispatchTouchEvent', {'type': 'touchStart', 'touchPoints': [{'x': 60, 'y': 420}]})
            for k in range(1, 9): time.sleep(.016); cdp.send('Input.dispatchTouchEvent', {'type': 'touchMove', 'touchPoints': [{'x': 60 + 5 * k, 'y': 420}]})
            cdp.send('Input.dispatchTouchEvent', {'type': 'touchCancel', 'touchPoints': []}); time.sleep(1)
            check(ev(NOW) == 'in One', f'a swipe the system takes over (touchcancel): nothing done ({ev(NOW)})')
        ctx.close()
except Exception:
    for name in ('X', 'Y'):  # (what each browser showed as it failed, for a person to look at)
        if globals().get(name) and SHOTS:
            try: globals()[name].screenshot(path=str(SHOTS / f'failed-{name}.png'))
            except Exception: pass
    raise
finally:
    for s_ in others: s_.kill()
    if globals().get('p'): p.stop()
    server.terminate()

print('all passed' if not failed else f'{len(failed)} failed')
sys.exit(1 if failed else 0)
