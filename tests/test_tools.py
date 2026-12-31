"""dbcat's tools for askcat (apps/plugin/dbcat_server/tools.py), called as askcat calls them (corecat's core.tools), in a CSW Studio
server: places named as dbcat shows them, or by id; a text read as text, a PDF given as a file, a locked one never; a text written
(new, then a new version), and things to the trash, never AppData nor a place at the top nor someone else's; what the person is shown
before a change. No browser. Run: uv run python tests/test_tools.py"""
import hashlib, os, tempfile
for flag in ('CORECAT_NO_UPDATES', 'CORECAT_NO_DIALOG', 'CORECAT_NO_TAILSCALE', 'CORECAT_NO_MDNS'): os.environ.setdefault(flag, '1')
from fastapi.testclient import TestClient
from corecat import ToolError, config as C
from corecat.storage.store import Who
from corecat.server import create_app
import dbcat_server.plugin as plugin

PASSWORD = 'correct horse'
failed = []


def check(cond, msg):
    print(('PASS ' if cond else 'FAIL ') + msg, flush=True)
    if not cond:
        failed.append(msg)


c = TestClient(create_app(C.load(tempfile.mkdtemp())), follow_redirects=False, client=('127.0.0.1', 50000))
c.post('/api/core/setup', json={'username': 'boss', 'password': PASSWORD}).raise_for_status()
c.post('/api/core/admin/users', json={'username': 'ann', 'password': PASSWORD}).raise_for_status()
ann = TestClient(c.app, follow_redirects=False, client=('127.0.0.1', 50001)); ann.post('/api/core/login', json={'username': 'ann', 'password': PASSWORD}).raise_for_status()
core = plugin.app.core; store = core.store
boss = core.db.one("select * from users where username = 'boss'")
WHO = Who(boss, 'dbcat', True)  # (as dbcat's own page: to look at what the tools did)


def put(who, name, raw, parent=None, locked=False, type_='text/plain'):
    h = hashlib.sha256(raw).hexdigest()
    up = who.post('/api/dbcat/store/uploads', json={'name': name, 'size': len(raw), 'type': type_, 'blocks': [[h, len(raw)]], 'locked': locked,
                                                     **({} if locked else {'sha256': h}), **({'parent': parent} if parent else {})}).json()
    if h in up['missing']:
        who.put(f"/api/dbcat/store/uploads/{up['upload']}/blocks/{h}", content=raw, headers={'Content-Type': 'application/octet-stream'}).raise_for_status()
    return who.post(f"/api/dbcat/store/uploads/{up['upload']}/done", json={}).json()['id']


def folder(who, name, parent=None):
    return who.post('/api/dbcat/store/folders', json={'name': name, **({'parent': parent} if parent else {})}).json()['id']


def call(name, args=None, user=boss, lang='en'):
    with core.tools.call(user, 'dbcat', name, args or {}, by='askcat', lang=lang) as r:
        return r.text, r.data, [(f.node, f.name, f.type) for f in r.files], [r.open(f).read() for f in r.files]


def fails(name, args, user=boss):
    try:
        call(name, args, user)
    except ToolError as e:
        return e.code, e.message
    return None


# (the account's things: a folder with a text, a PDF and a locked file; an app's space; a folder another account shares)
papers = folder(c, 'Papers'); note = put(c, 'notes.txt', 'first line\nsecond line\n'.encode(), papers)
pdf = put(c, 'paper.pdf', b'%PDF-1.4 a paper\n', papers, type_='application/pdf'); secret = put(c, 'secret.txt', b'CCBLK001 sealed', papers, locked=True)
store.ingest(boss['id'], 'bibcat', b'%PDF-1.4 kept by bibcat\n', 'kept.pdf', type='application/pdf', folder=('PDFs',))
trip = folder(ann, 'Trip'); put(ann, 'plan.txt', b'day one: the sea', trip); ann.put(f'/api/dbcat/store/{trip}/shares/boss', json={'role': 'viewer'}).raise_for_status()
appdata = store.appdata(boss['id'])['id']

# ---------- the tools, as askcat lists them ----------
specs = {s.name: s for s in core.tools.list(boss, apps=['dbcat'])}
KINDS = {'list': 'read', 'tree': 'read', 'search': 'read', 'info': 'read', 'versions': 'read', 'read_file': 'read', 'read_files': 'read',
         'write_text': 'change', 'edit_text': 'change', 'make_folder': 'change', 'move': 'change', 'copy': 'change', 'trash': 'change',
         'restore': 'change', 'upload_url': 'change', 'favourite': 'light', 'unshare': 'change', 'restore_version': 'change', 'share': 'lasting', 'make_link': 'lasting', 'end_link': 'lasting',
         'delete_versions': 'lasting', 'delete_for_good': 'lasting', 'undo': 'change'}
import re, inspect, dbcat_server.tools as T
check(all(re.search(r'\([^()]*[가-힣][^()]*\)$', s.what) for k, s in specs.items() if k != 'undo'), "each tool's what ends with Korean words, for askcat's picking by meaning")
said = [l for l in inspect.getsource(T).splitlines() if 'dbcat_' in l and not re.search(r"description|@tool\(|^\s*#|^\S|dbcat_undo, corecat", l)]
check(not said, f'no tool names in what the tools answer ({said})')
check({k for k, s in specs.items() if s.public()['step']} == {k for k, v in KINDS.items() if v in ('change', 'light')} - {'undo'}, 'the change and light tools say they record a step to undo')
check({k: s.kind for k, s in specs.items()} == KINDS, f'the tools, each of its kind ({ {k: s.kind for k, s in specs.items()} })')
check(all(specs[k].card_of for k, v in KINDS.items() if v != 'read'), 'each that changes something has its card')
check(specs['list'].full == 'dbcat_list' and specs['write_text'].hints.get('readOnlyHint') is False and specs['read_file'].hints.get('readOnlyHint') is True, 'their names and hints, as models and outside clients get them')

