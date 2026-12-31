"""dbcat's tools, for askcat (corecat 1.10's `@app.tool`): what a model may do in the person's files, as dbcat itself would. dbcat is the
files app (`drive=True`), so its tools see the account's whole storage: My files, every app's files, what's shared with it, its trash.

read (changes nothing):
- list: a folder's names, kinds, sizes and dates, 200 at most; with nothing given, the places at the top (the trash, Favourites and
  Recent too).
- tree: a folder and what's in it, 3 levels down at most, 500 entries at most.
- search: files and folders by their names, and text files by what's in them, under a folder or everywhere.
- info: one file or folder: size, type, dates, versions, links, who it's shared with (or who shared it).
- versions: a file's earlier versions, each with the id restore_version takes.
- read_file: a text file's lines (a range of them: offset, limit); anything else as a file for the caller to read (askcat reads PDFs
  and pictures). read_files: up to 10 of them at once.
change (each call one step (corecat 1.12's steps): undone at once, and redone, by AskBox's Undo or dbcat_undo; each change left as it is
if it was changed since, and done as the person, with their rights; by hand in dbcat too: a version kept, the trash):
- write_text: a text file written whole: a new version of one that's there, or a new one.
- edit_text: a text file changed by an exact replacement (the text there, found once, and what it becomes): a new version.
- make_folder, move (and rename), copy (a file), trash, restore (from the trash), restore_version (an earlier version made the file again).
- upload_url: a file from the web saved in a folder (corecat 1.13's core.fetch: public addresses only). favourite: in Favourites, or out. unshare: sharing with an account (or all) stopped; undone, shared again as it was.
move, copy, trash, restore, favourite and delete_for_good take several at once (paths, 50 at most): one card, each a ticked row
the person may untick, and one step.
lasting (can't be undone, or reaches outside the account):
- share: with another account of the server, to look at or to change. make_link: a link for anyone who has it (a password, an end).
- end_link: a link (or all of a thing's) ended. delete_versions: a file's earlier versions (or some), gone. delete_for_good: from the trash, gone (several, or the whole trash: all).

A place is named as dbcat shows it ("My files/Papers/notes.txt", "bibcat’s files/PDFs", "Shared with me/Trip", "Trash/old.txt"), or
by an id from list. A file locked with the person's vault is never read or written here: only the person opens it, in dbcat. AppData
and its apps' folders, where the apps keep their files, are never moved, renamed or put in the trash."""
import functools
import hashlib
import io
import mimetypes
import time
from types import SimpleNamespace

from corecat import File, Result, ToolError
from corecat import views as V
from corecat.storage.chunk import blocks as cut
from corecat.storage.store import StoreError, Who

MOST_LISTED = 200
TREE_MOST, TREE_DEPTH = 500, 3
TEXT_MOST = 200 * 1024            # (bytes of a text written whole, at most)
READ_MOST = 10 * 1024 * 1024      # (bytes of a text file read or edited as text, at most)
READ_CHARS = 20_000               # (characters of text one read gives, at most: corecat cuts a result at 24,000)
SEARCH_FILE_MOST = 1024 * 1024    # (bytes of a text file searched through, at most)
SEARCH_READ_MOST = 32 * 1024 * 1024  # (bytes one search reads, at most)
READ_FILES_MOST = 10
TOUCHES = {'en': 'your files in dbcat', 'ko': 'dbcat의 파일'}
MINE = ('my files', '내 파일')
SHARED = ('shared with me', '공유받은 항목')
TRASH = ('trash', '휴지통')
FAVS = ('favourites', 'favorites', '즐겨찾기')
RECENT = ('recent', '최근 항목', '최근')
PLACES = ('shared', 'trash', 'favourites', 'recent')  # (places that hold no node of their own: lists of what is elsewhere)
NAMES = {'shared': 'Shared with me', 'trash': 'Trash', 'favourites': 'Favourites', 'recent': 'Recent'}
MANY_MOST = 50
URL_MOST, URL_SECONDS = 100 * 1024 * 1024, 60  # (a file saved from the web: 100 MB at most, a minute at most)
FETCH_SAYS = {'bad-url': ('bad-args', 'Only an http or https address, with no name or password in it, can be saved.'),
              'not-allowed': ('not-allowed', "That address is not on the public internet (the server's own network, or one like it): it is never fetched."),
              'too-big': ('too-big', 'The file is over 100 MB: save it in dbcat from the computer instead.'),
              'too-many-redirects': ('failed', 'The address sent it on too many times.'),
              'timeout': ('failed', 'The address took too long to answer (a minute at most).')}
MANY = {'type': 'array', 'items': {'type': 'string'}, 'description': f'Several at once, instead of path or id: each a path as dbcat shows it, or an id ({MANY_MOST} at most). One card, one step'}
TEXTS = {'application/json', 'application/xml', 'application/javascript', 'application/x-sh', 'application/x-yaml', 'application/yaml',
         'application/toml', 'application/x-tex', 'application/sql', 'application/x-python', 'application/ld+json', 'image/svg+xml'}
TEXT_ENDS = ('.txt', '.md', '.markdown', '.csv', '.tsv', '.json', '.jsonl', '.xml', '.yaml', '.yml', '.toml', '.ini', '.cfg', '.conf', '.log',
             '.py', '.js', '.ts', '.tsx', '.jsx', '.css', '.html', '.htm', '.sh', '.tex', '.bib', '.ris', '.sql', '.rs', '.go', '.java', '.c',
             '.h', '.cpp', '.rb', '.php', '.r', '.lua', '.svg', '.srt', '.vtt')
PLACE = {'type': 'string', 'description': 'A place as dbcat shows it, from the top: "My files/Papers/notes.txt", "bibcat’s files/PDFs", "Shared with me/Trip"'}
ID = {'type': 'string', 'description': 'An id from dbcat_list, instead of path'}
IN_TRASH = {'type': 'string', 'description': 'It in the trash, as dbcat shows it: "Trash/old notes.txt"'}
TRASH_ID = {'type': 'string', 'description': 'Its id (from dbcat_list of "Trash"), instead of path'}
FOLDER = {'type': 'string', 'description': 'The folder it goes into, as dbcat shows it ("My files/Archive"), or its id'}
LOCKED = "It is locked with the person's vault: they can open it in dbcat."


# (what people are shown each tool as (corecat 1.13): it heads its group in askcat's one card for an answer, and is the card's
# text when none can be made; in the words dbcat's pages use)
LABELS = {
    'list': {'en': 'List a folder', 'ko': '폴더 보기'},
    'tree': {'en': "Show a folder's tree", 'ko': '폴더 구조 보기'},
    'search': {'en': 'Search files', 'ko': '파일 검색'},
    'info': {'en': 'Get info', 'ko': '정보 보기'},
    'versions': {'en': 'List versions', 'ko': '버전 보기'},
    'read_file': {'en': 'Read a file', 'ko': '파일 읽기'},
    'read_files': {'en': 'Read files', 'ko': '파일 여러 개 읽기'},
    'write_text': {'en': 'Write text files', 'ko': '텍스트 파일 쓰기'},
    'edit_text': {'en': 'Edit text files', 'ko': '텍스트 파일 고치기'},
    'make_folder': {'en': 'Make folders', 'ko': '폴더 만들기'},
    'move': {'en': 'Move or rename', 'ko': '옮기기·이름 바꾸기'},
    'copy': {'en': 'Copy files', 'ko': '파일 사본 만들기'},
    'trash': {'en': 'Move to the trash', 'ko': '휴지통으로 이동'},
    'restore': {'en': 'Restore from the trash', 'ko': '휴지통에서 되살리기'},
    'upload_url': {'en': 'Save from the web', 'ko': '웹에서 저장'},
    'favourite': {'en': 'Favourites', 'ko': '즐겨찾기'},
    'unshare': {'en': 'Stop sharing', 'ko': '공유 그만두기'},
    'restore_version': {'en': 'Bring back an earlier version', 'ko': '이전 버전으로 되돌리기'},
    'share': {'en': 'Share with an account', 'ko': '계정과 공유'},
    'make_link': {'en': 'Make a link', 'ko': '링크 만들기'},
    'end_link': {'en': 'End links', 'ko': '링크 없애기'},
    'delete_versions': {'en': 'Delete earlier versions', 'ko': '이전 버전 삭제'},
    'delete_for_good': {'en': 'Delete for good', 'ko': '영구 삭제'},
}


