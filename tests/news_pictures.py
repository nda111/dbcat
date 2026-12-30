"""The pictures of dbcat's "What's new" (apps/web/public/news), made from invented files only: made-up names, accounts and words,
pictures drawn here; nothing real in them, nothing asked outside. 800×500, light, webp. It runs as tests/test_app.py does: a
corecat server on this computer with dbcat's plugin and bibcat and pdfcat stood in for, corecat's test hub, the test build.
uv run python tests/news_pictures.py [1.2.0] (1.0.0's, or 1.2.0's: corecat 1.13's command window about the picked files, a change
askcat asks first with the rows marked, and a file's versions; a made-up askcat on the test server answering as written here)"""
import functools, hashlib, http.server, io, json, os, pathlib, random, re, socket, subprocess, sys, tempfile, threading, time
import httpx
from PIL import Image, ImageDraw, ImageFilter
from playwright.sync_api import sync_playwright

for name in ('DISPLAY', 'WAYLAND_DISPLAY'): os.environ.pop(name, None)
ROOT = pathlib.Path(__file__).resolve().parent.parent; OUT = ROOT / 'apps/web/public/news'; OUT.mkdir(exist_ok=True)
CHROME = pathlib.Path.home() / '.cache/ms-playwright/chromium-1255/chrome-linux64/chrome'
VERSION = sys.argv[1] if len(sys.argv) > 1 else '1.0.0'
assert VERSION in ('1.0.0', '1.2.0'), VERSION
PASSWORD = 'correct horse'
# (names of anything real that must never show: people, papers, places)
REAL = re.compile(r'(?i)airlab|ghyeok|geunhyeok|khu|mask r-cnn|attention is all|resnet|imagenet')


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass


def free():
    with socket.socket() as s:
        s.bind(('127.0.0.1', 0)); return s.getsockname()[1]


def sunbeam(w=1600, h=1000, seed=3):
    """A cat asleep in a sunbeam, drawn here: shapes and light, no photo"""
    rnd = random.Random(seed); im = Image.new('RGB', (w, h)); d = ImageDraw.Draw(im)
    for y in range(h):  # (a warm wall)
        f = y / h; d.line([(0, y), (w, y)], fill=(int(236 - 40 * f), int(214 - 52 * f), int(180 - 60 * f)))
    d.rectangle([0, int(h * .72), w, h], fill=(150, 104, 72))  # (the floor)
    for i in range(0, w, 90): d.line([(i, int(h * .72)), (i - 160, h)], fill=(138, 94, 64), width=3)
    light = Image.new('L', (w, h), 0); g = ImageDraw.Draw(light)  # (the sunbeam through the window, across wall and floor)
    g.polygon([(int(w * .58), 0), (int(w * .86), 0), (int(w * .70), h), (int(w * .22), h)], fill=120)
    im = Image.composite(Image.new('RGB', (w, h), (255, 236, 190)), im, light.filter(ImageFilter.GaussianBlur(40)))
    d = ImageDraw.Draw(im)
    for x0 in (int(w * .62), int(w * .74)):  # (the window's bars, in the light)
        d.rectangle([x0, int(h * .06), x0 + 8, int(h * .5)], fill=(214, 182, 140))
    cx, cy = int(w * .46), int(h * .78)  # (the cat, a loaf)
    shadow = Image.new('L', (w, h), 0); ImageDraw.Draw(shadow).ellipse([cx - 280, cy + 60, cx + 300, cy + 140], fill=110)
    im = Image.composite(Image.new('RGB', (w, h), (92, 62, 44)), im, shadow.filter(ImageFilter.GaussianBlur(24))); d = ImageDraw.Draw(im)
    fur, dark = (226, 140, 70), (178, 98, 44)
    d.ellipse([cx - 260, cy - 150, cx + 220, cy + 110], fill=fur)
    d.ellipse([cx + 120, cy - 210, cx + 330, cy - 10], fill=fur)
    d.polygon([(cx + 140, cy - 170), (cx + 160, cy - 270), (cx + 215, cy - 195)], fill=fur)
    d.polygon([(cx + 245, cy - 195), (cx + 300, cy - 270), (cx + 315, cy - 160)], fill=fur)
    for k in range(5): d.arc([cx - 220 + k * 70, cy - 140, cx - 120 + k * 70, cy + 60], 200, 300, fill=dark, width=12)
    d.arc([cx + 165, cy - 130, cx + 215, cy - 100], 10, 170, fill=(70, 40, 24), width=6)
    d.arc([cx + 240, cy - 130, cx + 290, cy - 100], 10, 170, fill=(70, 40, 24), width=6)
    d.ellipse([cx - 330, cy + 20, cx - 160, cy + 100], fill=fur)  # (the tail, curled round)
    for _ in range(40):  # (dust in the light)
        x, y = rnd.randint(int(w * .3), int(w * .8)), rnd.randint(0, int(h * .7)); r = rnd.randint(2, 5); d.ellipse([x, y, x + r, y + r], fill=(255, 246, 222))
    buf = io.BytesIO(); im.save(buf, 'JPEG', quality=88); return buf.getvalue()


