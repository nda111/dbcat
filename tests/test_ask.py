"""Asking askcat from dbcat (corecat 1.13's CommandWindow; csw-studio's task 04), with a pretend askcat that provides 'ask' and keeps
what it was asked: the cat at the bottom right holding dbcat's server; Ctrl+K, the menus' "Ask askcat" and Quick look's button opening
the box about those picked (else the place open, else all of dbcat), each thing given as a reference (its id and path), never its
contents; a phone's sheet; none of it when askcat isn't there. Only that: the rest of dbcat is test_app.py's. Invented files only.
uv run python tests/test_ask.py [folder for pictures] [--no-build: the test build there is]"""
import functools, hashlib, http.server, json, os, pathlib, socket, subprocess, sys, tempfile, threading, time
import httpx
from playwright.sync_api import sync_playwright

for name in ('DISPLAY', 'WAYLAND_DISPLAY'): os.environ.pop(name, None)
ROOT = pathlib.Path(__file__).resolve().parent.parent
args = [a for a in sys.argv[1:] if not a.startswith('--')]
SHOTS = pathlib.Path(args[0]) if args else None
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
hub_out = pathlib.Path(tempfile.mkdtemp(prefix='dbcat-ask-hub-'))
if '--no-build' not in sys.argv:
    subprocess.run(['npm', 'run', 'build:test', '-w', '@dbcat/web'], cwd=ROOT, check=True, stdout=subprocess.DEVNULL, env=env)
