// What dbcat shows, kept here: the spaces (My files, each app's), where the person is (a folder in a space, what's shared, the trash)
// and where they've been, what's in it and what's picked there, the favourites, how much is in the trash, the account's use, and the
// uploads under way. Everything is the server's (corecat's storage, @corecat/client/files): nothing of it is kept in the browser.
import { useSyncExternalStore } from 'react'
import { toast } from 'sonner'
import { confirm } from '@corecat/ui/components/confirm'
import { pickFolder } from '@corecat/ui/drive'
import { createFiles, FilesError, openName, sealName, type Node, type Usage } from '@corecat/client/files'
import type { VaultKey } from '@corecat/client/vault'
import { askVault } from '@corecat/ui/components/vault-dialog'
import { hub } from './hub'
import { t } from './i18n'

export const files = createFiles('dbcat')
/** (what the server may say of a node besides: a favourite, with a link, shared with someone: corecat 1.6's later builds) */
export type Item = Node & { /** the browser shows it, opened at its address (the server's word; a locked one never has it) */ opens?: boolean; /** in the trash: when it's deleted for good (seconds), as the server's setting is now */ goes?: number; starred?: boolean; linked?: boolean; shared?: boolean; /** its name as kept, locked (name: as shown) */ sealed?: string; /** its locked name not opened yet */ hidden?: boolean }
export type Space = { space: string; root: Node; bytes: number }
export type Crumb = { id: string; name: string }
/** (shared: `role`, what the account may do in what's shared, as the share it's in says) */
export type View = { kind: 'space'; space: string; trail: Crumb[] } | { kind: 'shared'; trail: Crumb[]; role?: 'viewer' | 'editor' } | { kind: 'trash' } | { kind: 'recent' } | { kind: 'find'; text: string }
/** A place with no folders in it: the trash, what's recent, what was searched for */
export const flat = (v: View): v is { kind: 'trash' } | { kind: 'recent' } | { kind: 'find'; text: string } => v.kind === 'trash' || v.kind === 'recent' || v.kind === 'find'
export type Upload = { id: number; name: string; stage: 'hash' | 'send' | 'done' | 'failed'; done: number; all: number; error?: string; stop: AbortController; folder: string | null }
/** How the list came to what it shows: into a folder, out of one, to another place (the side), or the same place again */
export type Way = 'in' | 'out' | 'side' | 'same'

type State = {
  spaces: Space[]; usage: Usage | null; view: View; nodes: Item[]; loading: boolean; error: string | null; uploads: Upload[]; seq: number
  /** what the list shows is of this place (viewKey), come to this way */
  shown: string; way: Way
  /** the place what's listed is of (while another's being asked for, still this one) */
  shownView: View
  picked: Set<string>
  /** in the trash (what was put there, not what's in its folders) */
  trashed: number
  /** the favourites; null: the server keeps none (an earlier corecat) */
  stars: Item[] | null
  /** whether the server keeps what's recent (an earlier corecat doesn't) */
  recent: boolean
  /** more was found than is shown */
  more: boolean
  /** the server has no dbcat (none: one before hubcat 1.5), or its admin turned it off there */
  absent: 'none' | 'off' | null
  /** where it's been: the mouse's Back and Forward buttons go between them */
  back: View[]; forth: View[]
}
let state: State = {
  spaces: [], usage: null, view: { kind: 'space', space: 'files', trail: [] }, nodes: [], loading: true, error: null, uploads: [], seq: 0,
  shown: '', way: 'side', shownView: { kind: 'space', space: 'files', trail: [] }, picked: new Set(), trashed: 0, stars: null, recent: false, more: false, absent: null, back: [], forth: [],
}
const listeners = new Set<() => void>()
const set = (patch: Partial<State>) => { state = { ...state, ...patch }; for (const l of listeners) l() }
const listen = (f: () => void) => { listeners.add(f); return () => { listeners.delete(f) } }
export const useStore = () => useSyncExternalStore(listen, () => state)
export const now = () => state

/** A space's name as a person reads it */
export const spaceName = (space: string) => (space === 'files' ? t('myFiles') : space.startsWith('apps/') ? t('appSpace', { app: space.slice(5) }) : space)
/** A place, as a key: the same place, the same key */
export const viewKey = (v: View) => (flat(v) ? v.kind : `${v.kind === 'space' ? v.space : 'shared'} ${v.trail.at(-1)?.id ?? ''}`)
/** Where a place is, as a path: its space (or Shared with me) and the folders down to it */
export const pathOf = (v: View) => (flat(v) ? [t(v.kind)] : [v.kind === 'shared' ? t('shared') : spaceName(v.space), ...v.trail.map((c) => c.name)])

/** Why it failed, for a person */
export function why(e: unknown): string {
  if (e instanceof FilesError) {
    if (e.status === 0) return t('errOffline')
    if (e.status === 409) return /newer|version/.test(e.message) ? t('errNewer') : t('errExists')
    if (e.status === 404) return t('errNotFound')
    if (e.status === 403) return t('errNotAllowed')
    if (e.status === 507) return t('full')
    return t('errGeneric', { status: String(e.status) })
  }
  return t('errOffline')
}