def blob(size, seed):
    return random.Random(seed).randbytes(size)


SERVER, HUB_PORT = free(), free()
SRV, HUB = f'http://127.0.0.1:{SERVER}', f'http://hub.csw.localhost:{HUB_PORT}'
env = {**os.environ, 'PATH': f"{ROOT / '.venv/bin'}:{os.environ['PATH']}"}
hub_out = pathlib.Path(tempfile.mkdtemp(prefix='dbcat-news-hub-'))
subprocess.run(['npm', 'run', 'build:test', '-w', '@dbcat/web'], cwd=ROOT, check=True, stdout=subprocess.DEVNULL, env=env)
subprocess.run(['node', 'node_modules/@corecat/client/test-hub/build.mjs', '--app', 'dbcat', '--out', str(hub_out)], cwd=ROOT, check=True, stdout=subprocess.DEVNULL, env=env)
(hub_out / '_corecat').mkdir(); (hub_out / '_corecat/site.json').write_text('{}')
hub_srv = http.server.ThreadingHTTPServer(('127.0.0.1', HUB_PORT), functools.partial(Quiet, directory=str(hub_out)))
threading.Thread(target=hub_srv.serve_forever, daemon=True).start()
web = http.server.ThreadingHTTPServer(('localhost', 0), functools.partial(Quiet, directory=ROOT / 'apps/web/dist-test'))
threading.Thread(target=web.serve_forever, daemon=True).start()
home = f'http://localhost:{web.server_port}/'
data = tempfile.mkdtemp(prefix='dbcat-news-srv-')
ASKED = 'Which lanes have the most cats?'
TIDY = 'Put these three in Field notes'
SAY = {} if VERSION != '1.2.0' else {
    ASKED: {'text': 'In **Cat census 2026.csv**, every seventh lane counts the most: six cats each, *Lane 6*, *Lane 13*, *Lane 20* and on. '
                    'Your **Reading list.md** has *Sunbeam Naps* on it, if you want to know why they gather there.'},
    TIDY: {'text': 'I’ll move them there:', 'card': {'tool': 'move', 'args': {'paths': ['Cat census 2026.csv', 'Whisker study, draft 3.pdf', 'Reading list.md'], 'to': 'Field notes'}}}}