# ---------- list ----------
_, top, _, _ = call('list')
check([x['name'] for x in top['items']] == ['My files', 'bibcat’s files', 'Shared with me', 'Trash', 'Favourites', 'Recent'], f"nothing given: the places at the top ({[x['name'] for x in top['items']]})")
ko_top = call('list', {}, lang='ko')[1]
check([x['name'] for x in ko_top['items']] == ['내 파일', 'bibcat의 파일', '공유받은 항목', '휴지통', '즐겨찾기', '최근 항목'] and call('list', {'path': '즐겨찾기'}, lang='ko')[1] is not None,
      f"asked in Korean: the places at the top by their Korean names, each taken back as a path ({[x['name'] for x in ko_top['items']]})")
_, got, _, _ = call('list', {'path': 'My files/Papers'})
check(got['path'] == 'My files/Papers' and [(x['name'], x['kind']) for x in got['items']] == [('notes.txt', 'file'), ('paper.pdf', 'file'), ('secret.txt', 'file')]
      and next(x for x in got['items'] if x['name'] == 'secret.txt').get('locked') and all('changed' in x and 'size' in x for x in got['items']), f'a folder by its path: names, kinds, sizes, dates, the locked one marked ({got})')
check(call('list', {'path': '/내 파일/papers/'})[1]['id'] == papers and call('list', {'id': papers})[1]['path'] == 'My files/Papers', 'the same by its Korean name, any case, slashes about it; and by its id')
check(call('list', {'path': "bibcat's files/PDFs"})[1]['items'][0]['name'] == 'kept.pdf', "an app's files, the apostrophe either way")
_, sh, _, _ = call('list', {'path': 'Shared with me'})
check([(x['name'], x['from'], x['may']) for x in sh['items']] == [('Trip', 'ann', 'look')], f"Shared with me: each with whose it is ({sh['items']})")
check(fails('list', {'path': 'My files/Nope'})[0] == 'not-found' and fails('list', {'path': 'My files/Papers/notes.txt'})[0] == 'bad-args', 'not there: not-found; a file: bad-args, saying to read it')
check(fails('list', {'path': 'My files'}, user=core.db.one("select * from users where username = 'ann'")) is None and fails('list', {'id': papers}, user=core.db.one("select * from users where username = 'ann'"))[0] == 'not-found',
      "another account: its own My files; boss's folder by id isn't there for it")

# ---------- read_file ----------
text, _, files, _ = call('read_file', {'path': 'My files/Papers/notes.txt'})
check(text.endswith('first line\nsecond line\n') and 'My files/Papers/notes.txt' in text and not files, 'a text file: its text, with where it is')
text, _, files, raw = call('read_file', {'id': pdf})
check(files == [(pdf, 'paper.pdf', 'application/pdf')] and raw == [b'%PDF-1.4 a paper\n'], f'a PDF: given as the file, for askcat to read ({files})')
check(fails('read_file', {'id': secret}) == ('locked', "It is locked with the person's vault: they can open it in dbcat."), 'locked with the vault: never read')
check(fails('read_file', {'path': 'My files/Papers'})[0] == 'bad-args' and fails('read_file', {})[0] == 'bad-args', 'a folder, or nothing named: bad-args')
check('day one: the sea' in call('read_file', {'path': 'Shared with me/Trip/plan.txt'})[0], 'a file shared with the person: read')

# ---------- write_text ----------
card = core.tools.card(boss, 'dbcat', 'write_text', {'path': 'My files/Papers/todo.md', 'text': '- read the paper'}, 'en')
check(card.startswith('A new file: My files/Papers/todo.md') and card.endswith('- read the paper'), f'the card of a new file: its path and the text ({card!r})')
_, w, _, _ = call('write_text', {'path': 'My files/Papers/todo.md', 'text': '- read the paper'})
n = store.node(w['id'])
check(w['written'] == 'My files/Papers/todo.md' and n['parent'] == papers and b''.join(store.read(store.object_of(WHO, w['id']))) == b'- read the paper'
      and store.info(n)['type'] == 'text/markdown', f'written: a new file, in its folder, as given ({w})')
card = core.tools.card(boss, 'dbcat', 'write_text', {'id': note, 'text': 'changed'}, 'ko')
check(card.startswith('내 파일/Papers/notes.txt의 새 버전') and card.endswith('changed'), f'the card of a new version, in Korean ({card!r})')
_, w, _, _ = call('write_text', {'path': 'My files/Papers/notes.txt', 'text': 'changed'})
check(w['id'] == note and len(store.versions(WHO, note)) == 1 and b''.join(store.read(store.object_of(WHO, note))) == b'changed', 'a file there: a new version, the earlier one kept (undone in dbcat)')
check(fails('write_text', {'id': secret, 'text': 'x'})[0] == 'locked' and fails('write_text', {'id': pdf, 'text': 'x'})[0] == 'bad-args', 'never a locked file, nor one not a text')
check(fails('write_text', {'path': 'Shared with me/Trip/more.txt', 'text': 'x'})[0] == 'not-allowed' and fails('write_text', {'path': 'My files/Nope/a.txt', 'text': 'x'})[0] == 'not-found',
      'not in a folder only shared to look at; not in a folder not there')