/** The folder shown now (its id), or null (the shared list's top, the trash) */
export function folderOf(v: View = state.view): string | null {
  if (flat(v)) return null
  if (v.trail.length) return v.trail[v.trail.length - 1]!.id
  if (v.kind === 'space') return state.spaces.find((s) => s.space === v.space)?.root.id ?? null
  return null
}
/** What may be changed where it is: one's own spaces; in what's shared, only as an editor */
export const canWrite = (v: View = state.view) => v.kind === 'space' || (v.kind === 'shared' && v.trail.length > 0 && v.role === 'editor')

// ---- the favourites: kept by the server, for the account (GET /store/starred, PUT and DELETE /store/<node>/star)
const STORE = '/api/dbcat/store'
async function loadStars() {
  try {
    const r = await hub.api('GET', `${STORE}/starred`)
    if (r.status === 404 || r.status === 405) return set({ stars: null })
    if (r.status < 300) set({ stars: await named((r.body as { nodes?: Item[] }).nodes ?? []) })
  } catch { /* (the server not reached: as it was) */ }
}
/** What the account opened or changed lately, latest first (GET /store/recent); none kept by the server: told so */
async function recentNow(): Promise<Item[]> {
  const r = await hub.api('GET', `${STORE}/recent?limit=50`)
  if (r.status >= 300) throw new FilesError(r.status, 'no recent')
  return named((r.body as { nodes?: Item[] }).nodes ?? [])
}
async function lookRecent() {
  if (state.recent) return
  try { const r = await hub.api('GET', `${STORE}/recent?limit=1`); set({ recent: r.status < 300 }) } catch { /* (not reached) */ }
}
export const isStarred = (n: Item) => !!n.starred || !!state.stars?.some((s) => s.id === n.id)
/** Whether it's a favourite, for a row (drawn again only as that changes) */
export const useStarred = (n: Item) => useSyncExternalStore(listen, () => isStarred(n))
async function starOne(id: string, on: boolean) {
  const r = await hub.api(on ? 'PUT' : 'DELETE', `${STORE}/${id}/star`)
  if (r.status >= 300) throw new FilesError(r.status, String((r.body as { detail?: string } | null)?.detail ?? ''))
}
export function star(ns: Item[], on: boolean) {
  const ids = ns.map((n) => n.id)
  return did(t(on ? 'starred' : 'unstarred'), async () => { for (const id of ids) await starOne(id, on) }, async () => { for (const id of ids) await starOne(id, !on) })
}

// ---- locked with the account's vault (corecat's): files block by block, names too. The vault's key is asked once (the vault password)
// and kept in this page only while it's open; with it, locked names are shown
// (what each was locked as is kept with it by the server, 'drive' for every app; dbcat's older ones, 'dbcat', open too)
let key: VaultKey | null = null
const opened = new Map<string, string>()
/** The vault's key: asked for if it isn't here yet (null: called off) */
export async function vaultKey(): Promise<VaultKey | null> {
  if (key) return key
  key = await askVault()
  if (key) void refresh()
  return key
}
export const hasKey = () => !!key
/** Nodes as they're shown: locked names opened, if the key's here (else "Locked") */
async function named<T extends Item>(nodes: T[]): Promise<T[]> {
  return Promise.all(nodes.map(async (n) => {
    if (!n.name_locked) return n
    let plain = opened.get(n.name) ?? null
    if (plain === null && key) { try { plain = await openName(key, n.name, n.about); opened.set(n.name, plain) } catch { plain = null } }
    return { ...n, sealed: n.name, name: plain ?? t('lockedName'), hidden: plain === null }
  }))
}
/** A name as it's to be kept: locked, for one whose name is */
const nameFor = async (n: Item, name: string) => (n.name_locked ? sealName((await vaultKey()) ?? fail(), name) : name)
const fail = (): never => { throw new FilesError(0, 'vault') }

/** All that's in a folder (the server gives 2000 at a time) */
async function listAll(folder?: string): Promise<Item[]> {
  const out: Item[] = []
  for (;;) {
    const l = await files.list(folder, { offset: out.length, limit: 2000 })
    out.push(...l.nodes)
    if (!l.nodes.length || out.length >= l.total) return out
  }
}

/** What's come again as it was stays the very same thing, and all of it the same list: what's drawn of it isn't drawn again */
function unchanged(was: Item[], now: Item[]): Item[] {
  const had = new Map(was.map((n) => [n.id, n])), same = (a: Item, b: Item) => JSON.stringify(a) === JSON.stringify(b)
  const out = now.map((n) => { const old = had.get(n.id); return old && same(old, n) ? old : n })
  return out.length === was.length && out.every((n, i) => n === was[i]) ? was : out
}