def install(app):
    """dbcat's tools, on its App"""

    def tool(name, what, params=None, optional=(), kind='read', card_of=None):
        shown = (lambda user, args, lang: card(app, user, args, lang, card_of, LABELS[name])) if card_of else None
        # (each change tool records one step to undo (corecat 1.12): said, step=True, for askcat's card to say it can be undone; a light one
        # (corecat 1.13: done at once in the person's own window, shown done with one Undo) records its step the same way)
        put = app.tool(name, what, params=params or {}, optional=optional, kind=kind, touches=TOUCHES, step=kind in ('change', 'light'), label=LABELS[name],
                       **({'card': shown} if shown else {}))

        def said_in(fn):
            @functools.wraps(fn)
            def run(call):  # (asked in Korean: the places in what it gives named as dbcat shows them in Korean, for the answer to say so too)
                got = fn(call)
                if call.lang != 'ko':
                    return got
                if isinstance(got, Result):
                    got.data = korean_paths(got.data)
                    return got
                return korean_paths(got)
            return put(run)
        return said_in

    # ---------- read ----------
    @tool('list', "List what's in a folder of the person's files (names, kinds, sizes, dates); with no path or id, the places at the top: My files, each app's files, Shared with me, Trash, Favourites, Recent (each one a path too). (목록, 폴더 안 보기, 휴지통, 즐겨찾기, 최근 항목)",
          {'path': PLACE, 'id': ID}, ('path', 'id'))
    def list_(call):
        a = call.args
        if not a.get('id') and not (a.get('path') or '').strip(' /'):
            return tops(call)
        n = find(call, a, trash='ok')
        if n['kind'] != 'folder':
            raise ToolError('bad-args', 'That is a file, not a folder: read it instead.')
        return listing(call, n)

    @tool('tree', "Show a folder and what's in it, a few levels down (3 at most), as an indented list of names; 500 entries at most. (폴더 구조, 트리)",
          {'path': PLACE, 'id': ID, 'depth': {'type': 'integer', 'description': 'How many levels down: 1 to 3 (2 if not given)'}}, ('path', 'id', 'depth'))
    def tree(call):
        a = call.args
        depth = max(1, min(TREE_DEPTH, int(a.get('depth') or 2)))
        n = find(call, a)
        if n['kind'] != 'folder' or n['id'] in PLACES:
            raise ToolError('bad-args', 'Give a folder (for "Shared with me" or "Trash", list them instead).')
        lines, left = [path_of(call, n) + '/'], [TREE_MOST]

        def down(f, level):
            rows = call.db.q("select * from store_nodes where parent = ? and trashed is null order by kind desc, name collate nocase", f['id'])
            for i, r in enumerate(rows):
                if not left[0]:
                    lines.append('  ' * level + f'… {len(rows) - i} more here')
                    return
                left[0] -= 1
                r = dict(r)
                if r['kind'] == 'folder':
                    lines.append('  ' * level + name_of(r) + '/')
                    if level < depth:
                        down(r, level + 1)
                else:
                    o = call.db.one('select size, locked from store_objects where id = ?', r['object'])
                    lines.append('  ' * level + f"{name_of(r)}  ({size_text(o['size'])}{', locked' if o['locked'] else ''})")
        down(n, 1)
        cut_ = '' if left[0] else f'\n(cut at {TREE_MOST} entries: give a folder further down, or a smaller depth)'
        return Result('\n'.join(lines) + cut_)

    @tool('search', "Find files and folders by words in their names, or text files by text in them, under a folder or in all the person's files. (검색, 파일 찾기)",
          {'words': {'type': 'string', 'description': 'Words its name has, any case (each of them)'},
           'text': {'type': 'string', 'description': 'Text a text file has in it, any case (files up to 1 MB are searched)'},
           'path': {'type': 'string', 'description': 'Only under this folder, as dbcat shows it ("My files/Papers"); everywhere if not given'},
           'id': {'type': 'string', 'description': "Only under this folder's id"}}, ('words', 'text', 'path', 'id'))
    def search(call):
        return searched(call, call.args)

    @tool('info', "Tell about one file or folder: its size, type, dates, versions, links, and who it is shared with or who shared it. (정보, 크기, 공유된 사람)",
          {'path': PLACE, 'id': ID}, ('path', 'id'))
    def info(call):
        n = find(call, call.args, trash='ok')
        if n['id'] in PLACES:
            raise ToolError('bad-args', 'List the folders to see what is there.')
        return about_one(call, n)

    @tool('versions', "List a file's earlier versions (dates, sizes), newest first, each with the id dbcat_restore_version takes. (버전, 이전 버전 보기)",
          {'path': PLACE, 'id': ID}, ('path', 'id'))
    def versions(call):
        n = a_file(call, find(call, call.args))
        o = call.db.one('select size from store_objects where id = ?', n['object'])
        got = stored(call.store.versions, call.who, n['id'])
        return {'path': path_of(call, n), 'id': n['id'], 'now': {'version': n['object'], 'changed': when(n['changed']), 'size': o['size']},
                'earlier': [{'version': v['object'], 'at': when(v['at']), 'size': v['size']} for v in got[:MOST_LISTED]],
                **({'more': f'{len(got) - MOST_LISTED} older ones not shown'} if len(got) > MOST_LISTED else {}),
                'say': 'No earlier versions.' if not got else ('Any of them can be made the file again by its id, or deleted (all the earlier ones at once '
                                                                'when none is named). Tell the person of each by its date, not its id.')}

    @tool('read_file', "Read a file of the person's: a text file comes back as its lines (a range of them if given), any other (a PDF, a picture) as the file itself. (파일 읽기, 열기)",
          {'path': PLACE, 'id': ID, 'offset': {'type': 'integer', 'description': 'The first line to read, from 1 (for a long text)'},
           'limit': {'type': 'integer', 'description': 'How many lines to read'}}, ('path', 'id', 'offset', 'limit'))
    def read_file(call):
        n = a_file(call, find(call, call.args))
        return read_one(call, n, call.args.get('offset'), call.args.get('limit'), READ_CHARS)

    @tool('read_files', "Read several files of the person's at once (10 at most), each as dbcat_read_file reads it; one not there is said, the rest read. (파일 여러 개 읽기)",
          {'paths': {'type': 'array', 'items': {'type': 'string'}, 'description': 'The files, as dbcat shows them ("My files/Papers/notes.txt"), or their ids'}})
    def read_files(call):
        paths = [str(p).strip() for p in call.args['paths'] if str(p).strip()]
        if not paths:
            raise ToolError('bad-args', 'Give the files in paths.')
        if len(paths) > READ_FILES_MOST:
            raise ToolError('too-big', f'{len(paths)} files: {READ_FILES_MOST} at most at once.')
        texts, files = [], []
        for p in paths:
            try:
                n = a_file(call, find(call, by_path_or_id(p)))
                r = read_one(call, n, None, None, READ_CHARS // len(paths))
            except ToolError as e:
                texts.append(f'{p}: {e.message}')
                continue
            texts.append(r.text)
            files += r.files
        return Result('\n\n----------\n\n'.join(texts), files=files)

    # ---------- change ----------
    @tool('write_text', "Write a text file in the person's files: a new version of one that is there (the earlier kept), or a new file. "
          "path is always a file's, never a folder's: for a new file, the folder's path plus the new name (\"My files/notes.txt\" at the top of My files). (쓰기, 새 파일 만들기, 저장)",
          {'path': {'type': 'string', 'description': 'The file\'s full path as dbcat shows it, "My files/Notes/today.md", not a folder\'s; for a new file, '
                    'the folder\'s path plus the new name. Its folder must be there'},
           'id': {'type': 'string', 'description': "A file's id from dbcat_list, instead of path"},
           'text': {'type': 'string', 'description': 'The whole new text of the file'},
           'filename': {'type': 'string', 'description': 'The same as path (a name alone: at the top of My files)'},
           'content': {'type': 'string', 'description': 'The same as text'}}, ('path', 'id', 'text', 'filename', 'content'), 'change', 'write')
    def write_text(call):
        a = to_write(call.args)
        raw = a['text'].encode('utf-8')
        if len(raw) > TEXT_MOST:
            raise ToolError('too-big', f'The text is {len(raw)} bytes; a file written here is {TEXT_MOST} at most. Change a part of it instead (an exact replacement).')
        n, parent, name = target(call, a)
        if n:
            o = writable_text(call, n)
            with call.core.step(call, label={'en': f'Write {n["name"]}', 'ko': f'{n["name"]} 쓰기'}) as step:
                out = upload(call, raw, replace=n['id'], base=n['object'], type=o['type'] or 'text/plain')
                versioned(call, step, n)
                return Result(data={'written': path_of(call, out), 'id': out['id'], 'bytes': len(raw), 'version': 'new; the earlier one is in its versions in dbcat'}, undo=step)
        with call.core.step(call, label={'en': f'Write {name}', 'ko': f'{name} 쓰기'}) as step:
            out = upload(call, raw, parent=parent['id'], name=name, type=type_of(name))
            made(call, step, out['id'])
            return Result(data={'written': path_of(call, out), 'id': out['id'], 'bytes': len(raw), 'version': 'a new file'}, undo=step)

    @tool('edit_text', "Change a text file by replacing a piece of its text, exactly as it is there (found once), with new text; a new version, the earlier kept. (고치기, 수정, 글 바꾸기)",
          {'path': PLACE, 'id': ID, 'old': {'type': 'string', 'description': 'The text there now, exactly (spaces and line breaks too), enough of it to be found once'},
           'new': {'type': 'string', 'description': 'What it becomes (empty: taken out)'},
           'version': {'type': 'string', 'description': 'The version read (from dbcat_read_file): if the file changed since, nothing is done'}},
          ('path', 'id', 'version'), 'change', 'edit')
    def edit_text(call):
        n, _, new_text = planned_edit(call, call.args)
        raw = new_text.encode('utf-8')
        o = call.db.one('select type from store_objects where id = ?', n['object'])
        with call.core.step(call, label={'en': f'Edit {n["name"]}', 'ko': f'{n["name"]} 고치기'}) as step:
            out = upload(call, raw, replace=n['id'], base=n['object'], type=o['type'] or 'text/plain')
            versioned(call, step, n)
            return Result(data={'edited': path_of(call, out), 'id': out['id'], 'version': out.get('object'), 'bytes': len(raw)}, undo=step)

    @tool('make_folder', "Make a folder in the person's files, and the folders above it that aren't there yet; one already there is said, not made again. (폴더 만들기, 새 폴더)",
          {'path': {'type': 'string', 'description': 'The new folder as dbcat shows it: "My files/Projects/2027"'}}, (), 'change', 'make_folder')
    def make_folder(call):
        at, missing = planned_folder(call, call.args)
        if not missing:
            return {'already': path_of(call, at), 'id': at['id']}
        with call.core.step(call, label={'en': f'Make the folder {missing[-1]}', 'ko': f'{missing[-1]} 폴더 만들기'}) as step:
            for name in missing:
                at = stored(call.store.mkdir, call.who, at['id'], name)
                made(call, step, at['id'])
            return Result(data={'made': path_of(call, at), 'id': at['id'], 'folders_made': len(missing)}, undo=step)

    @tool('move', "Move a file or folder of the person's into another folder, or rename it (give name), or both; several at once (paths) into one folder. (옮기기, 이동, 이름 바꾸기)",
          {'path': PLACE, 'id': ID, 'paths': MANY, 'to': FOLDER, 'name': {'type': 'string', 'description': 'Its new name, to rename it (one thing only)'}},
          ('path', 'id', 'paths', 'to', 'name'), 'change', 'move')
    def move(call):
        ns, dest, name = planned_move(call, call.args)
        ns = chosen(call, ns)
        one = ns[0]
        if len(ns) > 1:
            label = {'en': f'Move {len(ns)} things', 'ko': f'{len(ns)}개 옮기기'}
        else:
            label = {'en': f'Move {one["name"]}', 'ko': f'{one["name"]} 옮기기'} if dest else {'en': f'Rename {one["name"]}', 'ko': f'{one["name"]} 이름 바꾸기'}
        done = []
        with call.core.step(call, label=label) as step:
            for n in ns:
                was, renamed = path_of(call, n), False
                if name and name != n['name']:
                    stored(call.store.rename, call.who, n['id'], name)
                    renamed = True
                if dest:
                    try:
                        stored(call.store.move, call.who, n['id'], dest['id'])
                    except ToolError:
                        if renamed:  # (not moved: its old name back, as if nothing was done)
                            stored(call.store.rename, call.who, n['id'], n['name'])
                        raise
                now = call.store.node(n['id'])
                if (now['parent'], now['name']) != (n['parent'], n['name']):
                    step.undo({'kind': 'move', 'id': n['id'], 'before': {'parent': n['parent'], 'name': n['name']}, 'after': {'parent': now['parent'], 'name': now['name']}})
                done.append({'moved': was, 'now': path_of(call, now), 'id': n['id']})
            return Result(data=done[0] if len(done) == 1 else {'moved': done, 'count': len(done)}, undo=step)

    @tool('copy', "Copy a file of the person's (or one shared with them) into a folder of theirs; several at once (paths); a folder is copied file by file, not here. (복사, 사본 만들기)",
          {'path': PLACE, 'id': ID, 'paths': MANY,
           'to': {'type': 'string', 'description': 'The folder the copy goes into, as dbcat shows it, or its id; the same folder if not given'},
           'name': {'type': 'string', 'description': "The copy's name (the same, or \"name (2)\" if that is taken, if not given); one file only"}},
          ('path', 'id', 'paths', 'to', 'name'), 'change', 'copy')
    def copy(call):
        pairs, name = planned_copy(call, call.args)
        keep = {n['id'] for n in chosen(call, [n for n, _ in pairs])}
        pairs = [(n, d) for n, d in pairs if n['id'] in keep]
        first = pairs[0][0]
        label = {'en': f'Copy {len(pairs)} files', 'ko': f'파일 {len(pairs)}개 사본 만들기'} if len(pairs) > 1 else {'en': f'Copy {first["name"]}', 'ko': f'{first["name"]} 사본 만들기'}
        done = []
        with call.core.step(call, label=label) as step:
            for n, dest in pairs:
                out = stored(call.store.copy, call.who, n['id'], dest['id'])
                made(call, step, out['id'])
                note = None
                if name and name != out['name']:
                    try:
                        out = stored(call.store.rename, call.who, out['id'], name)
                    except ToolError as e:
                        note = f'Copied, but not named "{name}": {e.message}'
                done.append({'copied': path_of(call, n), 'copy': path_of(call, call.store.node(out['id'])), 'id': out['id'], **({'note': note} if note else {})})
            return Result(data=done[0] if len(done) == 1 else {'copied': done, 'count': len(done)}, undo=step)

    @tool('trash', "Move a file or folder of the person's to the trash, where it is kept for a while and can be restored in dbcat; several at once (paths). (휴지통, 삭제, 지우기)",
          {'path': PLACE, 'id': ID, 'paths': MANY}, ('path', 'id', 'paths'), 'change', 'trash')
    def trash(call):
        ns = chosen(call, planned_trash(call, call.args))
        label = {'en': f'Move {len(ns)} things to the trash', 'ko': f'{len(ns)}개 휴지통으로 옮기기'} if len(ns) > 1 else \
            {'en': f'Move {ns[0]["name"]} to the trash', 'ko': f'{ns[0]["name"]} 휴지통으로 옮기기'}
        done = []
        with call.core.step(call, label=label) as step:
            for n in ns:
                where = path_of(call, n)
                stored(call.store.trash, call.who, n['id'])
                step.undo({'kind': 'trash', 'id': n['id']})
                done.append({'trashed': where, 'id': n['id']})
            days = round(call.store.trash_keeps() / 86400)
            return Result(data=done[0] | {'kept_days': days} if len(done) == 1 else {'trashed': done, 'count': len(done), 'kept_days': days}, undo=step)

    @tool('restore', "Bring a file or folder back from the person's trash, to where it was (or to the top of its place, if that is gone); several at once (paths). (복원, 되살리기, 휴지통에서 꺼내기)",
          {'path': IN_TRASH, 'id': TRASH_ID, 'paths': {**MANY, 'description': f'Several at once, instead of path or id: each "Trash/<name>" or an id from the list of "Trash" ({MANY_MOST} at most)'}},
          ('path', 'id', 'paths'), 'change', 'restore')
    def restore(call):
        ns = chosen(call, planned_restore(call, call.args))
        label = {'en': f'Restore {len(ns)} things', 'ko': f'{len(ns)}개 되살리기'} if len(ns) > 1 else {'en': f'Restore {ns[0]["name"]}', 'ko': f'{ns[0]["name"]} 되살리기'}
        done = []
        with call.core.step(call, label=label) as step:
            for n in ns:
                out = stored(call.store.restore, call.who, n['id'])
                step.undo({'kind': 'restore', 'id': n['id']})
                done.append({'restored': path_of(call, out), 'id': out['id']})
            return Result(data=done[0] if len(done) == 1 else {'restored': done, 'count': len(done)}, undo=step)

    @tool('upload_url', "Save a file from the web (an http or https address) into a folder of the person's, as an upload is: named as the address gives it, or as given. (URL로 올리기, 웹에서 받아 저장, 다운로드해서 저장)",
          {'url': {'type': 'string', 'description': 'The address of the file, http or https, on the internet'},
           'to': {'type': 'string', 'description': 'The folder it goes into, as dbcat shows it, or its id; the top of My files if not given'},
           'name': {'type': 'string', 'description': "Its name (as the address gives it if not given; \"name (2)\" if that is taken)"}},
          ('to', 'name'), 'change', 'upload_url')
    def upload_url(call):
        url, dest, name = planned_url(call, call.args)
        try:
            got = call.core.fetch(url, most=URL_MOST, seconds=URL_SECONDS, app='dbcat')
        except call.core.FetchError as e:
            code, says = FETCH_SAYS.get(e.code, ('failed', e.message))
            raise ToolError(code, says) from None
        if not 200 <= got['status'] < 300:
            raise ToolError('not-found', f'The address answered {got["status"]}: nothing was saved.')
        raw = got['bytes']
        if not raw:
            raise ToolError('not-found', 'The address gave nothing: nothing was saved.')
        name = name or named_from(got)
        with call.core.step(call, label={'en': f'Save {name} from the web', 'ko': f'웹에서 {name} 저장'}) as step:
            out = upload(call, raw, parent=dest['id'], name=name, type=(got.get('type') or '').split(';')[0].strip() or mimetypes.guess_type(name)[0] or 'application/octet-stream')
            made(call, step, out['id'])
            return Result(data={'saved': path_of(call, out), 'id': out['id'], 'bytes': len(raw), 'from': got['url']}, undo=step)

    @tool('favourite', "Put files or folders in the person's Favourites, or take them out (on: false); several at once (paths). (즐겨찾기, 별표)",
          {'path': PLACE, 'id': ID, 'paths': MANY, 'on': {'type': 'boolean', 'description': 'false: out of Favourites (in, if not given)'}},
          ('path', 'id', 'paths', 'on'), 'light', 'favourite')  # (light: only the person's own stars, seen by no one else, put back by one Undo)
    def favourite(call):
        ns, on = planned_favourite(call, call.args)
        ns = chosen(call, ns)
        label = ({'en': f'Add {len(ns)} to Favourites', 'ko': f'{len(ns)}개 즐겨찾기에 추가'} if on else {'en': f'Take {len(ns)} out of Favourites', 'ko': f'{len(ns)}개 즐겨찾기에서 빼기'}) if len(ns) > 1 else \
            ({'en': f'Add {ns[0]["name"]} to Favourites', 'ko': f'{ns[0]["name"]} 즐겨찾기에 추가'} if on else {'en': f'Take {ns[0]["name"]} out of Favourites', 'ko': f'{ns[0]["name"]} 즐겨찾기에서 빼기'})
        done = []
        with call.core.step(call, label=label) as step:
            for n in ns:
                if starred(call.store, call.who, n['id']) != on:
                    stored(call.store.star, call.who, n['id'], on)
                    step.undo({'kind': 'star', 'id': n['id'], 'on': on})
                done.append(path_of(call, n))
            return Result(data={'favourites' if on else 'not_favourites': done}, undo=step)

    @tool('unshare', "Stop sharing a file or folder of the person's with another account (with), or with everyone it is shared with; they can no longer open it. (공유 끊기, 공유 해제)",
          {'path': PLACE, 'id': ID, 'with': {'type': 'string', 'description': "The other account's username; everyone it is shared with, if not given"}},
          ('path', 'id', 'with'), 'change', 'unshare')
    def unshare(call):
        n, gone = planned_unshare(call, call.args)
        names = ', '.join(x['username'] for x in gone)
        with call.core.step(call, label={'en': f'Stop sharing {n["name"]} with {names}', 'ko': f'{n["name"]} 공유 끊기: {names}'}) as step:
            for x in gone:
                stored(call.store.unshare, call.who, n['id'], x['user'])
                step.undo({'kind': 'unshare', 'id': n['id'], 'user': x['user'], 'role': x['role']})
            return Result(data={'unshared': path_of(call, n), 'with': [x['username'] for x in gone],
                                'still_with': [x['username'] for x in call.store.shares(call.who, n['id'])]}, undo=step)

    @tool('restore_version', "Make an earlier version of a file the file again; the version it has now stays among its versions. (버전 복원, 이전 버전으로 되돌리기)",
          {'path': PLACE, 'id': ID, 'version': {'type': 'string', 'description': 'The version, from dbcat_versions'}}, ('path', 'id'), 'change', 'restore_version')
    def restore_version(call):
        n, v = planned_version(call, call.args)
        with call.core.step(call, label={'en': f'Bring back an earlier version of {n["name"]}', 'ko': f'{n["name"]} 이전 버전으로 되돌리기'}) as step:
            out = stored(call.store.restore_version, call.who, n['id'], v['object'])
            versioned(call, step, n)
            return Result(data={'restored': path_of(call, out), 'id': out['id'], 'version_of': when(v['at'])}, undo=step)

    # ---------- lasting ----------
    @tool('share', "Share a file or folder of the person's with another account on this server, to look at or to change (or change what one it is shared with may do); they are told by mail. (공유, 같이 보기, 권한 바꾸기)",
          {'path': PLACE, 'id': ID, 'with': {'type': 'string', 'description': "The other account's username"},
           'may': {'type': 'string', 'enum': ['look', 'change'], 'description': 'What they may do: look (open and copy it), or change it too'}},
          ('path', 'id'), 'lasting', 'share')
    def share(call):
        n, user, role = planned_share(call, call.args)
        stored(call.store.share, call.who, n['id'], user['id'], role)
        return {'shared': path_of(call, n), 'with': user['username'], 'may': call.args['may'],
                'everyone': [{'with': s['username'], 'may': 'change' if s['role'] == 'editor' else 'look'} for s in call.store.shares(call.who, n['id'])],
                'undo': 'stopping sharing it (unshare), or in dbcat'}

    @tool('make_link', "Make a link to a file or folder of the person's, for anyone who has it to open (and download), with a password and an end if given. (링크 만들기, 공유 링크)",
          {'path': PLACE, 'id': ID, 'password': {'type': 'string', 'description': 'A password the link asks for (4 to 200 characters)'},
           'days': {'type': 'integer', 'description': 'Days it opens for (1 to 365); no end if not given'}}, ('path', 'id', 'password', 'days'), 'lasting', 'make_link')
    def make_link(call):
        n, expires = planned_link(call, call.args)
        got = stored(call.store.link, call.who, n['id'], expires, call.args.get('password') or None)
        base = server_url(call.core)
        return {'link': f"{base}/link#{got['token']}", **({} if base else {'say': "Put the server's own address in front of it."}),
                'to': path_of(call, n), 'ends': when(expires) if expires else 'never', 'password': bool(got['password']),
                'note': 'The link is said only now: dbcat keeps no copy of it. The person ends it in dbcat.'}

    @tool('end_link', "End links to a file or folder of the person's (one, by its id from dbcat_info's links, or all of them): no one can open it by them again. (링크 끝내기, 링크 삭제)",
          {'path': PLACE, 'id': ID, 'link': {'type': 'string', 'description': "The link's id, from dbcat_info's links; all its links, if not given"}},
          ('path', 'id', 'link'), 'lasting', 'end_link')
    def end_link(call):
        n, ending = planned_end_link(call, call.args)
        for x in ending:
            stored(call.store.unlink, call.who, x['id'])
        return {'ended': len(ending), 'to': path_of(call, n), 'links_left': len(live_links(call, n))}

    @tool('delete_versions', "Delete earlier versions of a file of the person's for good (those given, or all of them); the file as it is now stays. (버전 삭제, 이전 버전 지우기, 예전 버전 지우기)",
          {'path': PLACE, 'id': ID, 'versions': {'type': 'array', 'items': {'type': 'string'}, 'description': 'The versions, from its list of versions; all its earlier ones if not given'}},
          ('path', 'id', 'versions'), 'lasting', 'delete_versions')
    def delete_versions(call):
        n, going = planned_versions_gone(call, call.args)
        got = stored(call.store.delete_versions, call.who, n['id'], [v['object'] for v in going])
        return {'deleted': got['deleted'], 'of': path_of(call, n), 'versions_left': len(got['versions'])}

    @tool('delete_for_good', "Delete a file or folder in the person's trash for good, with what is in it: it can't be brought back; several at once (paths), or the whole trash (all). (영구 삭제, 완전히 지우기, 휴지통 비우기)",
          {'path': IN_TRASH, 'id': TRASH_ID, 'paths': {**MANY, 'description': f'Several at once, instead of path or id: each "Trash/<name>" or an id from the list of "Trash" ({MANY_MOST} at most)'},
           'all': {'type': 'boolean', 'description': 'true: everything in the trash (emptying it)'}},
          ('path', 'id', 'paths', 'all'), 'lasting', 'delete_for_good')
    def delete_for_good(call):
        ns = chosen(call, planned_delete(call, emptied(call, call.args)))
        done = []
        for n in ns:
            where = path_of(call, n)
            stored(call.store.purge, call.who.uid, n['id'])
            done.append({'deleted': where, 'id': n['id']})
        return done[0] | {'for_good': True} if len(done) == 1 else {'deleted': done, 'count': len(done), 'for_good': True}

    # (and dbcat_undo, corecat's, for the steps above)
    app.undo(undo_steps(app))


# ---------- one step, undone and redone (corecat 1.12) ----------
def versioned(call, step, n: dict):
    """A file's version changed: which it had, which it has (none if it's the same)"""
    now = call.store.node(n['id'])['object']
    if now != n['object']:
        step.undo({'kind': 'version', 'id': n['id'], 'before': n['object'], 'after': now})


def made(call, step, nid: str):
    """A new file or folder (its version, a file's: changed since, it's left)"""
    step.undo({'kind': 'new', 'id': nid, 'object': call.store.node(nid)['object']})


def undo_one(store, who, c: dict, direction: str) -> str | None:
    """One change undone or redone, as the person (their rights, as store checks them): None, or why it's left as it is"""
    try:
        n = store.node(c['id'])
    except StoreError:
        return 'it is gone (deleted for good)'
    back = direction == 'undo'
    k = c.get('kind')
    if k == 'version':
        now, to = (c['after'], c['before']) if back else (c['before'], c['after'])
        if n['object'] != now:
            return 'it was changed since'
        if store.in_trash(n):
            return 'it is in the trash'
        store.restore_version(who, n['id'], to)
    elif k == 'move':
        now, to = (c['after'], c['before']) if back else (c['before'], c['after'])
        if (n['parent'], n['name']) != (now['parent'], now['name']):
            return 'it was moved or renamed since'
        if store.in_trash(n):
            return 'it is in the trash'
        if to['parent'] != n['parent']:
            store.move(who, n['id'], to['parent'])
        if to['name'] != store.node(n['id'])['name']:
            store.rename(who, n['id'], to['name'])
    elif (k == 'new' and back) or (k == 'restore' and back) or (k == 'trash' and not back):
        if store.in_trash(n):
            return 'it is in the trash already'
        if k == 'new' and n['kind'] == 'file' and n['object'] != c.get('object'):
            return 'it was changed since'
        if k == 'new' and n['kind'] == 'folder' and store.db.one('select 1 from store_nodes where parent = ? and trashed is null', n['id']):
            return 'something was put in it since'
        store.trash(who, n['id'])
    elif k in ('new', 'restore', 'trash'):
        if n['trashed'] is None:
            return 'it is not in the trash now'
        store.restore(who, n['id'])
    elif k == 'star':  # (on: what it was made; undone, the other)
        want = (not c['on']) if back else c['on']
        if starred(store, who, n['id']) == want:
            return 'it is so already'
        if starred(store, who, n['id']) != (not want):
            return 'it was changed since'
        store.star(who, n['id'], want)
    elif k == 'unshare':
        shared = store.db.one('select role from store_shares where node = ? and user_id = ?', n['id'], c['user'])
        if back:
            if shared:
                return 'it was shared with them again since'
            store.share(who, n['id'], c['user'], c['role'])
        else:
            if not shared:
                return 'it is not shared with them now'
            store.unshare(who, n['id'], c['user'])
    else:
        return 'not a change dbcat knows'
    return None


def undo_steps(app):
    """dbcat's @app.undo: a step's changes, the last first to undo, in order to redo; each one changed since left as it is"""
    def undo(user, changes, direction):
        store, who = app.core.store, Who(user, app.name, app.drive, app.picks)
        done, skipped = 0, []
        for c in changes:
            try:
                why = undo_one(store, who, c, direction)
            except StoreError as e:
                why = str(e.detail or e)
            if why:
                skipped.append({'id': c.get('id', ''), 'why': why})
            else:
                done += 1
        return {'done': done, 'skipped': skipped}
    return undo


# ---------- the store's refusals, said to the model ----------
def stored(fn, *a, **kw):
    try:
        return fn(*a, **kw)
    except StoreError as e:
        msg = str(e.detail or e)
        if e.status == 404:
            raise ToolError('not-found', f'Not found ({msg}). List the folder to see what there is.') from None
        if e.status == 403:
            raise ToolError('not-allowed', f'Not allowed: {msg}.') from None
        if e.status == 409:
            raise ToolError('bad-args', f'{msg[:1].upper()}{msg[1:]}: give another name, or look again.') from None
        if e.status in (413, 507):
            raise ToolError('too-big', f'No room: {msg}.') from None
        raise ToolError('bad-args', f'{msg[:1].upper()}{msg[1:]}.') from None


def server_url(core) -> str:
    """The server's own address, for a whole link: corecat's (1.10.0-dev.2 on: public_url, else its tailnet one), else public_url, else ''"""
    at = getattr(core, 'server_url', None)
    try:
        url = at() if callable(at) else getattr(getattr(core, 'config', None), 'public_url', '')
    except Exception:
        url = ''
    return (url or '').rstrip('/')


# ---------- places ----------
def space_name(space: str) -> str:
    return 'My files' if space == 'files' else f'{space[5:]}’s files' if space.startswith('apps/') else space


def name_of(x: dict) -> str:
    return x['name'] if not x['name_locked'] else '(name locked with the vault)'


def when(t) -> str:
    return time.strftime('%Y-%m-%d %H:%M', time.localtime(t))


def size_text(n: float) -> str:
    for unit in ('bytes', 'KB', 'MB', 'GB'):
        if n < 1024 or unit == 'GB':
            return f'{int(n)} bytes' if unit == 'bytes' else f'{n:.1f} {unit}'
        n /= 1024


def tops(call) -> dict:
    places = [{'name': space_name(s['space']), 'kind': 'folder', 'id': s['root']['id'], 'size': s['bytes']} for s in call.store.spaces(call.who)]
    places.append({'name': 'Shared with me', 'kind': 'folder', 'items': len(call.store.shared_with(call.who))})
    places.append({'name': 'Trash', 'kind': 'folder', 'items': len(call.store.trashed(call.who))})
    places.append({'name': 'Favourites', 'kind': 'folder', 'items': len(call.store.starred(call.who))})
    places.append({'name': 'Recent', 'kind': 'folder', 'say': 'what the person opened lately'})
    if call.lang == 'ko':  # (asked in Korean: each by the name dbcat shows it by, which it takes back as it is)
        for x in places: x['name'] = in_korean(x['name'])
        return {'path': '', 'items': places, 'say': 'Give one of these as path ("내 파일"), or a place under it ("내 파일/Papers").'}
    return {'path': '', 'items': places, 'say': 'Give one of these as path ("My files"), or a place under it ("My files/Papers").'}


def more(total: int, shown: int, how: str = 'give a folder further down') -> dict:
    return {'total': total, 'more': f'{total - shown} more not shown: {how}'} if total > shown else {'total': total}


def listing(call, f) -> dict:
    if f['id'] == 'shared':  # (what others shared with the person: each at its top, with whose it is)
        got = call.store.shared_with(call.who)
        out = [about(x, {'from': x['from'], 'may': 'change' if x['role'] == 'editor' else 'look'}) for x in got[:MOST_LISTED]]
        return {'path': 'Shared with me', 'items': out, **more(len(got), len(out))}
    if f['id'] == 'trash':
        got = call.store.trashed(call.who)
        out = [about(x, {'was_in': path_of(call, call.store.node(x['parent'])) if x['parent'] else '', 'goes': when(x['goes'])}) for x in got[:MOST_LISTED]]
        return {'path': 'Trash', 'items': out, **more(len(got), len(out), 'name one by its path, "Trash/<name>"'),
                'say': 'Any of them can be brought back, or deleted for good.'}
    if f['id'] in ('favourites', 'recent'):  # (what the person starred, or opened lately: each where it is)
        got = call.store.starred(call.who) if f['id'] == 'favourites' else call.store.recent(call.who, MOST_LISTED)
        out = [about(x, {'path': path_of(call, x)}) for x in got[:MOST_LISTED]]
        return {'path': NAMES[f['id']], 'items': out, **more(len(got), len(out))}
    got = stored(call.store.list, call.who, f['id'], limit=MOST_LISTED)
    out = [about(x) for x in got['nodes']]
    return {'path': path_of(call, f), 'id': f['id'], 'items': out, **more(got['total'], len(out), 'search with words of the name')}


def about(x: dict, extra: dict | None = None) -> dict:
    out = {'name': name_of(x), 'kind': x['kind'], 'id': x['id']}
    if x['kind'] == 'file':
        out |= {'size': x.get('size', 0), 'type': x.get('type') or ''}
        if x.get('locked'):
            out['locked'] = True
    out['changed'] = when(x['changed'])
    return out | (extra or {})


def about_one(call, n: dict) -> dict:
    s, i = call.store, call.store.info(n)
    out = {'path': path_of(call, n), 'id': n['id'], 'kind': n['kind'], 'made': when(n['made']), 'changed': when(n['changed'])}
    if n['kind'] == 'file':
        out |= {'size': i.get('size', 0), 'type': i.get('type') or '', 'versions': 1 + i.get('versions', 0), 'version': n['object']}
        if i.get('locked'):
            out['locked'] = True
    else:
        k = call.db.one('''with recursive t(id) as (select ? union all select c.id from store_nodes c join t on c.parent = t.id where c.trashed is null)
                           select count(*) - 1 n from t''', n['id'])['n']
        out |= {'things_in_it': k, 'size': s.sizes(call.who, [i]).get(n['id'], 0)}
        if s.fixed(n):
            out['appdata'] = 'Where the apps keep their files: never moved, renamed or put in the trash.'
    if s.in_trash(n):
        out['in_trash'] = {'goes': when(s.goes(n)), 'restore': 'it can be brought back until then'}
    if n['account'] == call.who.uid:
        out['shared_with'] = [{'with': x['username'], 'may': 'change' if x['role'] == 'editor' else 'look'} for x in s.shares(call.who, n['id'])]
        now = time.time()
        out['links'] = [{'id': x['id'], 'made': when(x['at']), 'ends': when(x['expires']) if x['expires'] else 'never', 'password': x['password']}
                        for x in live_links(call, n)]
    else:
        owner = call.db.one('select username from users where id = ?', n['account'])
        out['shared_by'] = {'from': owner['username'] if owner else '', 'may': 'change' if s.may(call.who, n, 'write') else 'look'}
    return out


def path_of(call, n: dict) -> str:
    """Where it is, as dbcat shows it (a thing in the trash: where it was)"""
    if n['id'] in PLACES:
        return NAMES[n['id']]
    node = call.store.node(n['id'])
    names = lambda xs: [name_of(x) for x in xs]
    if node['account'] == call.who.uid:
        chain = list(reversed(call.store.path(node)))
        return '/'.join([space_name(node['space'])] + names(chain[1:]))
    crumbs = call.store.crumbs(node, call.who)
    return '/'.join(['Shared with me'] + names(crumbs) + names([node]))


def by_path_or_id(p: str) -> dict:
    p = str(p).strip()
    return {'path': p} if '/' in p or p.lower().replace("'", '’') in (*MINE, *SHARED, *TRASH, *FAVS, *RECENT) else {'id': p}


def find(call, a: dict, trash: str = 'no') -> dict:
    """The node named by `id` or `path`, as this account may see it in dbcat. `trash`: 'no', not in the trash; 'ok', either; 'only'"""
    try:
        nid, path = str(a.get('id') or '').strip(), str(a.get('path') or '').strip()
        if nid in PLACES:
            n = {'id': nid, 'kind': 'folder', 'account': -1}
        elif nid:
            try:
                n = dict(call.store.need(call.who, nid, 'look', trashed_ok=trash != 'no'))
            except StoreError as e:  # (a model knowing only the name, or the path, gives it as the id)
                if e.status != 404 or trash == 'only':
                    raise
                try:
                    n = by_name(call, nid)
                except ToolError:
                    if not path.strip(' /'):
                        raise
                    n = walk(call, path)
        elif path.strip(' /'):
            n = walk(call, path)
        else:
            raise ToolError('bad-args', 'Give path or id.')
        if n['id'] == 'trash' and trash == 'no':
            raise ToolError('bad-args', 'That is the trash: list it to see what is in it.')
        if trash == 'only' and (n['id'] in PLACES or not call.store.in_trash(n)):
            raise ToolError('bad-args', 'That is not in the trash: name it as "Trash/<name>", or by its id from the list of "Trash".')
        if trash == 'no' and n['id'] not in PLACES and call.store.in_trash(n):
            raise ToolError('not-found', 'That is in the trash: bring it back first.')
        return n
    except StoreError as e:
        if e.status == 404:
            raise ToolError('not-found', 'There is nothing there. List the folder to see what there is.') from None
        raise


def in_trash(call, a: dict) -> dict:
    return find(call, a, trash='only')


def walk(call, path: str, missing_ok: bool = False):
    """The node at a path. `missing_ok`: the parts not there are fine ({'missing': [names], 'parent': the last there})"""
    parts = [p.strip() for p in path.replace('\\', '/').strip().strip('/').split('/') if p.strip()]
    first, rest = parts[0].lower().replace("'", '’'), parts[1:]
    at, trashed = None, False
    if first in MINE:
        at = call.store.root(call.who.uid, 'files')
    elif first in SHARED:
        if not rest:
            return {'id': 'shared', 'kind': 'folder', 'account': -1}
        tops_ = [x for x in call.store.shared_with(call.who) if not x['name_locked'] and x['name'].lower() == rest[0].lower()]
        if not tops_:
            raise ToolError('not-found', f'Nothing shared with the person is named "{rest[0]}". List "Shared with me" to see what is.')
        at, rest = call.store.node(tops_[0]['id']), rest[1:]
    elif first in TRASH:
        if not rest:
            return {'id': 'trash', 'kind': 'folder', 'account': -1}
        got = [x for x in call.store.trashed(call.who) if not x['name_locked'] and x['name'].lower() == rest[0].lower()]
        if not got:
            raise ToolError('not-found', f'Nothing in the trash is named "{rest[0]}". List "Trash" to see what is.')
        at, rest, trashed = call.store.node(got[0]['id']), rest[1:], True
    elif first in FAVS or first in RECENT:
        if rest:
            raise ToolError('not-found', f'"{parts[0]}" only lists things that are elsewhere: name one by its own path, as the list says it.')
        return {'id': 'favourites' if first in FAVS else 'recent', 'kind': 'folder', 'account': -1}
    else:
        for s in call.store.spaces(call.who):
            sp = s['space']
            if sp.startswith('apps/') and first in (f'{sp[5:]}’s files', f'{sp[5:]}의 파일', sp, sp[5:]):
                at = call.store.node(s['root']['id'])
        if at is None:
            if not missing_ok and len(parts) == 1:  # (only a name: a thing of the person's so named, if there is one)
                return by_name(call, parts[0], top=True)
            raise ToolError('not-found', f'There is no place "{parts[0]}" at the top: start with "My files", an app’s files, "Shared with me" or "Trash".')
    done = len(parts) - len(rest)
    for i, name in enumerate(rest):
        if at['kind'] != 'folder':
            raise ToolError('not-found', f'"{"/".join(parts[:done + i])}" is a file, not a folder.')
        child = call.db.one("select * from store_nodes where parent = ? and trashed is null and name_locked = 0 and name = ? collate nocase", at['id'], name)
        if not child:
            if missing_ok:
                return {'missing': rest[i:], 'parent': dict(at)}
            raise ToolError('not-found', f'There is no "{name}" in {"/".join(parts[:done + i])}. List the folder to see what there is.')
        at = child
    return dict(call.store.need(call.who, at['id'], 'look', trashed_ok=trashed))


def by_name(call, name: str, top: bool = False) -> dict:
    """The one thing of the person's (in any of their places, not in the trash) named so: a model that knows only a file's name, as an
    attached file's, gives that. Several so named: their paths, to pick from"""
    name = name.strip().strip('/')
    if '/' in name:
        return walk(call, name)
    rows = call.db.q("select * from store_nodes where account = ? and trashed is null and name_locked = 0 and parent is not null and name = ? collate nocase "
                       "order by changed desc limit 50", call.who.uid, name)
    got = []
    for r in rows:
        try:
            n = dict(call.store.need(call.who, r['id'], 'look'))
        except StoreError:
            continue
        got.append(n)
    if len(got) == 1:
        return got[0]
    if got:
        shown = '; '.join(f'"{path_of(call, n)}"' for n in got[:5])
        raise ToolError('not-found', f'{len(got)} things are named "{name}": give the path of the one meant ({shown}{"; …" if len(got) > 5 else ""}).')
    if top:
        raise ToolError('not-found', f'There is no place "{name}" at the top, and nothing of the person\'s is named so: start with "My files", an app’s files, "Shared with me" or "Trash".')
    raise ToolError('not-found', f'Nothing of the person\'s is named "{name}", and it is no id here: search for it, or list the folder.')


def folder_at(call, where: str) -> dict:
    """A folder named by its path or id, to put something in"""
    n = find(call, by_path_or_id(where))
    if n['kind'] != 'folder' or n['id'] in PLACES:
        raise ToolError('bad-args', f'"{where}" is not a folder something can go into.')
    if not call.store.may(call.who, n, 'put'):
        raise ToolError('not-allowed', 'The person may only look at that folder, not put things in it.')
    return n


def a_file(call, n: dict) -> dict:
    if n['kind'] != 'file':
        raise ToolError('bad-args', 'That is a folder: list it to see what is in it.')
    return n


def to_write(a: dict) -> dict:
    """write_text's arguments, with the names some models give them (filename, content) taken as path and text"""
    a = dict(a)
    if not a.get('path') and not a.get('id') and (a.get('filename') or '').strip():
        f = a['filename'].strip().strip('/')
        a['path'] = f if '/' in f else f'My files/{f}'
    if a.get('text') is None:
        a['text'] = a.get('content')
    if a.get('text') is None:
        raise ToolError('bad-args', 'Give text: the whole new text of the file.')
    return a


def target(call, a: dict):
    """What write_text writes: (the file there, None, None), or (None, its folder, the new file's name)"""
    if a.get('id'):
        n = find(call, a)
        if n['kind'] != 'file':
            raise ToolError('bad-args', f'That is a folder: give a file\'s path, the folder\'s plus the file\'s name ("{path_of(call, n)}/notes.txt").')
        return n, None, None
    if not (a.get('path') or '').strip(' /'):
        raise ToolError('bad-args', 'Give path or id.')
    try:
        got = walk(call, a['path'], missing_ok=True)
    except StoreError as e:
        if e.status == 404:
            raise ToolError('not-found', 'There is nothing there. List the folder to see what there is.') from None
        raise
    if 'missing' in got:
        if len(got['missing']) > 1:
            raise ToolError('not-found', f'There is no "{got["missing"][0]}" in {path_of(call, got["parent"])}: make that folder first.')
        if got['parent'].get('id') in PLACES:
            raise ToolError('bad-args', 'Give a folder under "Shared with me" to write in.' if got['parent']['id'] == 'shared' else 'Nothing is written in the trash.')
        parent = dict(call.store.need(call.who, got['parent']['id'], 'look', trashed_ok=True))
        if call.store.in_trash(parent):
            raise ToolError('bad-args', 'Nothing is written in the trash.')
        if not call.store.may(call.who, parent, 'put'):
            raise ToolError('not-allowed', 'The person may only look at that folder, not write in it.')
        return None, parent, got['missing'][0]
    if got['kind'] != 'file':
        raise ToolError('bad-args', f'That is a folder: give a file\'s path, the folder\'s plus the file\'s name ("{path_of(call, got)}/notes.txt").')
    if call.store.in_trash(got):
        raise ToolError('not-found', 'That is in the trash: bring it back first.')
    return got, None, None


def check_mine(call, n: dict, done: str):
    """Moved, renamed or put in the trash: not a place at the top nor AppData (and to the trash, the person's own)"""
    if n['id'] in PLACES or not n.get('parent'):
        raise ToolError('not-allowed', f'A place at the top is never {done}.')
    if n['account'] != call.who.uid and done == 'moved to the trash':
        raise ToolError('not-allowed', 'It is shared with the person by its owner: only the owner can delete it.')
    if call.store.fixed(n):
        raise ToolError('not-allowed', f'AppData and its apps’ folders hold what the apps keep: they are never {done}.')


# ---------- the changes, worked out (for the card and the tool alike) ----------
def planned_edit(call, a: dict):
    n = a_file(call, find(call, a))
    o = writable_text(call, n)
    if a.get('version') and a['version'].strip() != n['object']:
        raise ToolError('busy', 'The file changed since that version: read it again, then edit.')
    if o['size'] > READ_MOST:
        raise ToolError('too-big', f'The file is {size_text(o["size"])}: files up to {size_text(READ_MOST)} are edited here.')
    old, new = a['old'], a['new']
    if not old:
        raise ToolError('bad-args', 'Give old: the text there now, to be replaced.')
    text = text_of(call, o)
    if text is None:
        raise ToolError('bad-args', 'That file is not text in UTF-8: it is not edited here.')
    k = text.count(old)
    if k == 0:
        raise ToolError('bad-args', 'The old text is not in the file (it must be exactly as there, spaces and line breaks too): read it again.')
    if k > 1:
        raise ToolError('bad-args', f'The old text is in the file {k} times: give more of the text around it, so it is found once.')
    if old == new:
        raise ToolError('bad-args', 'old and new are the same: nothing would change.')
    out = text.replace(old, new, 1)
    if len(out.encode('utf-8')) > READ_MOST:
        raise ToolError('too-big', f'The file would be more than {size_text(READ_MOST)}.')
    return n, text, out


def planned_folder(call, a: dict):
    """The folder there (the last part there) and the names still to make under it"""
    path = (a.get('path') or '').strip(' /')
    if '/' not in path:
        raise ToolError('bad-args', 'Give the new folder under a place: "My files/Projects".')
    got = walk(call, path, missing_ok=True)
    if 'missing' not in got:
        if got['kind'] != 'folder':
            raise ToolError('bad-args', 'A file of that name is there.')
        return got, []
    parent = got['parent']
    if parent.get('id') in PLACES:
        raise ToolError('bad-args', 'Give a folder under "Shared with me" to make it in.' if parent['id'] == 'shared' else 'Nothing is made in the trash.')
    parent = dict(call.store.need(call.who, parent['id'], 'look', trashed_ok=True))
    if call.store.in_trash(parent):
        raise ToolError('bad-args', 'Nothing is made in the trash.')
    if parent['kind'] != 'folder':
        raise ToolError('bad-args', f'{path_of(call, parent)} is a file, not a folder.')
    if not call.store.may(call.who, parent, 'put'):
        raise ToolError('not-allowed', 'The person may only look at that folder, not make things in it.')
    return parent, got['missing']


def several(call, a: dict, pick) -> list:
    """The things a change is to: `paths` (several, each a path or an id) or path/id (one), each by pick(call, {path|id}); each once"""
    ps = [p for p in (a.get('paths') or []) if str(p).strip()]
    if not ps:
        return [pick(call, a)]
    if (a.get('path') or '').strip() or (a.get('id') or '').strip():
        raise ToolError('bad-args', 'Give paths, or path or id: not both.')
    if len(ps) > MANY_MOST:
        raise ToolError('bad-args', f'{len(ps)} are too many at once: {MANY_MOST} at most in one go.')
    out, seen = [], set()
    for p in ps:
        try:
            n = pick(call, by_path_or_id(p))
        except ToolError as e:
            raise ToolError(e.code, f'{p}: {e.message}') from None
        if n['id'] not in seen:
            seen.add(n['id'])
            out.append(n)
    return out


def each(call, ns: list, check):
    """check(n) for each, its error said with its path when there are several"""
    for n in ns:
        try:
            check(n)
        except ToolError as e:
            if len(ns) == 1:
                raise
            raise ToolError(e.code, f'{path_of(call, n)}: {e.message}') from None


def outer(call, ns: list) -> list:
    """Those not inside another of them (a folder's things go with it)"""
    ids = {n['id'] for n in ns}
    return [n for n in ns if not any(x['id'] in ids for x in call.store.path(call.store.node(n['id']))[1:])]


def chosen(call, ns: list) -> list:
    """Those the person left ticked on the card (several shown as checks), or all of them (no card shown: as the arguments say)"""
    if len(ns) < 2 or not call.answer or not any(b.get('id') == 'items' for b in (call.answer.view or {}).get('blocks', [])):
        return ns
    keep = call.answer.ticked('items')
    return [n for n in ns if n['id'] in keep]


def planned_move(call, a: dict):
    to, name = (a.get('to') or '').strip(), (a.get('name') or '').strip()
    if not to and not name:
        raise ToolError('bad-args', 'Give to (the folder it goes into), or name (to rename it), or both.')
    ns = several(call, a, find)
    if name and len(ns) > 1:
        raise ToolError('bad-args', 'name renames one thing: give it alone (path or id), not with paths.')
    dest = folder_at(call, to) if to else None

    def check(n):
        check_mine(call, n, 'moved or renamed')
        if not call.store.may(call.who, n, 'write'):
            raise ToolError('not-allowed', 'The person may only look at it, not move it.')
        if n['name_locked'] and name:
            raise ToolError('locked', "Its name is locked with the person's vault: they rename it in dbcat.")
        if dest and dest['account'] != n['account']:
            raise ToolError('not-allowed', "It can't be moved into another account's folder: copy it there instead.")
        if dest and dest['id'] == n['parent'] and not name:
            raise ToolError('bad-args', 'It is in that folder already.')
        if dest and n['kind'] == 'folder' and any(x['id'] == n['id'] for x in call.store.path(dest)):
            raise ToolError('bad-args', 'A folder is never moved into itself.')
    each(call, ns, check)
    if dest and name and dest['id'] == ns[0]['parent']:  # (into the folder it's in, named anew: a rename, said and stepped as one)
        dest = None
    return ns, dest, name


def planned_copy(call, a: dict):
    """[(the file, the folder its copy goes into)], and the copy's name (one only)"""
    ns = several(call, a, find)
    name = (a.get('name') or '').strip()
    if name and len(ns) > 1:
        raise ToolError('bad-args', 'name names one copy: give it alone (path or id), not with paths.')
    to = (a.get('to') or '').strip()
    given = folder_at(call, to) if to else None
    out = []

    def check(n):
        if n['kind'] != 'file':
            raise ToolError('bad-args', 'Only files are copied here: make a folder and copy its files into it.')
        if call.db.one('select locked from store_objects where id = ?', n['object'])['locked'] and n['account'] != call.who.uid:
            raise ToolError('locked', LOCKED)
        dest = given or dict(call.store.node(n['parent']))
        if not given and not call.store.may(call.who, dest, 'put'):
            raise ToolError('bad-args', "Give to: a folder of the person's for the copy.")
        out.append((n, dest))
    each(call, ns, check)
    return out, name


def planned_trash(call, a: dict) -> list:
    ns = several(call, a, find)
    each(call, ns, lambda n: check_mine(call, n, 'moved to the trash'))
    return outer(call, ns)


def planned_restore(call, a: dict) -> list:
    return outer(call, several(call, a, in_trash))


def emptied(call, a: dict) -> dict:
    """delete_for_good's arguments, all: true as every thing in the trash, by its id"""
    if not a.get('all'):
        return a
    if (a.get('path') or '').strip() or (a.get('id') or '').strip() or a.get('paths'):
        raise ToolError('bad-args', 'Give all, or what to delete: not both.')
    got = call.store.trashed(call.who)  # (the person's own: their trash)
    if not got:
        raise ToolError('not-found', 'The trash is empty.')
    if len(got) > MANY_MOST:
        raise ToolError('bad-args', f'The trash holds {len(got)} things: delete {MANY_MOST} at most in one go (paths), or empty it in dbcat.')
    return {'paths': [x['id'] for x in got]}


def planned_delete(call, a: dict) -> list:
    ns = several(call, a, in_trash)

    def check(n):
        if n['account'] != call.who.uid:
            raise ToolError('not-allowed', 'Only its owner deletes it.')
        stored(call.store._only_its_own, call.who, n)
    each(call, ns, check)
    return outer(call, ns)


def starred(store, who, nid: str) -> bool:
    return bool(store.db.one('select 1 from store_stars where account = ? and node = ?', who.uid, nid))


def planned_favourite(call, a: dict):
    on = a.get('on') is not False
    ns = several(call, a, find)

    def check(n):
        if n['id'] in PLACES or not n.get('parent'):
            raise ToolError('bad-args', 'A place at the top is not put in Favourites: a file or folder in it is.')
    each(call, ns, check)
    return ns, on


def planned_unshare(call, a: dict):
    n = find(call, a)
    if n['id'] in PLACES or n['account'] != call.who.uid:
        raise ToolError('not-allowed', 'Only its owner stops sharing it.')
    now = call.store.shares(call.who, n['id'])
    who = (a.get('with') or '').strip().lstrip('@')
    gone = [x for x in now if not who or x['username'].lower() == who.lower()]
    if not gone:
        raise ToolError('not-found', f'It is not shared with "{who}": {", ".join(x["username"] for x in now)} it is.' if who and now else 'It is shared with no one.')
    return n, gone


def live_links(call, n: dict) -> list:
    t = time.time()
    return [x for x in call.store.links(call.who, n['id']) if not x['expires'] or x['expires'] > t]


def planned_end_link(call, a: dict):
    n = find(call, a)
    if n['id'] in PLACES or n['account'] != call.who.uid:
        raise ToolError('not-allowed', 'Only its owner ends its links.')
    links = live_links(call, n)
    lid = (a.get('link') or '').strip()
    ending = [x for x in links if not lid or x['id'] == lid]
    if not ending:
        raise ToolError('not-found', 'It has no such link: its info lists its links.' if lid and links else 'It has no link now.')
    return n, ending


def planned_url(call, a: dict):
    from urllib.parse import urlsplit
    url = (a.get('url') or '').strip()
    u = urlsplit(url)
    if u.scheme not in ('http', 'https') or not u.hostname or u.username is not None or u.password is not None:
        raise ToolError('bad-args', 'Give url: an http or https address of the file, with no name or password in it.')
    to = (a.get('to') or '').strip()
    dest = folder_at(call, to) if to else dict(call.store.root(call.who.uid, 'files'))
    name = (a.get('name') or '').strip().replace('/', ' ').strip()
    return url, dest, name


def named_from(got: dict) -> str:
    """A saved file's name: the address's, with an ending for its type if it has none"""
    name = (got.get('name') or '').strip() or 'download'
    if '.' not in name:
        end = mimetypes.guess_extension((got.get('type') or '').split(';')[0].strip()) or ''
        name += end
    return name


def planned_versions_gone(call, a: dict):
    n = a_file(call, find(call, a))
    if not call.store.may(call.who, n, 'write'):
        raise ToolError('not-allowed', 'The person may only look at that file, not change it.')
    have = stored(call.store.versions, call.who, n['id'])
    if not have:
        raise ToolError('not-found', 'It has no earlier versions.')
    want = [str(v).strip() for v in (a.get('versions') or []) if str(v).strip()]
    if n['object'] in want:
        raise ToolError('bad-args', 'That is the version it has now: it never goes here (only its earlier ones).')
    missing = [v for v in want if v not in {x['object'] for x in have}]
    if missing:
        raise ToolError('not-found', f'It has no version {missing[0]}: list its versions to see them.')
    return n, [x for x in have if not want or x['object'] in want]


def planned_version(call, a: dict):
    n = a_file(call, find(call, a))
    if not call.store.may(call.who, n, 'write'):
        raise ToolError('not-allowed', 'The person may only look at that file, not change it.')
    v = (a.get('version') or '').strip()
    got = next((x for x in stored(call.store.versions, call.who, n['id']) if x['object'] == v), None)
    if not got:
        raise ToolError('not-found', 'That is the version it has now.' if v == n['object'] else 'It has no such version: list its versions to see them.')
    return n, got


def planned_share(call, a: dict):
    n = find(call, a)
    if n['id'] in PLACES or not n.get('parent'):
        raise ToolError('not-allowed', 'A place at the top is not shared: share a folder in it.')
    if n['account'] != call.who.uid:
        raise ToolError('not-allowed', 'Only its owner shares it.')
    who = (a.get('with') or '').strip().lstrip('@')
    user = call.db.one('select id, username, name from users where username = ? collate nocase and disabled = 0', who)
    if not user or user['id'] == call.who.uid:
        raise ToolError('not-found', f'There is no other account "{who}" on this server: ask the person for the username.')
    return n, dict(user), 'editor' if a['may'] == 'change' else 'viewer'


def planned_link(call, a: dict):
    n = find(call, a)
    if n['id'] in PLACES or not n.get('parent'):
        raise ToolError('not-allowed', 'A place at the top gets no link: make one to a folder in it.')
    if n['account'] != call.who.uid:
        raise ToolError('not-allowed', 'Only its owner makes a link to it.')
    if n['kind'] == 'file' and call.db.one('select locked from store_objects where id = ?', n['object'])['locked']:
        raise ToolError('locked', "It is locked with the person's vault: a link can't open it.")
    pw = a.get('password')
    if pw and not 4 <= len(pw) <= 200:
        raise ToolError('bad-args', 'A password of 4 to 200 characters.')
    days = a.get('days')
    if days is not None and not 1 <= int(days) <= 365:
        raise ToolError('bad-args', 'days: 1 to 365, or none for no end.')
    return n, (time.time() + int(days) * 86400) if days else None


# ---------- text ----------
def is_text(name: str, type_: str) -> bool:
    t = (type_ or '').split(';')[0].strip().lower()
    return t.startswith('text/') or t in TEXTS or (name or '').lower().endswith(TEXT_ENDS)


def type_of(name: str) -> str:
    t = mimetypes.guess_type(name)[0]
    return t if t and is_text(name, t) else 'text/plain' if not name.lower().endswith(('.md', '.markdown')) else 'text/markdown'


def text_of(call, o) -> str | None:
    try:
        return b''.join(call.store.read(o)).decode('utf-8')
    except UnicodeDecodeError:
        return None


def writable_text(call, n: dict):
    o = call.store.object_of(call.who, n['id'])
    if o['locked']:
        raise ToolError('locked', "It is locked with the person's vault: they can change it in dbcat.")
    if not is_text(n['name'], o['type']):
        raise ToolError('bad-args', 'That file is not a text file: only text files are written here.')
    if not call.store.may(call.who, n, 'write'):
        raise ToolError('not-allowed', 'The person may only look at that file, not change it.')
    return o


def read_one(call, n: dict, offset, limit, chars: int) -> Result:
    """A file read: a text's lines from `offset` (1 on), `limit` of them at most and `chars` characters at most; any other, as a File"""
    o = call.store.object_of(call.who, n['id'])
    if o['locked']:
        raise ToolError('locked', LOCKED)
    where = path_of(call, n)
    text = text_of(call, o) if is_text(n['name'], o['type']) and o['size'] <= READ_MOST else None
    if text is None:
        why = '' if not is_text(n['name'], o['type']) else f' (a text over {size_text(READ_MOST)}, or not UTF-8)'
        return Result(f'{where}: {o["type"] or "a file"}, {o["size"]} bytes, given as a file{why}.',
                      files=[File(n['id'], name='' if n['name_locked'] else n['name'], type=o['type'] or '')])
    lines = text.splitlines(keepends=True)
    first = max(1, int(offset or 1))
    if first > max(1, len(lines)):
        raise ToolError('bad-args', f'It has {len(lines)} lines: give an offset from 1 to {len(lines)}.')
    last, got, size = first - 1, [], 0
    for line in lines[first - 1:first - 1 + max(1, int(limit)) if limit else None]:
        if got and size + len(line) > chars:
            break
        got.append(line[:chars - size] if size + len(line) > chars else line)
        size += len(got[-1])
        last += 1
    whole = first == 1 and last == len(lines) and size == len(text)
    head = f'{where} ({o["size"]} bytes, {len(lines)} lines, version {n["object"]})' if whole else \
        f'{where} (lines {first}–{last} of {len(lines)}, version {n["object"]})' + (f'; more from offset {last + 1}' if last < len(lines) else '')
    return Result(f'{head}:\n\n{"".join(got)}')


def searched(call, a: dict) -> dict:
    words = [w.lower() for w in (a.get('words') or '').split()]
    text = (a.get('text') or '').strip()
    if not words and not text:
        raise ToolError('bad-args', 'Give words (of a name), or text (in a file), or both.')
    if a.get('id') or (a.get('path') or '').strip(' /'):
        f = find(call, a)
        if f['kind'] != 'folder':
            raise ToolError('bad-args', 'Give a folder to search under.')
        roots = [x['id'] for x in call.store.shared_with(call.who)] if f['id'] == 'shared' else [f['id']]
    else:
        roots = [s['root']['id'] for s in call.store.spaces(call.who)] + [x['id'] for x in call.store.shared_with(call.who)]
    found, total, read, skipped = [], 0, 0, 0
    needle = text.lower()
    for root in roots:
        rows = call.db.q('''with recursive t(id) as (select ? union all select c.id from store_nodes c join t on c.parent = t.id where c.trashed is null)
                            select n.*, o.size, o.type, o.locked from t join store_nodes n on n.id = t.id left join store_objects o on o.id = n.object
                            order by n.kind desc, n.name collate nocase''', root)
        for x in rows:
            x = dict(x)
            if not x['parent'] and x['account'] == call.who.uid:
                continue  # (a place at the top itself)
            if x['name_locked'] or not all(w in x['name'].lower() for w in words):
                continue
            if x['account'] != call.who.uid and not call.store.may(call.who, x, 'look'):
                continue
            hits = None
            if text:
                if x['kind'] != 'file' or x['locked'] or not is_text(x['name'], x['type']):
                    continue
                if x['size'] > SEARCH_FILE_MOST or read + x['size'] > SEARCH_READ_MOST:
                    skipped += 1
                    continue
                read += x['size']
                body = text_of(call, call.db.one('select * from store_objects where id = ?', x['object']))
                if body is None or needle not in body.lower():
                    continue
                hits = [{'line': i, 'text': ln.strip()[:200]} for i, ln in enumerate(body.splitlines(), 1) if needle in ln.lower()]
            total += 1
            if len(found) < MOST_LISTED:
                item = {'path': path_of(call, x), 'kind': x['kind'], 'id': x['id']}
                if x['kind'] == 'file':
                    item |= {'size': x['size'] or 0, 'changed': when(x['changed'])}
                if hits is not None:
                    item |= {'lines': hits[:3], **({'more_lines': len(hits) - 3} if len(hits) > 3 else {})}
                found.append(item)
    out = {'found': found, **more(total, len(found), 'give more words, or a folder (path) to search under')}
    if skipped:
        out['not_searched'] = f'{skipped} text files too big to search through here (over {size_text(SEARCH_FILE_MOST)}, or past {size_text(SEARCH_READ_MOST)} in all): give a folder further down'
    if not total:
        out['say'] = 'Nothing found. Names locked with the vault, and locked files, are never searched.'
    return out


def upload(call, raw: bytes, **kw) -> dict:
    """The bytes made a file (or a new version), as an upload from dbcat's page is: cut as the browser cuts, each block sent, finished"""
    pieces = list(cut(io.BytesIO(raw).read, len(raw)))
    blocks = [[h, len(b)] for h, b in pieces]
    st = stored(call.store.begin, call.who, size=len(raw), sha256=hashlib.sha256(raw).hexdigest(), blocks=blocks, conflict='rename', **kw)
    missing = set(st.get('missing', []))
    for h, b in pieces:
        if h in missing:
            call.store.put_block(call.who, st['upload'], h, b)
            missing.discard(h)
    try:
        return call.store.finish(call.who, st['upload'])
    except StoreError as e:
        if e.status == 409:
            raise ToolError('busy', 'The file changed meanwhile: read it again, then write.') from None
        raise


# ---------- what the person is shown before a change ----------
def in_korean(path: str) -> str:
    """A path with its top as dbcat shows it in Korean"""
    top, _, rest = path.partition('/')
    top = KO_TOPS.get(top) or (f'{top[:-8]}의 파일' if top.endswith('’s files') else top)
    return f'{top}/{rest}' if rest else top


KO_TOPS = {'My files': '내 파일', 'Shared with me': '공유받은 항목', 'Trash': '휴지통', 'Favourites': '즐겨찾기', 'Recent': '최근 항목'}
# (the keys of a tool's answer that hold a place as dbcat shows it; never a file's text)
PATH_KEYS = {'path', 'paths', 'to', 'from', 'of', 'now', 'was_in', 'already', 'copied', 'copy', 'edited', 'made', 'restored', 'saved', 'shared',
             'unshared', 'written', 'moved', 'trashed', 'deleted', 'where'}


def korean_paths(got, key: str = ''):
    """A tool's answer with its places named in Korean (each one dbcat takes back as it is), its other words as they were"""
    if isinstance(got, str):
        return in_korean(got) if key in PATH_KEYS and (got in KO_TOPS or got.partition('/')[0] in KO_TOPS or '’s files' in got.partition('/')[0]) else got
    if isinstance(got, list):
        return [korean_paths(x, key) for x in got]
    if isinstance(got, dict):
        return {k: korean_paths(v, k) for k, v in got.items()}
    return got


def inside(c, n: dict, ko: bool) -> str:
    if n['kind'] != 'folder':
        return ''
    k = len(c.store._within(n['id'])) - 1
    return (f' (안에 {k}개 포함)' if ko else f' (with the {k} things in it)') if k else ''


CARDS = {}


def says(do):
    def put(fn):
        CARDS[do] = fn
        return fn
    return put


@says('write')
def _write(c, a, ko, here):
    a = to_write(a)
    n, parent, name = target(c, a)
    where = here(path_of(c, n) if n else f'{path_of(c, parent)}/{name}')
    head = (f'{where}의 새 버전 (이전 버전은 dbcat의 버전에 남습니다):' if ko else f'A new version of {where} (the earlier one stays in its versions in dbcat):') if n \
        else (f'새 파일: {where}' if ko else f'A new file: {where}')
    return f'{head}\n\n{a.get("text", "")}'


@says('edit')
def _edit(c, a, ko, here):
    n, _, _ = planned_edit(c, a)
    where = here(path_of(c, n))
    head = f'{where} 고치기 (새 버전, 이전 버전은 dbcat에 남습니다)' if ko else f'Change {where} (a new version; the earlier one stays in dbcat)'
    before, after = ('지금:', '바뀐 뒤:') if ko else ('Now:', 'After:')
    return f'{head}\n\n{before}\n{a["old"]}\n\n{after}\n{a["new"] or ("(지워짐)" if ko else "(taken out)")}'


@says('make_folder')
def _make_folder(c, a, ko, here):
    at, missing = planned_folder(c, a)
    if not missing:  # (nothing to ask the person: the model is told, and goes on with it as it is)
        raise ToolError('bad-args', f'That folder is there already: {path_of(c, at)}. Nothing to make: use it as it is.')
    where = here('/'.join([path_of(c, at), *missing]))
    also = (f' (위 폴더 {len(missing) - 1}개도 함께)' if ko else f' (and the {len(missing) - 1} above it)') if len(missing) > 1 else ''
    return f'새 폴더: {where}{also}' if ko else f'A new folder: {where}{also}'


def many(c, ns: list, ko: bool, here, head: str, foot: str = '', to=None):
    """The card of a change to several: what it does, each ticked (the person may untick some), and what follows"""
    rows = [{'id': n['id'], 'text': here(path_of(c, n)) + inside(c, n, ko) + (f' → {to(n)}' if to else '')} for n in ns]
    text = f'{head}:\n' + '\n'.join(f'- {r["text"]}' for r in rows) + (f'\n{foot}' if foot else '')
    return V.Card(text=text, view=V.view(V.checks('items', rows), *([V.text(foot)] if foot else [])))  # (its head said once, by the card's text)


@says('move')
def _move(c, a, ko, here):
    ns, dest, name = planned_move(c, a)
    if len(ns) > 1:
        to = here(path_of(c, dest))
        return many(c, ns, ko, here, f'{len(ns)}개를 {to}(으)로 이동' if ko else f'Move {len(ns)} things into {to}')
    n = ns[0]
    was = here(path_of(c, n))
    if not dest:
        return f'이름 바꾸기: {was} → {name}' if ko else f'Rename: {was} → {name}'
    to = here(path_of(c, dest)) + '/' + (name or n['name'])
    return f'이동: {was}{inside(c, n, ko)} → {to}' if ko else f'Move: {was}{inside(c, n, ko)} → {to}'


@says('copy')
def _copy(c, a, ko, here):
    pairs, name = planned_copy(c, a)
    if len(pairs) > 1:
        dests = {d['id']: d for _, d in pairs}
        whither = {n['id']: here(path_of(c, d)) for n, d in pairs}
        if len(dests) == 1:
            to = next(iter(whither.values()))
            return many(c, [n for n, _ in pairs], ko, here, f'파일 {len(pairs)}개를 {to}에 복사' if ko else f'Copy {len(pairs)} files into {to}')
        return many(c, [n for n, _ in pairs], ko, here, f'파일 {len(pairs)}개를 각자 폴더에 복사' if ko else f'Copy {len(pairs)} files, each in its folder', to=lambda n: whither[n['id']])
    n, dest = pairs[0]
    to = here(path_of(c, dest)) + '/' + (name or n['name'])
    return f'복사: {here(path_of(c, n))} → {to}' if ko else f'Copy: {here(path_of(c, n))} → {to}'


@says('trash')
def _trash(c, a, ko, here):
    ns = planned_trash(c, a)
    days = c.store.trash_keeps() // 86400
    if len(ns) > 1:
        return many(c, ns, ko, here, f'{len(ns)}개를 휴지통으로 이동' if ko else f'Move {len(ns)} things to the trash',
                    f'{days:g}일 동안 보관되며 dbcat에서 되돌릴 수 있습니다.' if ko else f'They are kept for {days:g} days and can be restored in dbcat.')
    n = ns[0]
    where = here(path_of(c, n))
    return f'휴지통으로 이동: {where}{inside(c, n, ko)}. {days:g}일 동안 보관되며 dbcat에서 되돌릴 수 있습니다.' if ko else \
        f'Move to the trash: {where}{inside(c, n, ko)}. It is kept for {days:g} days and can be restored in dbcat.'


@says('restore')
def _restore(c, a, ko, here):
    ns = planned_restore(c, a)
    if len(ns) > 1:
        return many(c, ns, ko, here, f'휴지통에서 {len(ns)}개 되돌리기' if ko else f'Bring back {len(ns)} things from the trash')
    n = ns[0]
    return f'휴지통에서 되돌리기: {here(path_of(c, n))}{inside(c, n, ko)}' if ko else f'Bring back from the trash: {here(path_of(c, n))}{inside(c, n, ko)}'


@says('favourite')
def _favourite(c, a, ko, here):
    ns, on = planned_favourite(c, a)
    head = (f'{len(ns)}개 즐겨찾기에 추가' if on else f'{len(ns)}개 즐겨찾기에서 빼기') if ko else (f'Add {len(ns)} to Favourites' if on else f'Take {len(ns)} out of Favourites')
    if len(ns) > 1:
        return many(c, ns, ko, here, head)
    where = here(path_of(c, ns[0]))
    return (f'즐겨찾기에 추가: {where}' if on else f'즐겨찾기에서 빼기: {where}') if ko else (f'Add to Favourites: {where}' if on else f'Take out of Favourites: {where}')


@says('unshare')
def _unshare(c, a, ko, here):
    n, gone = planned_unshare(c, a)
    names = ', '.join(x['username'] for x in gone)
    where = here(path_of(c, n))
    return f'{where} 공유 끊기: {names}. 이 계정은 이제 열 수 없어요.' if ko and len(gone) == 1 else f'{where} 공유 끊기: {names}. 이 계정들은 이제 열 수 없어요.' if ko else f'Stop sharing {where} with {names}. They can no longer open it.'


@says('end_link')
def _end_link(c, a, ko, here):
    n, ending = planned_end_link(c, a)
    where = here(path_of(c, n))
    return (f'{where}의 링크 {len(ending)}개 끝내기: 이 링크로는 더 열 수 없어요. 끝낸 링크는 되돌릴 수 없어요.' if ko else
            f'End {len(ending)} link{"s" if len(ending) > 1 else ""} to {where}: no one can open it by {"them" if len(ending) > 1 else "it"} again. An ended link can’t be brought back.')


@says('upload_url')
def _upload_url(c, a, ko, here):
    from urllib.parse import urlsplit
    url, dest, name = planned_url(c, a)
    host = urlsplit(url).hostname
    where = here(path_of(c, dest))
    named = name or ('주소가 주는 이름' if ko else 'named as the address gives it')
    return (f'웹에서 받아 저장: {url}\n→ {where}/ ({named}). {host}에서 받아 와요.' if ko else
            f'Save from the web: {url}\n→ {where}/ ({named}). It is fetched from {host}.')


@says('delete_versions')
def _delete_versions(c, a, ko, here):
    n, going = planned_versions_gone(c, a)
    where = here(path_of(c, n))
    whens = ', '.join(when(v['at']) for v in going[:10]) + (f' …' if len(going) > 10 else '')
    return (f'{where}의 이전 버전 {len(going)}개 영구 삭제 ({whens}). 지금 파일은 그대로예요. 되돌릴 수 없어요.' if ko else
            f'Delete {len(going)} earlier version{"s" if len(going) > 1 else ""} of {where} for good ({whens}). The file as it is now stays. It can’t be brought back.')


@says('restore_version')
def _restore_version(c, a, ko, here):
    n, v = planned_version(c, a)
    where = here(path_of(c, n))
    return f'{where}을(를) {when(v["at"])} 버전({size_text(v["size"])})으로 되돌리기. 지금 버전은 버전 목록에 남습니다.' if ko else \
        f'Make {where} its version of {when(v["at"])} ({size_text(v["size"])}) again. The version it has now stays among its versions.'


@says('share')
def _share(c, a, ko, here):
    n, user, role = planned_share(c, a)
    who = user['username'] + (f' ({user["name"]})' if user.get('name') else '')
    where = here(path_of(c, n)) + inside(c, n, ko)
    if ko:
        return f'공유: {where} → {who}, {"보기만" if role == "viewer" else "보기와 수정"}. 상대에게 메일이 갑니다. 공유를 그만두는 것은 dbcat에서 합니다.'
    return f'Share {where} with {who}, to {"look at" if role == "viewer" else "look at and change"}. They are told by mail. Stop sharing it in dbcat.'


@says('make_link')
def _make_link(c, a, ko, here):
    n, expires = planned_link(c, a)
    where = here(path_of(c, n)) + inside(c, n, ko)
    pw = bool(a.get('password'))
    if ko:
        return (f'링크 만들기: {where}. 링크가 있으면 누구나 열고 내려받을 수 있습니다' + (', 비밀번호 필요' if pw else '') +
                (f', {when(expires)}까지' if expires else ', 끝나는 날 없음') + '. 링크를 끝내는 것은 dbcat에서 합니다.')
    return (f'Make a link to {where}: anyone who has it may open and download it' + (', with the password given' if pw else '') +
            (f', until {when(expires)}' if expires else ', with no end') + '. End it in dbcat.')


@says('delete_for_good')
def _delete(c, a, ko, here):
    ns = planned_delete(c, emptied(c, a))
    if len(ns) > 1:
        return many(c, ns, ko, here, f'{len(ns)}개 영구 삭제' if ko else f'Delete {len(ns)} things for good', '되돌릴 수 없습니다.' if ko else 'They can’t be brought back.')
    n = ns[0]
    where = here(path_of(c, n)) + inside(c, n, ko)
    return f'영구 삭제: {where}. 되돌릴 수 없습니다.' if ko else f'Delete for good: {where}. It can’t be brought back.'


def marked(c, a: dict) -> list:
    """The ids of the things a change names (path, id or paths), in the trash or not; [] for what isn't there yet"""
    if not (str(a.get('path') or '').strip() or str(a.get('id') or '').strip() or a.get('paths')):
        return []
    try:
        return [n['id'] for n in several(c, a, lambda call, x: find(call, x, trash='ok')) if n['id'] not in PLACES]
    except (ToolError, StoreError):
        return []


def card(app, user, args, lang, do, label=None):
    ko = lang == 'ko'
    here = in_korean if ko else (lambda p: p)
    where = (args.get('path') or args.get('id') or '').strip()
    c = SimpleNamespace(store=app.core.store, who=Who(user, app.name, True), db=app.core.db, core=app.core)  # (as the tool's call will be)
    try:
        got = CARDS[do](c, args, ko, here)
    except ToolError:  # (refused before any card: the model is told why, and the person is asked nothing)
        raise
    except Exception:
        got = f'{(label or {}).get("ko" if ko else "en") or do}: {here(where)}' + (f'\n\n{args.get("text") or args.get("content") or ""}' if do == 'write' else '')
    # (corecat 1.13: the ids of what it changes, for the page to mark them in its list as the card waits)
    text, view, marks = (got.text, got.view, got.marks) if isinstance(got, V.Card) else (got, None, [])
    return V.Card(text=text, view=view, marks=marks or marked(c, args))