got = fails('write_text', {'path': 'My files/Papers', 'text': 'x'})
check(got[0] == 'bad-args' and '"My files/Papers/notes.txt"' in got[1] and 'never a folder' in specs['write_text'].what
      and 'plus the new name' in specs['write_text'].params['path']['description'], "a folder's path: the model is told to add the file's name, there and in the tool")
check(fails('write_text', {'path': 'My files/big.txt', 'text': 'x' * (200 * 1024 + 1)})[0] == 'too-big', 'not more than 200 KB')

# ---------- trash ----------
card = core.tools.card(boss, 'dbcat', 'trash', {'path': 'My files/Papers'}, 'en')
check(card.startswith('Move to the trash: My files/Papers (with the 4 things in it).') and 'restored in dbcat' in card, f'the card: the path, what is in it, how long it is kept ({card!r})')
_, t, _, _ = call('trash', {'path': 'My files/Papers/todo.md'})
check(t['trashed'] == 'My files/Papers/todo.md' and store.node(t['id'])['trashed'] and t['kept_days'] == 30, f'to the trash, kept 30 days ({t})')
check(fails('read_file', {'path': 'My files/Papers/todo.md'})[0] == 'not-found', 'what is in the trash is no longer found')
check([fails('trash', a)[0] for a in ({'path': 'My files'}, {'id': appdata}, {'path': 'Shared with me/Trip/plan.txt'})] == ['not-allowed'] * 3,
      "never a place at the top, AppData, nor someone else's")

# ---------- tree, search, info, versions ----------
text, _, _, _ = call('tree', {'path': 'My files'})
check(text.startswith('My files/\n') and '  Papers/\n' in text and '    notes.txt  (7 bytes)' in text and 'secret.txt  (15 bytes, locked)' in text and 'todo.md' not in text,
      f'a tree: indented, sizes, the locked one marked, not what is in the trash ({text!r})')
check(call('tree', {'path': 'My files', 'depth': 1})[0].count('\n') == 2, 'depth 1: only the folders there (Papers, AppData)')
_, f, _, _ = call('search', {'words': 'PAPER'})
check([x['path'] for x in f['found']] == ['My files/Papers', 'My files/Papers/paper.pdf'] and f['total'] == 2, f'by words of a name, any case ({f})')
_, f, _, _ = call('search', {'text': 'the SEA'})
check([(x['path'], x['lines']) for x in f['found']] == [('Shared with me/Trip/plan.txt', [{'line': 1, 'text': 'day one: the sea'}])], f'by text in files, shared ones too, with the line ({f})')
check(call('search', {'text': 'sealed'})[1]['total'] == 0 and call('search', {'words': 'kept', 'path': 'My files'})[1]['total'] == 0
      and call('search', {'words': 'kept'})[1]['found'][0]['path'] == 'bibcat’s files/PDFs/kept.pdf', 'never in a locked file; under a folder only there; everywhere, the apps’ files too')
_, i, _, _ = call('info', {'path': 'My files/Papers/notes.txt'})
check(i['versions'] == 2 and i['size'] == 7 and i['shared_with'] == [] and i['links'] == [] and i['version'] == store.node(note)['object'], f'info of a file: versions, size, shares, links ({i})')
_, i, _, _ = call('info', {'path': 'Shared with me/Trip'})
check(i['shared_by'] == {'from': 'ann', 'may': 'look'} and i['things_in_it'] == 1, f'info of a folder shared with the person: whose, what they may ({i})')
check('appdata' in call('info', {'id': appdata})[1], 'AppData said to be where the apps keep their files')
_, v, _, _ = call('versions', {'id': note})
check(len(v['earlier']) == 1 and v['earlier'][0]['size'] == 23 and v['now']['size'] == 7, f'versions: now and the earlier one ({v})')

# ---------- read with a range, and several ----------
long = folder(c, 'Long'); big = put(c, 'log.txt', ''.join(f'line {i}\n' for i in range(1, 5001)).encode(), long)
text, _, _, _ = call('read_file', {'id': big, 'offset': 10, 'limit': 3})
check(text.endswith(':\n\nline 10\nline 11\nline 12\n') and 'lines 10–12 of 5000' in text and 'more from offset 13' in text, f'a range of lines, and where the next start ({text[:90]!r})')
text, _, _, _ = call('read_file', {'id': big})
check('lines 1–' in text and len(text) < 21000 and 'more from offset' in text, 'a long text: as many lines as fit, and where to go on')
text, _, files, _ = call('read_files', {'paths': ['My files/Papers/notes.txt', pdf, 'My files/Nope.txt']})
check('changed' in text and 'My files/Nope.txt: ' in text and files == [(pdf, 'paper.pdf', 'application/pdf')], f'several at once: a text, a PDF as a file, one not there said ({text!r})')
check(fails('read_files', {'paths': ['x'] * 11})[0] == 'too-big', 'not more than 10')

# ---------- edit_text ----------
put(c, 'draft.md', b'# Title\n\nOne fish.\nTwo fish.\n', papers)
card = core.tools.card(boss, 'dbcat', 'edit_text', {'path': 'My files/Papers/draft.md', 'old': 'One fish.', 'new': 'Red fish.'}, 'en')
check(card == 'Change My files/Papers/draft.md (a new version; the earlier one stays in dbcat)\n\nNow:\nOne fish.\n\nAfter:\nRed fish.', f'the card: before and after ({card!r})')
check(fails('edit_text', {'path': 'My files/Papers/draft.md', 'old': 'fish', 'new': 'cat'})[1].startswith('The old text is in the file 2 times')
      and fails('edit_text', {'path': 'My files/Papers/draft.md', 'old': 'one fish.', 'new': 'x'})[1].startswith('The old text is not in the file'),
      'found twice, or not exactly: nothing done, and said what to do')