// ---- searching, by name: every space of the account's, and all that's shared with it. What's found is a place of its own; Back, or the
// text emptied, is back where one was
const FOUND = 500
/** Those with a locked name in the folder it was begun in: the server can't read their names; here they're open */
let lockedHere: Item[] = []
async function findNow(text: string): Promise<Item[]> {
  const q = text.trim().toLowerCase(), near = lockedHere.filter((n) => n.name.toLowerCase().includes(q)).slice(0, 50)
  const [{ nodes, more }, open] = await Promise.all([files.search(text.trim(), { limit: FOUND }), Promise.all(near.map((n) => files.get(n.id).catch(() => null)))])
  if (state.view.kind === 'find' && state.view.text === text) set({ more })
  return named([...nodes, ...open.filter((n): n is Node => !!n && !n.in_trash)])
}
/** Things found by name or text, everywhere the account reaches (askcat's page view tools, to go to one) */
export const lookUp = (text: string): Promise<Item[]> => findNow(text)
let typed: ReturnType<typeof setTimeout> | undefined
/** Searched for, as it's typed (asked once the typing stops a moment); emptied: back where it was before */
export function search(text: string) {
  const v = state.view
  clearTimeout(typed)
  if (!text.trim()) { if (v.kind === 'find') step('back'); return }
  if (v.kind !== 'find') {
    lockedHere = canWrite(v) && v.kind === 'space' ? state.nodes.filter((n) => n.name_locked && !n.hidden) : []
    set({ back: [...state.back, v].slice(-100), forth: [] })
  }
  asked++ // (what was being asked for is of the place left)
  set({ view: { kind: 'find', text }, error: null, picked: new Set(), loading: true })
  typed = setTimeout(() => void found(), 160)
}
/** What's searched for, asked at once */
export async function found(): Promise<void> {
  const v = state.view
  clearTimeout(typed)
  if (v.kind !== 'find') return
  const n = ++asked
  set({ loading: true })
  try {
    const nodes = (await findNow(v.text)).filter((x) => !leaving.has(x.id))
    if (n === asked) set({ nodes: unchanged(state.nodes, nodes), loading: false, error: null, seq: state.seq + 1, way: state.shown === 'find' ? 'same' : 'side', shown: 'find', shownView: v })
  } catch (e) { if (n === asked) set({ loading: false, error: why(e), shown: 'find', shownView: v, nodes: [], way: 'side' }) }
}
/** Whether it's the account's own (not what's shared with it) */
export const isMine = (n: Item) => !n.from && (!hub.state.user || n.owner === hub.state.user.id)
/** Whether it may be changed: its own, or shared to edit */
export const mayEdit = (n: Item) => isMine(n) || n.role === 'editor'
/** Not those in a folder that's among them too: what's done to it is done to them */
function tops<T extends Item>(ns: T[]): T[] {
  const all = new Set(ns.map((n) => n.id))
  return ns.filter((n) => !n.path?.some((p) => all.has(p.id)))
}

let asked = 0
/** What's in the view, asked again (and the spaces, the use, the trash and the favourites, which any change may move) */
/** Whether dbcat is on the server at all, by its answer for the spaces, which every dbcat has */
const absence = (e: unknown): State['absent'] => (!(e instanceof FilesError) ? null : e.status === 404 ? 'none' : e.status === 503 && /turned off/.test(e.message) ? 'off' : null)
export async function refresh(way: Way = 'same'): Promise<void> {
  const n = ++asked
  set({ loading: true })
  const there = files.spaces()
  try {
    const [spaces, usage, trash] = await Promise.all([there, files.usage(), files.trash().catch(() => null), loadStars(), lookRecent()])
    if (n !== asked) return
    set({ spaces, usage, absent: null, ...(trash && { trashed: trash.length }) })
    const v = state.view
    const all = await named(v.kind === 'trash' ? trash ?? await files.trash()
      : v.kind === 'recent' ? await recentNow()
      : v.kind === 'find' ? await findNow(v.text)
      : v.kind === 'shared' && !v.trail.length ? await files.shared()
      : await listAll(folderOf(v) ?? undefined))
    if (n !== asked) return
    const nodes = unchanged(state.nodes, v.kind === 'trash' ? all : all.filter((x) => !leaving.has(x.id)))
    const key = viewKey(v), ids = new Set(nodes.map((x) => x.id))
    set({ nodes, loading: false, error: null, seq: state.seq + 1, shown: key, shownView: v, way: key === state.shown ? 'same' : way, picked: new Set([...state.picked].filter((id) => ids.has(id))) })
  } catch (e) {
    const absent = await there.then(() => null, absence)
    if (n !== asked) return
    if (absent) return set({ loading: false, error: null, absent })
    // (being updated, it doesn't answer for a while: what's said of it stays, and this is told, if it was asked for by hand)
    if (state.absent) { set({ loading: false }); if (way === 'side') toast.error(why(e)); return }
    if (e instanceof FilesError && e.status === 404 && !flat(state.view) && state.view.trail.length) return go({ ...state.view, trail: [] } as View, 'out')
    set({ loading: false, error: why(e), shown: viewKey(state.view), shownView: state.view, nodes: [], way })
  }
}

/** How one place is from another: deeper in the same, out of it, or another */
function wayOf(from: View, to: View): Way {
  if (flat(from) || flat(to) || from.kind !== to.kind || (from.kind === 'space' && to.kind === 'space' && from.space !== to.space)) return 'side'
  const a = from.trail.map((c) => c.id), b = to.trail.map((c) => c.id)
  if (b.length > a.length && a.every((id, k) => b[k] === id)) return 'in'
  if (b.length < a.length && b.every((id, k) => a[k] === id)) return 'out'
  return 'side'
}