subprocess.run(['node', 'node_modules/@corecat/client/test-hub/build.mjs', '--app', 'dbcat', '--out', str(hub_out)], cwd=ROOT, check=True, stdout=subprocess.DEVNULL, env=env)
(hub_out / '_corecat').mkdir(); (hub_out / '_corecat/site.json').write_text('{}')
hub_srv = http.server.ThreadingHTTPServer(('127.0.0.1', HUB_PORT), functools.partial(Quiet, directory=str(hub_out)))
threading.Thread(target=hub_srv.serve_forever, daemon=True).start()
web = http.server.ThreadingHTTPServer(('localhost', 0), functools.partial(Quiet, directory=ROOT / 'apps/web/dist-test'))
threading.Thread(target=web.serve_forever, daemon=True).start()
home = f'http://localhost:{web.server_port}/'
data = tempfile.mkdtemp(prefix='dbcat-ask-srv-')
seen, gone = pathlib.Path(data) / 'asked.json', pathlib.Path(data) / 'askcat-gone'
# (a pretend askcat: ready unless the file askcat-gone is there (then as if none provided it), and what it's asked kept in asked.json)
SERVE = f"""
import json, pathlib
from corecat import App, config as C
from corecat.server import create_app
import dbcat_server.plugin as dbcat
import uvicorn
import corecat.core as K
K.API_PER_MINUTE = 100_000
askcat = App(name='askcat', version='0.0.0', provides=['ask'])
SEEN, GONE = pathlib.Path({str(seen)!r}), pathlib.Path({str(gone)!r})

MOVE = 'Move both into Old'
said = []

class Pretend:
    def __init__(self, core): self.core, self.prompt = core, ''
    def ready(self, user):
        return {{'ready': False, 'why': 'none'}} if GONE.exists() else {{'ready': True, 'model': 'pretend'}}
    def start(self, a):
        SEEN.write_text(json.dumps({{'app': a.app, 'prompt': a.prompt, 'context': a.context}})); self.prompt = a.prompt
        a.lent.close()
        return {{'run': 'r1', 'chat': 'c1'}}
    def state(self, user, app, run, after, tafter):
        if self.prompt == MOVE and not said:  # (a change: dbcat's own card, as askcat makes it: app, tool, args and marks with it)
            args = {{'paths': ['Field notes.txt', 'Plan.txt'], 'to': 'Old'}}
            v = self.core.tools.card_view(user, 'dbcat', 'move', args, 'en')
            return {{'at': 1, 'text': 'I will move them:', 'done': False, 'card': {{'id': 'k1', 'kind': 'change', 'name': 'dbcat_move', 'app': 'dbcat', 'tool': 'move', 'args': args, **v}}}}
        if self.prompt == MOVE:
            return {{'at': 1, 'text': 'Left as they are.', 'done': True}}
        return {{'at': 1, 'text': 'Both are notes. Their lengths: $x^2$.', 'done': True}}
    def stop(self, *a): pass
    def approve(self, user, app, run, card, say, words, answer=None):
        said.append(say); SEEN.with_name('said.json').write_text(json.dumps({{'say': say, 'answer': answer}}))
    def picture(self, *a): return {{'file': 'x'}}

askcat.provide('ask')(lambda core: Pretend(core))
cfg = C.load({data!r}, port={SERVER}, hub_origins={HUB!r})
uvicorn.run(create_app(cfg, apps=[dbcat.app, askcat]), host='127.0.0.1', port={SERVER}, log_level='warning')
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

    def put(name, raw, locked=False):
        h = hashlib.sha256(raw).hexdigest()
        u = mina.post('/api/dbcat/store/uploads', json={'name': name, 'size': len(raw), 'type': 'text/plain', 'blocks': [[h, len(raw)]], 'locked': locked, **({} if locked else {'sha256': h})}).json()
        if h in u['missing']: mina.put(f"/api/dbcat/store/uploads/{u['upload']}/blocks/{h}", content=raw, headers={'Content-Type': 'application/octet-stream'}).raise_for_status()
        return mina.post(f"/api/dbcat/store/uploads/{u['upload']}/done", json={}).json()['id']

    notes, plan = put('Field notes.txt', b'whiskers: long'), put('Plan.txt', b'measure them')
    diary = put('Diary.txt', b'CCBLK001 sealed', locked=True)
    mina.post('/api/dbcat/store/folders', json={'name': 'Old'}).raise_for_status()
    p = sync_playwright().start(); browser = p.chromium.launch(executable_path=str(CHROME))

    def browse(**kw):
        ctx = browser.new_context(**{'locale': 'en-US', 'viewport': {'width': 1200, 'height': 760}, **kw})
        ctx.add_init_script(f"if (location.href.startsWith({json.dumps(home)})) localStorage.setItem('dbcat:hub', {json.dumps(HUB)})")
        page = ctx.new_page(); page.on('pageerror', lambda e: print('  [page error]', e, flush=True)); page.goto(home)
        page.click('#connect'); page.wait_for_url(lambda u: u.startswith(f'{HUB}/connect/')); page.wait_for_load_state('load')
        page.fill('#server', SRV); page.click('button'); page.wait_for_url(lambda u: u.startswith(SRV), timeout=15_000)
        page.wait_for_selector('#username', state='visible'); page.fill('#username', 'mina'); page.fill('#password', PASSWORD); page.keyboard.press('Enter')
        page.wait_for_url(lambda u: u.startswith(f'{SRV}/connect?')); page.wait_for_selector('#go', state='visible'); page.click('#go')
        page.wait_for_url(lambda u: u.startswith(home), timeout=15_000); page.wait_for_selector('#list [data-place=here] [data-item][data-name="Plan.txt"]')
        return page

    def shot(page, name):
        if SHOTS: page.screenshot(path=str(SHOTS / name))

    row = lambda name: f'#list [data-place=here] [data-item][data-name="{name}"]'
    scopes = lambda page: page.eval_on_selector_all('[data-command-box] [data-command-scope]', "bs => bs.map((b) => [b.dataset.commandScope, b.textContent.trim(), b.getAttribute('aria-checked')])")
    X = browse()
    X.wait_for_selector('[data-command-cat]', state='visible')
    cat = X.eval_on_selector('[data-command-cat]', "c => ({ item: !!c.querySelector('[data-cat-item=paws]'), blue: !!c.querySelector('[data-cat-item] rect[fill=\"#1d5fbf\"]'), right: innerWidth - c.getBoundingClientRect().right, bottom: innerHeight - c.getBoundingClientRect().bottom })")
    check(cat['item'] and cat['blue'] and cat['right'] < 80 and cat['bottom'] < 60, f"askcat's cat at the bottom right, holding a server in dbcat's blue ({cat})")
    check(X.locator('#ask').count() == 0, 'no Ask button in the header any more: the cat is the way in')
    X.click(row('Field notes.txt')); X.click(row('Plan.txt'), modifiers=['Control']); X.click(row('Diary.txt'), modifiers=['Control'])
    X.keyboard.press('Control+k'); X.wait_for_selector('[data-command-box] [data-command-field]', state='visible')
    sc = scopes(X)
    check([x[0] for x in sc] == ['picked', 'place', 'app'] and sc[0][2] == 'true' and '3 picked' in sc[0][1] and 'My files' in sc[1][1] and 'All of dbcat' in sc[2][1],
          f'Ctrl+K: the box, about those picked first, then the place open, then all of dbcat ({sc})')
    sug = X.eval_on_selector_all('[data-command-suggestion]', 'bs => bs.map((b) => b.textContent.trim())')
    check('What are these?' in sug, f"dbcat's suggestions for those picked ({sug})")
    X.wait_for_timeout(700)
    top = X.evaluate("() => { const r = document.querySelector('[data-command-field]').getBoundingClientRect(); const e = document.elementFromPoint(r.x + 20, r.y + r.height / 2); return !!e?.closest('[data-command-box]') }")
    check(top, 'the box over the list, not under it')
    shot(X, 'ask-picked.png')
    X.fill('[data-command-field]', 'What are these?'); X.keyboard.press('Enter')
    X.wait_for_function("() => document.body.innerText.includes('Both are notes.')", timeout=15_000)
    asked = json.loads(seen.read_text())
    part = asked['context'][0] if asked['context'] else {}
    check(asked['app'] == 'dbcat' and asked['prompt'] == 'What are these?' and part.get('kind') == 'scope' and part.get('of') == 'picked'
          and sorted(x['id'] for x in part.get('items', [])) == sorted([notes, plan, diary]) and 'My files/Plan.txt' in [x['label'] for x in part.get('items', [])],
          f"askcat asked by dbcat about them as references: each by its id, with its path; never their contents ({asked})")
    if not X.locator('[data-command-box]').count():
        X.click('[data-command-cat]')
    X.wait_for_selector('[data-command-box] .katex', timeout=10_000)
    math = X.eval_on_selector('[data-command-box] .katex', '''k => { const m = k.querySelector('.katex-mathml'), h = k.querySelector('.katex-html'), s = getComputedStyle(m)
      return { pos: s.position, w: m.getBoundingClientRect().width, clip: s.clipPath, html: h.getBoundingClientRect().width } }''')
    check(math['pos'] == 'absolute' and math['w'] <= 1 and 'inset' in math['clip'] and math['html'] > 1,
          f"a formula in the answer drawn by KaTeX, its CSS there: the MathML out of sight, the letters drawn once ({math})")
    X.keyboard.press('Escape'); X.wait_for_selector('[data-command-box]', state='detached')
    check(X.locator(row('Plan.txt')).get_attribute('aria-selected') == 'true', 'Esc closes the box only: the files stay picked')
    X.locator(row('Plan.txt')).click(button='right'); X.wait_for_selector('[role=menu]')
    check(X.locator('[role=menu] [role=menuitem]', has_text='Ask askcat').count() == 1, "the menu has Ask askcat")
    X.locator('[role=menu] [role=menuitem]', has_text='Ask askcat').click(); X.wait_for_selector('[data-command-box] [data-command-field]', state='visible')
    sc = scopes(X)
    check(sc and sc[0][0] == 'picked' and sc[0][2] == 'true' and '3 picked' in sc[0][1], f'from the menu: the box, about those picked ({sc})')
    # (once the menu has gone: in the 0.2s it fades, its own Escape takes the key (corecat 1.13.0-dev.5))
    X.wait_for_selector('[role=menu]', state='detached'); X.keyboard.press('Escape'); X.wait_for_selector('[data-command-box]', state='detached', timeout=5000)
    check(X.locator(row('Plan.txt')).get_attribute('aria-selected') == 'true', "Esc with the focus outside the box (opened from the menu) closes the box only: the files stay picked")
    # (Quick look: about the file open there)
    X.click(row('Field notes.txt')); X.keyboard.press(' '); X.wait_for_selector('#quick-look-ask', state='visible')
    X.click('#quick-look-ask'); X.wait_for_selector('[data-command-box] [data-command-field]', state='visible')
    sc = scopes(X)
    check(sc and sc[0][2] == 'true' and 'Field notes.txt' in sc[0][1], f'in Quick look: about the file there ({sc})')
    shot(X, 'ask-quick-look.png')
    X.keyboard.press('Escape'); X.wait_for_selector('[data-command-box]', state='detached')
    if X.locator('#quick-look').count():
        X.keyboard.press('Escape'); X.wait_for_selector('#quick-look', state='detached')
    X.click(row('Diary.txt')); X.keyboard.press(' '); X.wait_for_selector('#quick-look')
    check(X.locator('#quick-look-ask').count() == 0, 'a locked file in Quick look: no Ask button')
    X.keyboard.press('Escape'); X.wait_for_selector('#quick-look', state='detached')
    # (What's new: 1.2.0's two pages first, their pictures there)
    X.click('button:has(.corecat-bulb)'); X.wait_for_selector('#corecat-news')
    first = X.locator('#corecat-news [aria-roledescription=slide]').first.locator('img')
    X.wait_for_function("i => i.complete && i.naturalWidth === 800", arg=first.element_handle(), timeout=10_000)
    check(first.get_attribute('src') == '/news/1.2.0-ask.webp' and 'askcat, a press away' in X.locator('#corecat-news').inner_text(),
          "What's new opens on 1.2.0: askcat's box first, its picture drawn")
    X.keyboard.press('Escape'); X.wait_for_selector('#corecat-news', state='detached')
    # (a change askcat asks for: dbcat's card, the rows it would change marked in the list, its ticks followed; No clears them)
    X.click(row('Field notes.txt')); X.click(row('Plan.txt'), modifiers=['Control'])
    X.keyboard.press('Control+k'); X.wait_for_selector('[data-command-box] [data-command-field]', state='visible')
    X.fill('[data-command-field]', 'Move both into Old'); X.keyboard.press('Enter')
    X.wait_for_selector('[data-command-card]', timeout=15_000); X.wait_for_timeout(300)
    marked = lambda: sorted(X.eval_on_selector_all('[data-row][data-ask-mark]', 'rs => rs.map((r) => r.dataset.row)'))
    rows = X.eval_on_selector_all('[data-command-card] [data-ask-row]', 'rs => rs.map((r) => r.dataset.askRow)')
    check(sorted(rows) == sorted([notes, plan]) and marked() == sorted([notes, plan]), f"askcat's card: dbcat's, a ticked row each, and both marked in the list ({rows}, {marked()})")
    shot(X, 'ask-card.png')
    # (the marks read in either theme: each marked row's name against what's behind it, every layer laid over the one under it, 4.5:1 at least)
    CONTRAST = """() => {
      const c = document.createElement('canvas').getContext('2d', { willReadFrequently: true })
      const rgba = (s) => { c.clearRect(0, 0, 1, 1); c.fillStyle = '#000'; c.fillStyle = s; c.fillRect(0, 0, 1, 1); const d = c.getImageData(0, 0, 1, 1).data; return [d[0], d[1], d[2], d[3] / 255] }
      const over = (top, under) => [0, 1, 2].map((i) => top[i] * top[3] + under[i] * (1 - top[3]))
      const lum = (x) => { const [r, g, b] = x.map((v) => { v /= 255; return v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4 }); return 0.2126 * r + 0.7152 * g + 0.0722 * b }
      return [...document.querySelectorAll('[data-row][data-ask-mark]')].map((row) => {
        const w = document.createTreeWalker(row, NodeFilter.SHOW_TEXT, { acceptNode: (n) => n.textContent.includes('.txt') ? 1 : 3 })
        const name = w.nextNode()?.parentElement ?? row
        const layers = []; for (let e = name; e; e = e.parentElement) layers.push(rgba(getComputedStyle(e).backgroundColor))
        let bg = [255, 255, 255]; const root = rgba(getComputedStyle(document.documentElement).backgroundColor); if (root[3]) bg = over(root, bg)
        for (const l of layers.reverse()) if (l[3]) bg = over(l, bg)
        const fg = over(rgba(getComputedStyle(name).color), bg), [a, b] = [lum(fg), lum(bg)].sort((p, q) => q - p)
        return [name.textContent, Math.round(((a + 0.05) / (b + 0.05)) * 100) / 100]
      })
    }"""
    for theme in ('dark', 'light'):
        X.evaluate(f"() => document.documentElement.dataset.theme = '{theme}'"); X.wait_for_timeout(300)
        got = X.evaluate(CONTRAST)
        check(len(got) == 2 and all(r >= 4.5 for _, r in got), f'the marked names read in the {theme} theme, 4.5:1 at least ({got})')
        if theme == 'dark': shot(X, 'ask-card-dark.png')
    X.evaluate("() => delete document.documentElement.dataset.theme"); X.wait_for_timeout(200)
    X.locator(f'[data-command-card] [data-ask-row="{plan}"] input[type=checkbox]').uncheck(); X.wait_for_timeout(300)
    check(marked() == [notes], f'one unticked: only the other marked ({marked()})')
    X.click('[data-command-card] [data-ask-deny]')
    X.wait_for_function("() => !document.querySelector('[data-command-card]')", timeout=10_000); X.wait_for_timeout(300)
    no = json.loads((pathlib.Path(data) / 'said.json').read_text())
    check(no['say'] == 'no' and marked() == [], f'No: told askcat, and the marks gone ({no}, {marked()})')
    X.keyboard.press('Escape'); X.wait_for_timeout(300)
    # (a phone: the cat there too, the box its bubble: the screen's width less 12px each side, above the cat)
    P = browse(viewport={'width': 390, 'height': 780}, is_mobile=True, has_touch=True)
    P.wait_for_selector('[data-command-cat]', state='visible'); P.click('[data-command-cat]'); P.wait_for_selector('[data-command-box] [data-command-field]', state='visible'); P.wait_for_timeout(1200)
    b = P.evaluate("""() => { const r = document.querySelector('[data-command-box]').getBoundingClientRect(), c = document.querySelector('[data-command-cat]').getBoundingClientRect()
      return { left: Math.round(r.left), right: Math.round(innerWidth - r.right), bottom: Math.round(r.bottom), cat: Math.round(c.top),
      dock: !!document.querySelector('[data-command-dock]')?.checkVisibility(), tail: !!document.querySelector('.corecat-command-tail') } }""")
    check(abs(b['left'] - 12) <= 2 and abs(b['right'] - 12) <= 2 and b['bottom'] < b['cat'] and b['dock'] and b['tail'], f'a phone: the cat, and the box its bubble, 12px from each side, above the cat with its tail ({b})')
    shot(P, 'ask-phone.png')
    # (no askcat on the server: no button, no row)
    gone.write_text('')
    Y = browse()
    Y.click(row('Plan.txt')); Y.wait_for_timeout(600)
    Y.locator(row('Plan.txt')).click(button='right'); Y.wait_for_selector('[role=menu]')
    check(Y.locator('[data-command-cat]').count() == 0 and Y.locator('[role=menu] [role=menuitem]', has_text='Ask askcat').count() == 0, 'no askcat on the server: no cat, no menu row')
    browser.close(); p.stop()
finally:
    server.terminate(); server.wait(10)
    hub_srv.shutdown(); web.shutdown()
print('all passed' if not failed else f'{len(failed)} failed', flush=True)
raise SystemExit(1 if failed else 0)