check(fails('edit_text', {'path': 'My files/Papers/draft.md', 'old': 'One fish.', 'new': 'x', 'version': 'old-one'})[0] == 'busy', 'changed since the version read: busy')
_, e, _, _ = call('edit_text', {'path': 'My files/Papers/draft.md', 'old': 'One fish.', 'new': 'Red fish.', 'version': call('info', {'path': 'My files/Papers/draft.md'})[1]['version']})
check(b''.join(store.read(store.object_of(WHO, e['id']))) == b'# Title\n\nRed fish.\nTwo fish.\n' and len(store.versions(WHO, e['id'])) == 1, f'edited: once, a new version, the earlier kept ({e})')
check(fails('edit_text', {'id': secret, 'old': 'a', 'new': 'b'})[0] == 'locked' and fails('edit_text', {'path': 'Shared with me/Trip/plan.txt', 'old': 'sea', 'new': 'lake'})[0] == 'not-allowed',
      'never a locked file, nor one only shared to look at')

# ---------- make_folder, move, copy ----------
check(core.tools.card(boss, 'dbcat', 'make_folder', {'path': 'My files/Projects/2027'}, 'ko') == '새 폴더: 내 파일/Projects/2027 (위 폴더 1개도 함께)', 'the card of a folder and the one above it, in Korean')
_, m, _, _ = call('make_folder', {'path': 'My files/Projects/2027'})
check(m['made'] == 'My files/Projects/2027' and m['folders_made'] == 2 and call('make_folder', {'path': 'my files/projects'})[1].get('already') == 'My files/Projects', f'made, with the one above; one there is said ({m})')
check(fails('make_folder', {'path': 'Shared with me/Trip/x'})[0] == 'not-allowed', 'not in a folder only shared to look at')
check(core.tools.card(boss, 'dbcat', 'move', {'path': 'My files/Papers/draft.md', 'to': 'My files/Projects/2027', 'name': 'plan.md'}, 'en') == 'Move: My files/Papers/draft.md → My files/Projects/2027/plan.md', 'the card of a move')
_, m, _, _ = call('move', {'path': 'My files/Papers/draft.md', 'to': 'My files/Projects/2027', 'name': 'plan.md'})
check(m['now'] == 'My files/Projects/2027/plan.md' and m['id'] == e['id'], f'moved and renamed ({m})')
check(call('move', {'id': e['id'], 'name': 'Plan.md'})[1]['now'] == 'My files/Projects/2027/Plan.md', 'renamed only')
same = {'id': e['id'], 'to': 'My files/Projects/2027', 'name': 'plan.md'}
check(core.tools.card(boss, 'dbcat', 'move', same, 'ko') == '이름 바꾸기: 내 파일/Projects/2027/Plan.md → plan.md', "into the folder it's in, named anew: the card says a rename")
_, m, _, _ = call('move', same, lang='ko')
check(m['now'] == '내 파일/Projects/2027/plan.md' and m['moved'] == '내 파일/Projects/2027/Plan.md', f"asked in Korean: the places it gives named as dbcat shows them in Korean ({m})")
try:
    core.tools.card(boss, 'dbcat', 'make_folder', {'path': '내 파일/Projects'}, 'ko'); there = None
except ToolError as x:
    there = x
check(there and there.code == 'bad-args' and 'there already' in there.message, f'a folder already there: no card, the model told ({there!r})')
check([fails('move', a)[0] for a in ({'id': appdata, 'to': 'My files/Projects'}, {'path': 'My files', 'name': 'x'}, {'path': 'Shared with me/Trip/plan.txt', 'to': 'My files'},
                                     {'path': 'My files/Projects', 'to': 'My files/Projects/2027'})] == ['not-allowed', 'not-allowed', 'not-allowed', 'bad-args'],
      'never AppData nor a place at the top; not out of a share; not into itself')
call('make_folder', {'path': 'My files/Names/Inbox'}); census = put(c, 'census.pdf', b'%PDF-1.4 cats\n', type_='application/pdf')  # (a model that knows only a name, an attached file's, gives it as the id or path)
_, m, _, _ = call('move', {'id': 'census.pdf', 'to': 'Inbox'})
check(m['now'] == 'My files/Names/Inbox/census.pdf' and m['id'] == census, f'a name given as the id, and a folder by its name: the one so named ({m})')
check(call('move', {'path': 'Census.pdf', 'to': 'My files'})[1]['now'] == 'My files/census.pdf', 'a name given as the path')
check(call('move', {'id': 'census.pdf', 'path': 'My files/Names', 'to': 'My files/Names/Inbox'})[1]['now'] == 'My files/Names/Inbox/census.pdf', 'the id a name, the path another place: the name is it')
put(c, 'census.pdf', b'%PDF-1.4 more cats\n', type_='application/pdf')
got = fails('move', {'id': 'census.pdf', 'to': 'My files'})
check(got[0] == 'not-found' and '"My files/census.pdf"' in got[1] and '"My files/Names/Inbox/census.pdf"' in got[1], f'two so named: the paths to pick from ({got})')
try:
    core.tools.card(boss, 'dbcat', 'move', {'id': 'nothing.pdf', 'to': 'My files'}, 'ko'); refused = None
except ToolError as e:
    refused = e