/** To another place (`by`: the Back or Forward buttons; a way: told how, else found) */
export function go(view: View, by?: 'back' | 'forth' | Way): Promise<void> {
  const from = state.view, same = viewKey(view) === viewKey(from)
  if (!same) {
    const back = [...state.back], forth = [...state.forth]
    if (by === 'back') forth.push(from)
    else { back.push(from); if (by !== 'forth') forth.length = 0 }
    if (back.length > 100) back.shift()
    set({ back, forth })
  }
  set({ view, error: null, picked: new Set() })
  return refresh(by === 'in' || by === 'out' || by === 'side' ? by : wayOf(from, view))
}
/** Up to the folder it's in (false: at a space's top already) */
export function up(): boolean {
  const v = state.view
  if (flat(v) || !v.trail.length) return false
  void go({ ...v, trail: v.trail.slice(0, -1) } as View, 'out')
  return true
}
/** Back where it was before (or forth); none before: up. False: nowhere to go */
export function step(by: 'back' | 'forth'): boolean {
  const list = [...state[by]], to = list.pop()
  if (!to) return by === 'back' ? up() : false
  set({ [by]: list } as Partial<State>)
  void go(to, by)
  return true
}

/** Into a folder shown in the list */
export function into(node: Item) {
  const v = state.view
  if (v.kind === 'trash' || node.kind !== 'folder') return
  if (v.kind === 'recent' || v.kind === 'find') return goTo(node)
  const role = v.kind === 'shared' && !v.trail.length ? (node.role === 'editor' ? 'editor' : 'viewer') : undefined
  return go({ ...v, trail: [...v.trail, { id: node.id, name: node.name }], ...(role && { role }) }, 'in')
}

/** The folder it's in (or, `itself`, the folder it is), from the path the server gave with it: in a space, from its top; shared, from
 *  what's shared */
function placeIn(n: Item, itself: boolean): View {
  const own = isMine(n), above = (n.path ?? []).slice(own ? 1 : 0).map((c) => ({ id: c.id, name: c.name_locked ? opened.get(c.name) ?? t('lockedName') : c.name }))
  const trail = itself ? [...above, { id: n.id, name: n.name }] : above
  return own ? { kind: 'space', space: n.space, trail } : { kind: 'shared', trail, role: n.role === 'editor' ? 'editor' : 'viewer' }
}
/** Where one found is, for a person */
export const placeText = (n: Item) => (n.path ? pathOf(placeIn(n, false)).join(' / ') : '')
/** Shown where it is: its folder, it picked there */
export async function showIn(n: Item) {
  await go(placeIn(n, false))
  set({ picked: new Set([n.id]) })
}

/** Where a node is (a favourite, say), and it picked there, a file: by its path, asked of the server if it didn't come with it (what's
 *  shared with the account: from what's shared; its owner's folders above that aren't told) */
export async function placeOf(node: Item): Promise<{ view: View; pick?: string }> {
  const got = node.path ? node : await files.get(node.id).catch(() => null)
  // (not to be had: what's shared, it alone)
  if (!got?.path) return { view: { kind: 'shared', trail: node.kind === 'folder' ? [{ id: node.id, name: node.name }] : [], role: node.role === 'editor' ? 'editor' : 'viewer' }, pick: node.id }
  return { view: placeIn({ ...node, path: got.path, role: node.role ?? got.role }, node.kind === 'folder'), pick: node.kind === 'file' ? node.id : undefined }
}
export async function goTo(node: Item) {
  const p = await placeOf(node)
  await go(p.view)
  if (p.pick) set({ picked: new Set([p.pick]) })
}

/** A path typed (“/My files/Papers/2026”): from a space's name (or Shared with me, the trash), else from where it is; a file at its
 *  end is picked in its folder. False: there's no such place (told) */
export async function goPath(text: string): Promise<boolean> {
  const parts = text.split('/').map((p) => p.trim()).filter(Boolean)
  const low = (s: string) => s.toLocaleLowerCase()
  const first = parts[0] ? low(parts[0]) : ''
  // (the space: by its name as shown, its own (files), or the app's name)
  const space = state.spaces.find((s) => [spaceName(s.space), s.space, s.space.slice(5)].some((n) => n && low(n) === first))
  let view: View, trail: Crumb[]
  if (!parts.length) return true
  if (first === low(t('trash'))) { await go({ kind: 'trash' }); return true }
  if (first === low(t('recent'))) { await go({ kind: 'recent' }); return true }
  if (first === low(t('shared'))) { view = { kind: 'shared', trail: [] }; trail = []; parts.shift() }
  else if (space) { view = { kind: 'space', space: space.space, trail: [] }; trail = []; parts.shift() }
  else if (!flat(state.view)) { view = state.view; trail = [...state.view.trail] }
  else { toast.error(t('pathNone', { name: parts[0]! })); return false }
  let pick: string | undefined
  try {
    for (const [k, part] of parts.entries()) {
      const there: Item[] = await named(view.kind === 'shared' && !trail.length ? await files.shared()
        : await listAll(trail.at(-1)?.id ?? folderOf({ ...view, trail: [] } as View) ?? undefined))
      const found: Item | undefined = there.find((n) => n.name === part) ?? there.find((n) => low(n.name) === low(part))
      if (!found || (found.kind === 'file' && k < parts.length - 1)) { toast.error(t('pathNone', { name: part })); return false }
      if (found.kind === 'file') { pick = found.id; break }
      if (view.kind === 'shared' && !trail.length) view = { ...view, role: found.role === 'editor' ? 'editor' : 'viewer' }
      trail.push({ id: found.id, name: found.name })
    }
  } catch (e) { toast.error(why(e)); return false }
  await go({ ...view, trail } as View)
  if (pick) set({ picked: new Set([pick]) })
  return true
}

export const pick = (ids: Set<string>) => set({ picked: ids })