SERVE = f"""
from corecat import App, config as C
from corecat.server import create_app
import dbcat_server.plugin as dbcat
import uvicorn
import corecat.core as K
K.API_PER_MINUTE = 100_000
# (1.2.0: a pretend askcat, answering each prompt as SAY has it; a card's words dbcat's own)
SAY = {SAY!r}
asked = []
class Pretend:
    def __init__(self, core): self.core = core
    def ready(self, user): return {{'ready': True, 'model': 'Local model'}}
    def start(self, a):
        asked.append({{'prompt': a.prompt, 'lang': a.lang}}); a.lent.close()
        return {{'run': f'r{{len(asked)}}', 'chat': 'c1'}}
    def state(self, user, app, run, after, tafter):
        say = SAY[asked[-1]['prompt']]; k = say.get('card')
        card = k and {{'id': 'k1', 'kind': 'change', 'name': 'dbcat_' + k['tool'], 'app': 'dbcat', 'tool': k['tool'], 'args': k['args'],
                       **self.core.tools.card_view(user, 'dbcat', k['tool'], k['args'], asked[-1]['lang'])}}
        return {{'at': 1, 'done': not card, 'text': say['text'], 'card': card}}
    def stop(self, *a): pass
    def approve(self, *a): pass
    def picture(self, *a): return {{'file': 'p'}}
askcat = []
if SAY:
    askcat = [App(name='askcat', version='1.0.0', provides=['ask'])]
    askcat[0].provide('ask')(lambda core: Pretend(core))
cfg = C.load({data!r}, port={SERVER}, hub_origins={HUB!r})
uvicorn.run(create_app(cfg, apps=[dbcat.app, App(name='bibcat', version='2.0.0'), App(name='pdfcat', version='2.0.0'), *askcat]), host='127.0.0.1', port={SERVER}, log_level='warning')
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
    mina.post('/api/core/setup', json={'username': 'mina', 'password': PASSWORD})
    mina.post('/api/core/login', json={'username': 'mina', 'password': PASSWORD})
    for who in ('jun', 'sora'): mina.post('/api/core/admin/users', json={'username': who, 'password': PASSWORD})
    jun = httpx.Client(base_url=SRV, timeout=60); jun.post('/api/core/login', json={'username': 'jun', 'password': PASSWORD})

    def put(who, app, name, raw, kind, parent=None):
        if isinstance(raw, str): raw = raw.encode()
        h = hashlib.sha256(raw).hexdigest()
        u = who.post(f'/api/{app}/store/uploads', json={'name': name, 'size': len(raw), 'type': kind, 'blocks': [[h, len(raw)]], 'sha256': h, **({'parent': parent} if parent else {})}); u.raise_for_status(); u = u.json()
        if h in u['missing']: who.put(f"/api/{app}/store/uploads/{u['upload']}/blocks/{h}", content=raw, headers={'Content-Type': 'application/octet-stream'}).raise_for_status()
        return who.post(f"/api/{app}/store/uploads/{u['upload']}/done", json={}).json()['id']

    def folder(who, name, parent=None):
        return who.post('/api/dbcat/store/folders', json={'name': name, **({'parent': parent} if parent else {})}).json()['id']

    PDF = lambda n, seed: b'%PDF-1.4 made up\n' + blob(n, seed)
    # (mina's own files)
    notes = folder(mina, 'Field notes'); photos = folder(mina, 'Photos'); talks = folder(mina, 'Talks'); folder(mina, 'Recipes')
    put(mina, 'dbcat', 'Sunbeam nap.jpg', sunbeam(), 'image/jpeg')
    put(mina, 'dbcat', 'Cat census 2026.csv', 'street,cats\n' + '\n'.join(f'Lane {i},{i % 7}' for i in range(900)), 'text/csv')
    put(mina, 'dbcat', 'Reading list.md', '# To read\n\n- Whisker Touch at Scale\n- Sunbeam Naps\n' * 40, 'text/markdown')
    put(mina, 'dbcat', 'Whisker study, draft 3.pdf', PDF(2_400_000, 1), 'application/pdf')
    put(mina, 'dbcat', 'Budget.xlsx', blob(38_000, 2), 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
    put(mina, 'dbcat', 'Purr recording.m4a', blob(3_100_000, 3), 'audio/mp4')
    put(mina, 'dbcat', 'Whisker lengths.csv', 'cat,left,right\n' + '\n'.join(f'c{i},{60 + i % 9},{61 + i % 8}' for i in range(400)), 'text/csv', notes)
    put(mina, 'dbcat', 'Porch, morning.jpg', sunbeam(seed=5), 'image/jpeg', photos)
    put(mina, 'dbcat', 'Whisker talk.pdf', PDF(1_200_000, 4), 'application/pdf', talks)
    # (what the apps keep in their own spaces)
    for i, t in enumerate(['Purr Frequency as a Signal of Contentment', 'Counting Whiskers', 'A Field Guide to Sunbeam Naps', 'Tail Posture Across Breeds', 'Loaf Position and Warmth']):
        put(mina, 'bibcat', f'{t}.pdf', PDF(400_000 + i * 170_000, 10 + i), 'application/pdf')
    put(mina, 'pdfcat', 'Whisker Fatigue.pdf', PDF(900_000, 20), 'application/pdf')
    # (jun shares a folder with mina, to edit)
    trip = folder(jun, 'Lab trip 2026'); put(jun, 'dbcat', 'Whisker cam stills.zip', blob(5_000_000, 30), 'application/zip', trip)
    jun.put(f'/api/dbcat/store/{trip}/shares/mina', json={'role': 'editor'}).raise_for_status()

    p = sync_playwright().start(); browser = p.chromium.launch(executable_path=str(CHROME))
    ctx = browser.new_context(locale='en-US', color_scheme='light', viewport={'width': 1120, 'height': 700})
    ctx.add_init_script(f"if (location.href.startsWith({json.dumps(home)})) localStorage.setItem('dbcat:hub', {json.dumps(HUB)})")
    outside = []
    ctx.route(re.compile(r'^https?://(?!localhost|127\.0\.0\.1|hub\.csw\.localhost).*'), lambda r: (outside.append(r.request.url), r.abort()))
    page = ctx.new_page(); page.on('pageerror', lambda e: print('PAGEERR', e)); page.goto(home)
    page.click('#connect'); page.wait_for_url(lambda u: u.startswith(f'{HUB}/connect/')); page.wait_for_load_state('load')
    page.fill('#server', SRV); page.click('button'); page.wait_for_url(lambda u: u.startswith(SRV), timeout=15_000)
    page.wait_for_selector('#username', state='visible'); page.fill('#username', 'mina'); page.fill('#password', PASSWORD); page.keyboard.press('Enter')
    page.wait_for_url(lambda u: u.startswith(f'{SRV}/connect?')); page.wait_for_selector('#go', state='visible'); page.click('#go')
    page.wait_for_url(lambda u: u.startswith(home), timeout=15_000)
    page.wait_for_selector('#list [data-place=here] [data-item][data-name="Field notes"]')
    row = lambda name: page.locator(f'#list [data-place=here] [data-item][data-name="{name}"]')

    def picture(el, name, pad=60):
        """The element and a margin round it, widened to 16:10, at 800×500"""
        page.mouse.move(2, 2); page.wait_for_timeout(1200)
        text = page.locator('body').inner_text(); assert not REAL.search(text), REAL.search(text)
        b = page.locator(el).bounding_box(); vw, vh = page.viewport_size['width'], page.viewport_size['height']
        w = max(b['width'] + 2 * pad, (b['height'] + 2 * pad) * 1.6); h = w / 1.6
        if w > vw: w, h = vw, vw / 1.6
        x = min(max(0, b['x'] + b['width'] / 2 - w / 2), vw - w); y = min(max(0, b['y'] + b['height'] / 2 - h / 2), vh - h)
        im = Image.open(io.BytesIO(page.screenshot(clip={'x': x, 'y': y, 'width': w, 'height': h}))).convert('RGB').resize((800, 500), Image.LANCZOS); q = 86
        while True:
            buf = io.BytesIO(); im.save(buf, 'WEBP', quality=q, method=6)
            if buf.tell() < 150_000 or q < 40: break
            q -= 8
        (OUT / f'{VERSION}-{name}.webp').write_bytes(buf.getvalue()); print(f'{VERSION}-{name}.webp', buf.tell(), flush=True)

    def ask(names, prompt, send=True):
        """corecat 1.13's command window (Ctrl+K) about these picked, the prompt typed (and sent)"""
        page.keyboard.press('Escape'); page.wait_for_timeout(300)
        row(names[0]).click()
        for n in names[1:]: row(n).click(modifiers=['Control'])
        page.keyboard.press('Control+k'); page.wait_for_selector('[data-command-box] [data-command-field]', state='visible'); page.mouse.move(2, 2)
        page.fill('[data-command-field]', ''); page.keyboard.type(prompt, delay=15)
        if send: page.keyboard.press('Enter')

    def again(who, nid, name, raw, kind):
        """A newer version of a file (its earlier one kept)"""
        h = hashlib.sha256(raw).hexdigest()
        u = who.post('/api/dbcat/store/uploads', json={'name': name, 'size': len(raw), 'type': kind, 'blocks': [[h, len(raw)]], 'sha256': h, 'replace': nid}); u.raise_for_status(); u = u.json()
        if h in u['missing']: who.put(f"/api/dbcat/store/uploads/{u['upload']}/blocks/{h}", content=raw, headers={'Content-Type': 'application/octet-stream'}).raise_for_status()
        who.post(f"/api/dbcat/store/uploads/{u['upload']}/done", json={}).raise_for_status()

    def still(name):
        page.mouse.move(2, 2); page.wait_for_timeout(900)
        text = page.locator('body').inner_text(); assert not REAL.search(text), REAL.search(text)
        im = Image.open(io.BytesIO(page.screenshot())).convert('RGB').resize((800, 500), Image.LANCZOS); q = 86
        while True:
            buf = io.BytesIO(); im.save(buf, 'WEBP', quality=q, method=6)
            if buf.tell() < 150_000 or q < 40: break
            q -= 8
        (OUT / f'{VERSION}-{name}.webp').write_bytes(buf.getvalue()); print(f'{VERSION}-{name}.webp', buf.tell(), flush=True)

    if VERSION == '1.2.0':
        page.add_style_tag(content='[data-sonner-toaster] { display: none !important }')
        page.wait_for_selector('[data-command-cat]', state='visible')
        # 1: the command window about the picked files: what it's about, and what to ask
        ask(['Cat census 2026.csv', 'Reading list.md'], ASKED, send=False); page.wait_for_selector('[data-command-suggestion]'); still('ask')
        # 2: a change askcat asks for first: one card for the three, each ticked, the rows marked in the list
        ask(['Cat census 2026.csv', 'Whisker study, draft 3.pdf', 'Reading list.md'], TIDY)
        page.wait_for_selector('[data-command-card] [data-ask-row]', timeout=15_000); page.wait_for_selector('[data-row][data-ask-mark]')
        assert page.locator('[data-row][data-ask-mark]').count() == 3; still('tools')
        page.click('[data-command-card] [data-ask-deny]'); page.wait_for_selector('[data-command-card]', state='detached')
        page.keyboard.press('Escape'); page.wait_for_timeout(400); page.keyboard.press('Escape')
        # 3: a file's versions, each deleted from there, or all the earlier ones
        study = [n for n in mina.get('/api/dbcat/store').json()['nodes'] if n['name'] == 'Whisker study, draft 3.pdf'][0]['id']
        for k in (5, 6): again(mina, study, 'Whisker study, draft 3.pdf', PDF(2_400_000 + k * 9_000, k), 'application/pdf')
        page.click('#refresh'); page.wait_for_timeout(900); page.keyboard.press('Escape')
        row('Whisker study, draft 3.pdf').click(); page.keyboard.press('v'); page.wait_for_selector('#dialog-versions [data-versions-delete]')
        page.wait_for_timeout(600); picture('#dialog-versions', 'versions', pad=40)
        assert not outside, outside
        print('nothing asked outside', flush=True)
        browser.close(); p.stop(); sys.exit()
    # 1: My files
    row('Whisker study, draft 3.pdf').click(); still('files')
    # 2: a quick look
    row('Sunbeam nap.jpg').click(); page.keyboard.press('Space'); page.wait_for_selector('#quick-look img'); page.wait_for_timeout(800); still('look')
    page.keyboard.press('Escape'); page.wait_for_selector('#quick-look', state='detached')
    # 3: every app's files: bibcat's space
    page.click('#nav-apps-bibcat'); page.wait_for_selector('#list [data-place=here] [data-item][data-name="Counting Whiskers.pdf"]'); still('apps')
    # 4: shared: a folder of mine with jun
    page.click('#nav-files'); page.wait_for_selector('#list [data-place=here] [data-item][data-name="Talks"]')
    row('Talks').click(button='right'); page.get_by_role('menuitem', name='Share', exact=True).click(); page.get_by_role('menuitem', name='Share with accounts…').click(); page.wait_for_selector('#node-share-user')
    page.fill('#node-share-user', 'jun'); page.click('#node-share-go'); page.wait_for_selector('#node-share-list [data-username=jun]'); page.wait_for_timeout(500); still('share')
    page.keyboard.press('Escape'); page.wait_for_selector('#node-share', state='detached')
    # 5: a search through all of it
    page.keyboard.press('Control+f'); page.wait_for_timeout(500); page.keyboard.type('whisk', delay=40)
    page.wait_for_selector('#list [data-place=here] [data-item][data-name="Whisker cam stills.zip"]'); page.wait_for_selector('#list [data-place=here] [data-item][data-name="Counting Whiskers.pdf"]'); still('search')
    assert not outside, outside
    print('nothing asked outside', flush=True)
    browser.close(); p.stop()
finally:
    server.terminate(); server.wait(10)