check(refused is not None and refused.code == 'not-found', 'a change that can not be done: refused before any card (the model is told; the person is asked nothing)')
check(fails('move', {'path': 'My files/census.pdf', 'to': 'My files/Nope'})[0] == 'not-found', 'not into a folder not there')
_, w, _, _ = call('write_text', {'filename': 'My files/Names/alias.md', 'content': 'as gemma says it'})
card = core.tools.card(boss, 'dbcat', 'write_text', {'filename': 'top.md', 'content': 'hi'}, 'en')
check(w['written'] == 'My files/Names/alias.md' and b''.join(store.read(store.object_of(WHO, w['id']))) == b'as gemma says it'
      and card.startswith('A new file: My files/top.md') and fails('write_text', {'path': 'My files/x.md'})[0] == 'bad-args', f'write_text takes filename and content too ({card!r})')
_, cp, _, _ = call('copy', {'path': 'Shared with me/Trip/plan.txt', 'to': 'My files/Projects'})
check(cp['copy'] == 'My files/Projects/plan.txt' and store.node(cp['id'])['account'] == boss['id'], f'a shared file copied into the person’s own ({cp})')
check(call('copy', {'id': cp['id']})[1]['copy'] == 'My files/Projects/plan (2).txt' and call('copy', {'id': cp['id'], 'name': 'other.txt'})[1]['copy'] == 'My files/Projects/other.txt',
      'into its own folder: "(2)"; or named')
check(fails('copy', {'path': 'My files/Papers'})[0] == 'bad-args', 'a folder: not copied here')

# ---------- restore, restore_version ----------
_, l, _, _ = call('list', {'path': 'Trash'})
check([(x['name'], x['was_in']) for x in l['items']] == [('todo.md', 'My files/Papers')], f'the trash listed, with where each was ({l})')
check(core.tools.card(boss, 'dbcat', 'restore', {'path': 'Trash/todo.md'}, 'en') == 'Bring back from the trash: My files/Papers/todo.md', 'the card of a restore')
check(call('restore', {'path': 'trash/TODO.md'})[1]['restored'] == 'My files/Papers/todo.md' and not store.node(t['id'])['trashed'], 'back from the trash, to where it was')
check(fails('restore', {'path': 'My files/Papers/notes.txt'})[0] == 'bad-args', 'one not in the trash: said')
v1 = store.versions(WHO, note)[0]
check('again. The version it has now stays' in core.tools.card(boss, 'dbcat', 'restore_version', {'id': note, 'version': v1['object']}, 'en'), 'the card of an earlier version back')
call('restore_version', {'id': note, 'version': v1['object']})
check(b''.join(store.read(store.object_of(WHO, note))).startswith(b'first line') and len(store.versions(WHO, note)) == 1, 'the earlier version is the file again; the other kept')
check(fails('restore_version', {'id': note, 'version': 'nope'})[0] == 'not-found', 'no such version')

# ---------- share, make_link, delete_for_good (lasting) ----------
ann_user = core.db.one("select * from users where username = 'ann'")
card = core.tools.card(boss, 'dbcat', 'share', {'path': 'My files/Projects', 'with': 'ann', 'may': 'look'}, 'en')
check(card.startswith('Share My files/Projects (with the 5 things in it) with ann, to look at.'),
      f'the card of a share: what, with whom, to do what ({card!r})')
_, sh, _, _ = call('share', {'path': 'My files/Projects', 'with': 'ann', 'may': 'look'})
check(sh['everyone'] == [{'with': 'ann', 'may': 'look'}] and [x['name'] for x in store.shared_with(Who(ann_user, 'dbcat', True))] == ['Projects'], f'shared: ann sees it ({sh})')
check(fails('share', {'path': 'My files/Projects', 'with': 'nobody', 'may': 'look'})[0] == 'not-found' and fails('share', {'path': 'Shared with me/Trip', 'with': 'ann', 'may': 'look'})[0] == 'not-allowed',
      'no such account; never what is shared with the person')
check(', until ' in core.tools.card(boss, 'dbcat', 'make_link', {'id': note, 'password': 'open sesame', 'days': 7}, 'en'), 'the card of a link: anyone, its password, its end')
_, ln, _, _ = call('make_link', {'id': note, 'password': 'open sesame', 'days': 7})
token = ln['link'].partition('#')[2]
check(ln['link'].startswith('/link#') and ln['password'] and len(store.links(WHO, note)) == 1 and store.opened(token, 'open sesame')['id'] == note, f'a link that opens it, with its password ({ln})')
was_url = core.server_url; core.server_url = lambda: 'https://files.example/'  # (the server's own address, as corecat 1.11 gives it, said)
_, ln2, _, _ = call('make_link', {'path': 'My files/Projects'})
core.server_url = was_url  # (this test server's: none, so the link's only its path below)
check(ln2['link'].startswith('https://files.example/link#') and 'say' not in ln2 and ln2['ends'] == 'never', f"the server's address known: a whole link ({ln2})")
check(fails('make_link', {'id': secret})[0] == 'locked' and fails('make_link', {'id': note, 'password': 'abc'})[0] == 'bad-args', 'none to a locked file; a password of 4 at least')
call('trash', {'path': 'My files/Long'})
check(core.tools.card(boss, 'dbcat', 'delete_for_good', {'path': 'Trash/Long'}, 'ko') == '영구 삭제: 내 파일/Long (안에 1개 포함). 되돌릴 수 없습니다.', 'the card of deleting for good, in Korean')
check(fails('delete_for_good', {'path': 'My files/Papers/notes.txt'})[0] == 'bad-args', 'only what is in the trash')
call('delete_for_good', {'path': 'Trash/Long'})
check(core.db.one('select 1 from store_nodes where id = ?', long) is None and core.db.one('select 1 from store_nodes where id = ?', big) is None, 'deleted for good, with what was in it')