// ---- what's done, each a step that can be undone (Ctrl+Z) and done again (Ctrl+Shift+Z, Ctrl+Y); deleting for good can't
type Step = { said: string; undo: () => Promise<unknown>; redo: () => Promise<unknown> }
let undos: Step[] = [], redos: Step[] = []
const stepsTold = new Set<() => void>()
let steps = { undo: 0, redo: 0 }
const tellSteps = () => { steps = { undo: undos.length, redo: redos.length }; for (const f of stepsTold) f() }
export const useSteps = () => useSyncExternalStore((f) => { stepsTold.add(f); return () => { stepsTold.delete(f) } }, () => steps)
/** Done now (said once it is), kept as a step; failed: said why, and the list as the server has it */
async function did(said: string, run: () => Promise<unknown>, undo: () => Promise<unknown>, o: { redo?: () => Promise<unknown>; /** (a dialog's: it says why itself) */ rethrow?: boolean } = {}): Promise<boolean> {
  try {
    await run()
    undos.push({ said, undo, redo: o.redo ?? run }); if (undos.length > 100) undos.shift()
    redos = []; tellSteps()
    toast(said)
    return true
  } catch (e) { if (o.rethrow) throw e; toast.error(why(e)); return false } finally { void refresh() }
}
export async function undo() {
  const step = undos.pop()
  if (!step) return
  tellSteps()
  try { await step.undo(); redos.push(step); toast(t('undone', { what: step.said })) } catch (e) { toast.error(why(e)) }
  tellSteps(); void refresh()
}
export async function redo() {
  const step = redos.pop()
  if (!step) return
  tellSteps()
  try { await step.redo(); undos.push(step); toast(t('redone', { what: step.said })) } catch (e) { toast.error(why(e)) }
  tellSteps(); void refresh()
}
/** Gone from the list at once (moved away, to the trash, restored): what's carried lands, and the rest close up, before the server's
 *  answered; if it says no, the list is as it says */
const goneNow = (ids: string[], picked = [...state.picked].filter((id) => !ids.includes(id))) => set({ nodes: state.nodes.filter((n) => !ids.includes(n.id)), picked: new Set(picked) })
/** A place at the side lit a moment: where something went */
export function flash(selector: string) {
  const el = document.querySelector<HTMLElement>(selector)
  if (!el) return
  el.classList.remove('corecat-flash'); void el.offsetWidth; el.classList.add('corecat-flash')
}

/** Where to move them, asked by corecat's dialog (the same in every app: My files, new folders made there), then moved */
export async function moveAsked(ns: Item[]) {
  const parents = new Set(ns.map((n) => n.parent)), where = parents.size === 1 ? [...parents][0] ?? undefined : undefined
  const to = await pickFolder({ title: ns.length === 1 ? t('moveTitle', { name: ns[0]!.name }) : t('moveTitleN', { n: String(ns.length) }), ok: t('move'), exclude: new Set(ns.map((n) => n.id)), not: where, start: ns[0]?.space === 'files' ? where : undefined })
  if (to) await moveInto(ns.map((n) => n.id), to.folder.id)
  else void refresh() // (folders may have been made, renamed or put in the trash in it, though nothing was moved)
}
/** A locked name, for corecat's dialogs (null: not opened here yet) */
export const nameOf = (n: Node) => opened.get(n.name) ?? null
/** And one changed there: locked as it's to be kept (the vault asked for, if it isn't open) */
export async function sealFor(n: Node, name: string): Promise<string> {
  const sealed = await nameFor({ ...n, name_locked: true }, name)
  opened.set(sealed, name)
  return sealed
}

/** Moved into a folder (dropped there, or from the dialog): those of the same name there get another */
export async function moveInto(all: string[], folder: string) {
  const ids = tops(all.map((id) => state.nodes.find((n) => n.id === id)).filter((n): n is Item => !!n)).map((n) => n.id)
  for (const id of all) if (!state.nodes.some((n) => n.id === id)) ids.push(id) // (one not in the list: a favourite)
  const from = new Map<string, string>()
  for (const id of ids) {
    const p = state.nodes.find((n) => n.id === id)?.parent ?? (await files.get(id).catch(() => null))?.parent
    if (id !== folder && p && p !== folder) from.set(id, p)
  }
  const going = [...from.keys()]
  if (!going.length) return
  if (state.view.kind !== 'find') goneNow(going.filter(() => folderOf() !== folder)) // (found, it's still found, elsewhere)
  await did(t('movedN', { n: String(going.length) }), async () => { for (const id of going) await files.move(id, folder, 'rename') },
    async () => { for (const id of going) await files.move(id, from.get(id)!, 'rename') })
}
// ---- one drive (corecat 1.6): the other apps point at files here (bibcat's attachments, pdfcat's shelf), each saying where
export type Use = { app: string; label: string; name: string }
/** Where those are used: each file's own, and for a folder, everything's in it */
export async function usesOf(ns: Item[]): Promise<{ uses: Use[]; total: number }> {
  let total = 0
  const uses: Use[] = []
  for (const n of ns) {
    if (n.kind === 'folder') { const u = await files.usedBy(n.id).catch(() => null); if (u) { total += u.total; uses.push(...u.uses.map((x) => ({ app: x.app, label: x.label, name: x.name }))) } }
    else { const own = n.uses ?? []; total += own.length; uses.push(...own.map((x) => ({ app: x.app, label: x.label, name: n.name }))) }
  }
  return { uses, total }
}
/** Those used elsewhere, going to the trash (or for good): told where, and asked. None: no question */
export async function askUsed(ns: Item[], forGood = false): Promise<boolean> {
  const { uses, total } = await usesOf(ns)
  if (!total) return true
  const lines = uses.slice(0, 6).map((u) => `${u.app}: ${u.label || u.name}`)
  return confirm({
    title: ns.length === 1 ? t('usedTitle', { name: ns[0]!.name }) : t('usedTitleN', { n: String(ns.length) }),
    text: [t(forGood ? 'usedTextForGood' : 'usedText'), ...lines, ...(total > lines.length ? [t('usedMore', { n: String(total - lines.length) })] : [])].join('\n'),
    ok: t(forGood ? 'purge' : 'remove'), danger: true,
  })
}