# ---------- one step each change, undone and redone (corecat 1.12) ----------
def stepped(name, args, user=boss):
    with core.tools.call(user, 'dbcat', name, args, by='askcat', lang='en') as r:
        return r.data, (r.undo.id if r.undo and r.undo.changes else None)


def back(sid, direction='undo', user=boss):
    return core.steps.apply(user, 'dbcat', sid, direction)


def where(nid):
    n = store.node(nid); return (n['parent'], n['name'], store.in_trash(n))


body = lambda nid: b''.join(store.read(store.object_of(WHO, nid)))
work = folder(c, 'Steps'); draft = put(c, 'draft.txt', b'one\n', work)
w, sid = stepped('write_text', {'path': 'My files/Steps/draft.txt', 'text': 'two\n'})
check(sid and core.steps.get(boss, 'dbcat', sid)['label'] == {'en': 'Write draft.txt', 'ko': 'draft.txt 쓰기'}, f'a write: one step, named in both languages ({sid})')
u = back(sid); check(u['done'] == 1 and body(draft) == b'one\n', f'undone: its text as it was ({u})')
r = back(sid, 'redo'); check(r['done'] == 1 and body(draft) == b'two\n', 'redone: the new text again')
check(fails('undo', {'step': 'nope'}) is not None, 'dbcat_undo: no such step, said')
back(sid); stepped('write_text', {'path': 'My files/Steps/draft.txt', 'text': 'mine now\n'})
r = back(sid, 'redo'); check(r['done'] == 0 and r['skipped'][0]['why'] == 'it was changed since' and body(draft) == b'mine now\n', f'changed since: left as it is, and said ({r})')
_, sid = stepped('write_text', {'path': 'My files/Steps/new.md', 'text': '# new\n'})
new = store.node(core.db.one("select id from store_nodes where name = 'new.md'")['id'])['id']
back(sid); check(where(new)[2], 'a new file, undone: in the trash'); back(sid, 'redo'); check(where(new) == (work, 'new.md', False), 'and redone: back where it was')
_, sid = stepped('edit_text', {'id': draft, 'old': 'mine', 'new': 'ours'})
back(sid); check(body(draft) == b'mine now\n', 'an edit, undone')
_, sid = stepped('make_folder', {'path': 'My files/Steps/A/B'})
a_ = core.db.one("select id from store_nodes where name = 'A' and parent = ?", work)['id']; b_ = core.db.one("select id from store_nodes where name = 'B'")['id']
u = back(sid); check(u['done'] == 2 and where(a_)[2] and where(b_)[2], f'folders made, undone: both in the trash ({u})')
back(sid, 'redo'); check(where(a_) == (work, 'A', False) and where(b_) == (a_, 'B', False), 'and redone: as they were')
put(c, 'kept.txt', b'keep', b_); u = back(sid)
check(u['done'] == 0 and not where(b_)[2] and not where(a_)[2] and [x['why'] for x in u['skipped']] == ['something was put in it since'] * 2,
      f'a folder with something put in it since: left, and the one it is in ({u})')
_, sid = stepped('move', {'id': new, 'to': 'My files/Papers', 'name': 'moved.md'})
check(where(new) == (papers, 'moved.md', False), 'moved and renamed'); back(sid); check(where(new) == (work, 'new.md', False), 'undone: its folder and name back')
back(sid, 'redo'); check(where(new) == (papers, 'moved.md', False), 'redone')
cp, sid = stepped('copy', {'id': new, 'to': 'My files/Steps'})
back(sid); check(where(cp['id'])[2], 'a copy, undone: in the trash')
_, sid = stepped('trash', {'id': new}); check(where(new)[2], 'trashed')
back(sid); check(where(new) == (papers, 'moved.md', False), 'undone: back from the trash'); back(sid, 'redo'); check(where(new)[2], 'redone: in the trash again')
_, sid = stepped('restore', {'id': new}); check(not where(new)[2], 'restored'); back(sid); check(where(new)[2], 'undone: in the trash again')
v_was = store.versions(WHO, draft)[0]['object']; o_now = store.node(draft)['object']
_, sid = stepped('restore_version', {'id': draft, 'version': v_was})
back(sid); check(store.node(draft)['object'] == o_now, 'an earlier version brought back, undone: the version it had')
_, sid = stepped('write_text', {'path': 'My files/Steps/draft.txt', 'text': 'by the tool\n'})
u = call('undo', {'step': sid})[1]; check(u['done'] == 1 and body(draft) == b'mine now\n', f'dbcat_undo, as the model calls it ({u})')
_, sid = stepped('make_folder', {'path': 'My files/Papers'}); check(sid is None, 'nothing changed: no step')

# ---------- several at once, Favourites and Recent, unshare, end_link (task 04) ----------
heap = folder(c, 'Heap'); h1 = put(c, 'h1.txt', b'1', heap); h2 = put(c, 'h2.txt', b'2', heap); h3 = put(c, 'h3.txt', b'3', heap); sub = folder(c, 'Sub', heap); h4 = put(c, 'h4.txt', b'4', sub)
dest = folder(c, 'Pile')
v = core.tools.card_view(boss, 'dbcat', 'move', {'paths': ['My files/Heap/h1.txt', 'h2.txt', h3], 'to': 'Pile'}, 'en')
check(v['text'].startswith('Move 3 things into My files/Pile:\n- My files/Heap/h1.txt') and v['view'] and [r['id'] for r in v['view']['blocks'][0]['rows']] == [h1, h2, h3],
      f"several to move: one card, each a ticked row by its id (a path, a name, an id) ({v['text']!r})")