/** On their way to the trash: a list asked for before the server took them doesn't bring them back for a moment */
const leaving = new Set<string>()
/** To the trash. `next`: what's picked then (asked as they go, after any question): one, or none; left out, whatever else was */
export async function toTrash(all: string[], next?: () => string | null) {
  const there = () => all.map((id) => state.nodes.find((n) => n.id === id)).filter((n): n is Item => !!n)
  if (!(await askUsed(there()))) return
  const ids = tops(there()).map((n) => n.id) // (pressed twice while it was being asked: gone once)
  if (!ids.length) return
  const then = next?.()
  for (const id of ids) leaving.add(id)
  goneNow(ids, then === undefined ? undefined : then ? [then] : [])
  const gone = await did(t('removedN', { n: String(ids.length) }), async () => { for (const id of ids) await files.remove(id) }, async () => { for (const id of ids) await files.restore(id) })
  for (const id of ids) leaving.delete(id)
  if (gone) flash('#nav-trash')
}
/** Out of the trash, back where each was (the place at the side it went to lit) */
export async function restore(ns: Item[]) {
  const ids = ns.map((n) => n.id)
  goneNow(ids)
  if (await did(t('restoredN', { n: String(ids.length) }), async () => { for (const id of ids) await files.restore(id) }, async () => { for (const id of ids) await files.remove(id) }))
    for (const sp of new Set(ns.map((n) => n.space))) flash(sp === 'files' ? '#nav-files' : `#nav-${sp.replace('/', '-')}`)
}
export function rename(n: Item, name: string) {
  const was = n.name
  return did(t('renamed', { name }), async () => files.rename(n.id, await nameFor(n, name), n.name_locked), async () => files.rename(n.id, await nameFor(n, was), n.name_locked), { rethrow: true })
}
export async function makeFolder(name: string, parent: string | undefined) {
  let made: string | null = null
  await did(t('folderMade', { name }), async () => { if (made) await files.restore(made); else made = (await files.mkdir(name, { parent })).id }, () => files.remove(made!), { rethrow: true })
}
/** (each in `to`; found by a search: each where it is) */
export async function copy(ns: Item[], to: string | undefined) {
  let made: string[] = []
  await did(t('copied'), async () => { if (made.length) { for (const id of made) await files.restore(id) } else for (const n of ns) made.push((await files.copy(n.id, to ?? n.parent ?? undefined)).id) },
    async () => { for (const id of made) await files.remove(id) })
}
export async function restoreVersion(n: Item, object: string) {
  const now = n.object
  return did(t('versionRestored'), () => files.restoreVersion(n.id, object), async () => { if (now) await files.restoreVersion(n.id, now) })
}

let uploadIds = 0
const patchUpload = (id: number, p: Partial<Upload>) => set({ uploads: state.uploads.map((u) => (u.id === id ? { ...u, ...p } : u)) })

/** Files sent to the folder shown (or `to`), one after another; the list asked again as each lands */
export async function upload(list: File[], to: string | null = folderOf(), locked = false) {
  const k = locked ? await vaultKey() : null
  if (locked && !k) return
  const mine = list.map((f) => ({ id: ++uploadIds, name: f.name, stage: 'hash' as const, done: 0, all: f.size, stop: new AbortController(), folder: to, file: f }))
  set({ uploads: [...state.uploads.filter((u) => u.stage !== 'done'), ...mine.map(({ file: _, ...u }) => u)] })
  for (const u of mine) {
    if (u.stop.signal.aborted) continue
    try {
      await files.upload(u.file, { parent: to ?? undefined, signal: u.stop.signal, ...(k && { lock: { key: k } }), onProgress: (stage, done, all) => patchUpload(u.id, { stage, done, all }) })
      patchUpload(u.id, { stage: 'done', done: u.file.size, all: u.file.size })
      if (folderOf() === to) void refresh()
    } catch (e) {
      patchUpload(u.id, { stage: 'failed', error: u.stop.signal.aborted ? t('uploadCancel') : why(e) })
    }
  }
  void refresh()
}
export const clearUploads = () => set({ uploads: state.uploads.filter((u) => u.stage === 'hash' || u.stage === 'send') })

/** What the browser may show of a locked file, opened here: its type as it's given to the browser, from these only. A blob: address is
 *  this page's own origin, and the type is whatever the one who put the file there said (an editor of a shared folder, an app): a page,
 *  an SVG or an XML would be a page of dbcat's. All else: downloaded (the server does the same for what isn't locked: `opens`) */