one = core.tools.card_view(boss, 'dbcat', 'trash', {'path': 'My files/Heap/h1.txt'}, 'en')
new_ = core.tools.card_view(boss, 'dbcat', 'write_text', {'path': 'My files/Heap/new.txt', 'text': 'x'}, 'en')
check(v['marks'] == [h1, h2, h3] and one['marks'] == [h1] and new_['marks'] == [],
      f"each card's marks: the ids of what it changes, for the page to mark (none for what isn't there yet) ({v['marks']}, {one['marks']}, {new_['marks']})")
with core.tools.call(boss, 'dbcat', 'move', {'paths': ['My files/Heap/h1.txt', 'h2.txt', h3], 'to': 'Pile'}, by='askcat', view=v['view'], answer={'items': [h1, h3]}) as r:
    mv, msid = r.data, r.undo.id
check(mv['count'] == 2 and where(h1)[0] == dest and where(h3)[0] == dest and where(h2)[0] == heap, f'one unticked: only the ticked moved ({mv})')
u = back(msid); check(u['done'] == 2 and where(h1)[0] == heap and where(h3)[0] == heap, f'and undone in one step ({u})')
got = fails('move', {'paths': ['My files/Heap/h1.txt', 'My files/Nope.txt'], 'to': 'Pile'})
check(got[0] == 'not-found' and got[1].startswith('My files/Nope.txt: '), f'one not there: none moved, it said ({got})')
check(fails('move', {'paths': ['My files/Heap/h1.txt', 'My files/Heap/h2.txt'], 'name': 'x.txt'})[0] == 'bad-args' and fails('move', {'paths': ['a'] * 51, 'to': 'Pile'})[0] == 'bad-args'
      and fails('move', {'path': 'My files/Heap/h1.txt', 'paths': ['My files/Heap/h2.txt'], 'to': 'Pile'})[0] == 'bad-args', 'never a name for several; 50 at most; paths or path, not both')
cp, csid = stepped('copy', {'paths': [h1, h2], 'to': 'My files/Pile'})
check(cp['count'] == 2 and sorted(x['copy'] for x in cp['copied']) == ['My files/Pile/h1.txt', 'My files/Pile/h2.txt'], f'several copied ({cp})')
back(csid); check(not call('list', {'id': dest})[1]['items'], 'undone: the copies in the trash')
tr, tsid = stepped('trash', {'paths': ['My files/Heap/Sub', 'My files/Heap/Sub/h4.txt', h1]})
check(tr['count'] == 2 and where(sub)[2] and where(h1)[2] and not core.db.one('select trashed from store_nodes where id = ?', h4)['trashed'], f'several to the trash, a thing in a folder going with it ({tr})')
rs, rsid = stepped('restore', {'paths': ['Trash/Sub', 'Trash/h1.txt']}); check(rs['count'] == 2 and not where(sub)[2] and not where(h1)[2], f'several brought back ({rs})')
back(rsid); check(where(sub)[2] and where(h1)[2], 'undone: in the trash again')
card = core.tools.card(boss, 'dbcat', 'delete_for_good', {'all': True}, 'en')
check(card.startswith('Delete ') and 'Sub (with the 1 things in it)' in card and 'h1.txt' in card and card.endswith('can’t be brought back.'), f'emptying the trash: each said ({card!r})')
dl = call('delete_for_good', {'paths': ['Trash/Sub', 'Trash/h1.txt']})[1]
check(dl['count'] == 2 and core.db.one('select 1 from store_nodes where id = ?', h4) is None and core.db.one('select 1 from store_nodes where id = ?', h1) is None, f'several deleted for good ({dl})')
check(fails('delete_for_good', {'all': True, 'path': 'Trash/x'})[0] == 'bad-args', 'all, or what: not both')

fv, fsid = stepped('favourite', {'paths': [h2, 'My files/Heap/h3.txt']})
lst = call('list', {'path': 'Favourites'})[1]
check(fv['favourites'] == ['My files/Heap/h2.txt', 'My files/Heap/h3.txt'] and {x['path'] for x in lst['items']} == {'My files/Heap/h2.txt', 'My files/Heap/h3.txt'}
      and call('list', {'path': '즐겨찾기'})[1]['path'] == 'Favourites', f'put in Favourites, and listed there, each with its path ({lst})')
check(core.tools.card(boss, 'dbcat', 'favourite', {'id': h2, 'on': False}, 'ko') == '즐겨찾기에서 빼기: 내 파일/Heap/h2.txt', 'the card of taking one out, in Korean')
u = back(fsid); check(u['done'] == 2 and not call('list', {'path': 'Favourites'})[1]['items'], f'undone: out of Favourites ({u})')
_, f2 = stepped('favourite', {'id': h2}); _, f3 = stepped('favourite', {'id': h2}); check(f3 is None, 'one there already: no step')
store.touched(boss['id'], h3)
rec = call('list', {'path': 'Recent'})[1]
check(rec['path'] == 'Recent' and rec['items'][0]['path'] == 'My files/Heap/h3.txt' and fails('list', {'path': 'Favourites/h2.txt'})[0] == 'not-found', f'Recent: the latest used first, with its path; nothing under Favourites by path ({rec})')

call('share', {'path': 'My files/Heap', 'with': 'ann', 'may': 'change'})
check(core.tools.card(boss, 'dbcat', 'unshare', {'path': 'My files/Heap'}, 'en') == 'Stop sharing My files/Heap with ann. They can no longer open it.'
      and core.tools.card(boss, 'dbcat', 'unshare', {'path': 'My files/Heap'}, 'ko') == '내 파일/Heap 공유 끊기: ann. 이 계정은 이제 열 수 없어요.', 'the card of unsharing, in both languages')