const SHOWN = new Set(['application/pdf', 'image/jpeg', 'image/png', 'image/gif', 'image/webp', 'image/avif', 'image/bmp', 'image/x-icon',
  'audio/mpeg', 'audio/mp4', 'audio/aac', 'audio/wav', 'audio/flac', 'audio/ogg', 'audio/opus', 'audio/webm', 'video/mp4', 'video/webm', 'video/ogg', 'video/quicktime', 'video/x-matroska'])
const AS: Record<string, string> = { 'image/jpg': 'image/jpeg', 'image/vnd.microsoft.icon': 'image/x-icon', 'audio/mp3': 'audio/mpeg', 'audio/x-m4a': 'audio/mp4', 'audio/x-wav': 'audio/wav', 'audio/x-flac': 'audio/flac', 'video/x-m4v': 'video/mp4' }
const TEXTS = /^(text\/(plain|markdown|csv|tab-separated-values|css|javascript|x-[a-z0-9.+-]+|yaml|vtt)|application\/(json|yaml|x-yaml|toml|javascript|x-sh|x-tex|x-bibtex))$/
export function safeType(n: { type?: string | null }): string | null {
  const said = (n.type ?? '').split(';')[0]!.trim().toLowerCase(), type = AS[said] ?? said
  return SHOWN.has(type) ? type : TEXTS.test(type) && !/html|xml|svg/.test(type) ? 'text/plain;charset=utf-8' : null
}
/** What opens in a tab of its own; the rest only downloads */
export const openable = (n: Item) => n.kind === 'file' && (n.locked ? safeType(n) !== null : !!n.opens)

/** A file opened (shown by the browser: a PDF, a picture, a text) or downloaded, straight from the server by a signed address. A tab
 *  is opened at once, with the press, and sent there once the address comes: opened later, the browser takes it for a pop-up */
export async function openFile(node: Item, download = false, version?: string) {
  if (!openable(node)) download = true
  if (node.locked) return openLockedFile(node, download, version)
  const tab = download ? null : window.open('about:blank', '_blank')
  if (tab) tab.opener = null // (the file's page can't reach back to this one)
  try {
    const url = await files.url(node.id, { download, version })
    // (only ever the server connected, whatever the answer says)
    if (!hub.state.server || !/^https?:/.test(url) || new URL(url).origin !== new URL(hub.state.server).origin) throw new FilesError(0, 'not the server connected')
    if (tab) tab.location.href = url
    else save(url)
  } catch (e) {
    tab?.close()
    throw e
  }
}

/** A download from the server's address, this page left as it is: in a frame that isn't seen, not by going there (which the browser, and
 *  corecat's loading between pages, take for leaving the page). What's saved never loads in the frame; what does load is the server
 *  refusing it, or not reached: told. (A server at an http: address, which the page's CSP lets into no frame: a tab of its own, which
 *  the browser closes as the download starts) */
function save(url: string) {
  if (!url.startsWith('https:') && !__TEST__) return Object.assign(document.createElement('a'), { href: url, target: '_blank', rel: 'noopener noreferrer' }).click()
  const frame = Object.assign(document.createElement('iframe'), { src: url, hidden: true, referrerPolicy: 'no-referrer' })
  frame.onload = () => { frame.remove(); toast.error(t('downloadFailed')) }
  document.body.append(frame)
  setTimeout(() => frame.remove(), 10 * 60_000) // (long enough for a slow server to begin; once begun, it doesn't need the frame)
}

/** A locked file: the vault's key (asked), its bytes read straight from the server and opened here, block by block; then shown in a
 *  tab of its own, or saved under its name */
async function openLockedFile(node: Item, download: boolean, version?: string) {
  const k = await vaultKey()
  if (!k) return
  const busy = toast.loading(t('opening', { name: node.name }))
  try {
    const plain = await files.openLocked(node.id, k, undefined, { version })
    const url = URL.createObjectURL(new Blob([plain], { type: (!download && safeType(node)) || 'application/octet-stream' }))
    if (download) { const a = Object.assign(document.createElement('a'), { href: url, download: node.hidden ? 'file' : node.name }); a.click() }
    else window.open(url, '_blank', 'noopener')
    setTimeout(() => URL.revokeObjectURL(url), 60_000)
  } finally { toast.dismiss(busy) }
}

/** A locked file opened here, for the quick look: a blob: address, kept while the page is open (the same version). Its type only one
 *  that's safe at this page's origin, or an SVG's, which is only ever put in an <img> (nothing in it runs there) */
const lockedShown = new Map<string, Promise<string>>()
export function openLockedUrl(n: Item): Promise<string> {
  const k = `${n.id} ${n.object ?? n.changed}`
  if (!lockedShown.has(k)) {
    const made = (async () => { const key = await vaultKey(); if (!key) throw new FilesError(0, 'vault'); return URL.createObjectURL(new Blob([await files.openLocked(n.id, key)], { type: safeType(n) ?? (shownAs(n) === 'image' && /svg/i.test(`${n.type} ${n.name.split('.').pop()}`) ? 'image/svg+xml' : 'application/octet-stream') })) })()
    lockedShown.set(k, made); made.catch(() => lockedShown.delete(k))
  }
  return lockedShown.get(k)!
}

/** Locked with the vault: a file's bytes made a locked version of it (the server drops its plain ones), its name locked too; a
 *  folder's name, and all in it, one by one. Unlocked: the other way. Each a step to undo */
async function lockOne(n: Item, on: boolean, k: VaultKey) {
  if (n.kind === 'folder') {
    await files.rename(n.id, on ? await sealName(k, n.name) : n.name, on)
    for (const c of await named(await listAll(n.id))) if (!!c.locked !== on || !!c.name_locked !== on) await lockOne(c, on, k)
    return
  }
  const bytes = on ? await (await fetch(await files.url(n.id))).blob() : await files.openLocked(n.id, k)
  // (content and name in one step: locked, the name goes sealed with it; opened, the plain name comes back with it)
  await files.upload(bytes, { replace: n.id, name: n.name, type: n.type, ...(on && { lock: { key: k } }) })
}
export async function lock(all: Item[], on: boolean) {
  const ns = tops(all) // (never one twice: what's in a folder is locked with it)
  const k = await vaultKey()
  if (!k) return
  const busy = toast.loading(t(on ? 'locking' : 'unlocking'))
  try {
    await did(t(on ? 'lockedN' : 'unlockedN', { n: String(ns.length) }), async () => { for (const n of ns) await lockOne(n, on, k) }, async () => { for (const n of ns) await lockOne({ ...n, locked: on, name_locked: on }, !on, k) })
  } finally { toast.dismiss(busy) }
}

/** Where a file or folder is, for a person: its space and the folders down to it ("My files / Papers"); one shared, what's shared */
export async function whereIs(n: Item): Promise<string> {
  const { view } = await placeOf(n)
  const path = pathOf(view)
  return (n.kind === 'folder' && view.kind === 'space' && path.length > 1 ? path.slice(0, -1) : path).join(' / ')
}
/** What else there is to say of it, for its owner: who it's shared with, its links (nothing: not theirs to see) */
export async function sharedWith(n: Item): Promise<{ people: string[]; links: number } | null> {
  if (!hub.state.user || n.owner !== hub.state.user.id) return null
  const [people, links] = await Promise.all([files.shares(n.id).catch(() => []), n.locked ? [] : files.links(n.id).catch(() => [])])
  return { people: people.map((p) => p.name || p.username), links: links.length }
}

/** What's in a folder, for a look (nothing done there): folders first, by name */
export async function peek(folder: Item): Promise<Item[]> {
  const all = await named(await listAll(folder.id))
  return all.sort((a, b) => (a.kind === b.kind ? a.name.localeCompare(b.name) : a.kind === 'folder' ? -1 : 1))
}

/** A file's address to show it (a picture, a video, a PDF in the grid or the quick look): for 10 minutes, not counted as its use
 *  (`preview`: corecat leaves such out of Recent), kept a while for the same version */
const shownAt = new Map<string, { url: Promise<string>; until: number }>()
export function previewUrl(n: Item): Promise<string> {
  const k = `${n.id} ${n.object ?? n.changed}`, now = Date.now(), kept = shownAt.get(k)
  if (kept && kept.until > now) return kept.url
  const url = files.url(n.id, { preview: true })
  shownAt.set(k, { url, until: now + 8 * 60_000 })
  url.catch(() => shownAt.delete(k))
  return url
}
/** What can be shown of a file: a picture, a video, a PDF, a text; else nothing */
export function shownAs(n: Item): 'image' | 'video' | 'audio' | 'pdf' | 'text' | 'zip' | null {
  if (n.kind !== 'file') return null
  const type = n.type ?? '', ext = n.name.split('.').pop()?.toLowerCase() ?? ''
  if (/^image\/(png|jpeg|gif|webp|avif|svg\+xml|bmp|x-icon|vnd\.microsoft\.icon)$/.test(type) || ['png', 'jpg', 'jpeg', 'gif', 'webp', 'avif', 'svg', 'bmp', 'ico'].includes(ext)) return 'image'
  if (/^video\/(mp4|webm|ogg|quicktime)$/.test(type) || ['mp4', 'm4v', 'webm', 'ogv', 'mov'].includes(ext)) return 'video'
  if (type.startsWith('audio/') || ['mp3', 'm4a', 'aac', 'wav', 'ogg', 'oga', 'opus', 'flac'].includes(ext)) return 'audio'
  if (type === 'application/pdf' || ext === 'pdf') return 'pdf'
  if (ext === 'zip' || (type === 'application/zip' && !['docx', 'xlsx', 'pptx', 'hwpx', 'odt', 'ods', 'odp', 'epub', 'jar', 'apk'].includes(ext))) return 'zip'
  if (type.startsWith('text/') || /json|xml|javascript|yaml|toml/.test(type) || ['txt', 'md', 'csv', 'tsv', 'log', 'json', 'xml', 'yaml', 'yml', 'toml', 'ini', 'py', 'js', 'ts', 'tsx', 'jsx', 'css', 'html', 'sh', 'c', 'h', 'cpp', 'rs', 'go', 'java', 'tex', 'bib', 'srt', 'vtt'].includes(ext)) return 'text'
  return null
}
/** A file's small picture for the grid: the server's (a picture made small, a PDF's first page: Node.thumb says there's one; never a
 *  locked file's) */
const thumbs = new Map<string, Promise<string | null>>()
export function thumbOf(n: Item & { thumb?: boolean }): Promise<string | null> | null {
  if (!n.thumb || n.locked) return null
  const key = `${n.id} ${n.object ?? n.changed}`
  if (!thumbs.has(key)) thumbs.set(key, files.url(n.id, { thumb: true }).catch(() => null))
  return thumbs.get(key)!
}