un, usid = stepped('unshare', {'path': 'My files/Heap', 'with': 'ann'})
check(un['with'] == ['ann'] and not store.shares(WHO, heap), f'unshared ({un})')
u = back(usid); s_ = store.shares(WHO, heap); check(u['done'] == 1 and s_[0]['username'] == 'ann' and s_[0]['role'] == 'editor', f'undone: shared again, as it was ({u})')
check(fails('unshare', {'path': 'My files/Heap', 'with': 'nobody'})[0] == 'not-found' and fails('unshare', {'path': 'Shared with me/Trip'})[0] == 'not-allowed', 'not shared with them; never what is shared with the person')
call('make_link', {'path': 'My files/Heap'}); call('make_link', {'path': 'My files/Heap', 'days': 3})
links = call('info', {'path': 'My files/Heap'})[1]['links']
check(len(links) == 2 and all(x.get('id') for x in links), f"its info lists its links, each by its id ({links})")
check(core.tools.card(boss, 'dbcat', 'end_link', {'path': 'My files/Heap', 'link': links[0]['id']}, 'en').startswith('End 1 link to My files/Heap: no one can open it by it again.'), 'the card of ending a link')
e1 = call('end_link', {'path': 'My files/Heap', 'link': links[0]['id']})[1]; e2 = call('end_link', {'path': 'My files/Heap'})[1]
check(e1 == {'ended': 1, 'to': 'My files/Heap', 'links_left': 1} and e2['ended'] == 1 and not store.links(WHO, heap) and fails('end_link', {'path': 'My files/Heap'})[0] == 'not-found',
      f'a link ended, then all of them; none left, said ({e1}, {e2})')

# ---------- a file from the web (corecat 1.13's core.fetch, put in its place here), versions deleted ----------
asked_url = []
def fake_fetch(url, most=0, seconds=0, headers=None, app=''):
    asked_url.append((url, most, seconds, app))
    if 'inside' in url:
        raise core.FetchError('not-allowed', 'not public')
    if 'gone' in url:
        return {'status': 404, 'type': 'text/html', 'bytes': b'no', 'url': url, 'name': 'gone'}
    return {'status': 200, 'type': 'application/pdf', 'bytes': b'%PDF-1.4 from the web\n', 'url': url + '?final', 'name': 'paper'}
was_fetch = core.fetch; core.fetch = fake_fetch
card = core.tools.card(boss, 'dbcat', 'upload_url', {'url': 'https://arxiv.org/pdf/2106.09685', 'to': 'My files/Pile'}, 'en')
check(card == 'Save from the web: https://arxiv.org/pdf/2106.09685\n→ My files/Pile/ (named as the address gives it). It is fetched from arxiv.org.' and not asked_url,
      f'the card of saving from the web: the address, where, whose server; nothing fetched for the card ({card!r})')
up, usid = stepped('upload_url', {'url': 'https://arxiv.org/pdf/2106.09685', 'to': 'My files/Pile'})
check(up['saved'] == 'My files/Pile/paper.pdf' and body(up['id']) == b'%PDF-1.4 from the web\n' and store.info(store.node(up['id']))['type'] == 'application/pdf'
      and asked_url[-1][1:] == (100 * 1024 * 1024, 60, 'dbcat'), f"saved, named from the address with its type's ending; 100 MB and a minute at most ({up}, {asked_url[-1]})")
back(usid); check(where(up['id'])[2], 'undone: in the trash')
check(call('upload_url', {'url': 'https://example.org/x', 'name': 'mine.pdf'})[1]['saved'] == 'My files/mine.pdf', 'named as given, at the top of My files')
check([fails('upload_url', {'url': u})[0] for u in ('ftp://example.org/x', 'https://inside.example/x', 'https://example.org/gone', 'file:///etc/passwd')] == ['bad-args', 'not-allowed', 'not-found', 'bad-args'],
      'only http(s); never an address off the public internet (core.fetch says so); a 404 saves nothing')
check(fails('upload_url', {'url': 'https://inside.example/x'})[1].startswith('That address is not on the public internet'), 'and the model told why, in plain words')
core.fetch = was_fetch
vf = put(c, 'drafts.txt', b'v1', heap)
for t_ in ('v2', 'v3', 'v4'):
    call('write_text', {'id': vf, 'text': t_})
vs = store.versions(WHO, vf)
card = core.tools.card(boss, 'dbcat', 'delete_versions', {'id': vf, 'versions': [vs[0]['object']]}, 'en')
check(len(vs) == 3 and card.startswith('Delete 1 earlier version of My files/Heap/drafts.txt for good (') and card.endswith('The file as it is now stays. It can’t be brought back.'), f'the card of deleting a version ({card!r})')
d1 = call('delete_versions', {'id': vf, 'versions': [vs[0]['object']]})[1]
check(d1 == {'deleted': 1, 'of': 'My files/Heap/drafts.txt', 'versions_left': 2}, f'one version deleted ({d1})')
check(fails('delete_versions', {'id': vf, 'versions': [store.node(vf)['object']]})[0] == 'bad-args' and fails('delete_versions', {'id': vf, 'versions': ['nope']})[0] == 'not-found', 'never the one it is now; none not there')
d2 = call('delete_versions', {'id': vf})[1]
check(d2['deleted'] == 2 and not store.versions(WHO, vf) and body(vf) == b'v4' and fails('delete_versions', {'id': vf})[0] == 'not-found', f'all the earlier ones deleted; the file as it is stays ({d2})')

print('all passed' if not failed else f'{len(failed)} failed', flush=True)
raise SystemExit(1 if failed else 0)
