// dbcat's page, as bibcat's: the side (the places, the favourites, each app's space, the account) and, beside it, the place shown: its
// path at the top with what can be done there, and what's in it, as a list or a grid. Files dropped on it are uploaded there; the
// uploads under way are at the bottom right. The mouse's Back and Forward buttons go between the places it's been (none before: up);
// on a phone the system's Back and a swipe from the left do the same.
import type { MenuItem } from '@corecat/ui/components/action-menu'
import { Button } from '@corecat/ui/components/button'
import { confirm, ConfirmHost } from '@corecat/ui/components/confirm'
import { Drawer } from '@corecat/ui/components/drawer'
import { Loading } from '@corecat/ui/components/loading'
import { ScrollArea } from '@corecat/ui/components/scroll-area'
import { Toaster } from '@corecat/ui/components/toaster'
import { Tooltips } from '@corecat/ui/components/tooltips'
import { useBack } from '@corecat/ui/lib/back'
import { isKey, isTyping } from '@corecat/ui/lib/keys'
import { transitions } from '@corecat/ui/motion'
import { cn } from 'cn'
import { ArrowUp, CheckCheck, ChevronDown, Download, FolderInput, FolderPlus, MoreHorizontal, SquareCheck, Redo2, Undo2, LayoutGrid, List, Menu, RefreshCw, Trash2, Upload, X } from 'lucide-react'
import { animate, AnimatePresence, motion, useMotionValue, type AnimationPlaybackControls } from 'motion/react'
import { useEffect, useMemo, useRef, useState } from 'react'
import { toast } from 'sonner'
import { item, pressed } from './commands'
import { useCompact } from './compact'
import { NodeShareDialog } from '@corecat/ui/share'
import { nodeShares } from '@corecat/client/files'
import { DriveHost } from '@corecat/ui/drive'
import { LinkDialog, NameDialog, VersionsDialog } from './dialogs'
import { FileList, sorted, type Sort } from './FileList'
import { connect, startHub, useConn } from './hub'
import { bytes, currentLang, t, useLang } from './i18n'
import { Logo } from './icons'
import { useKept } from './kept'
import { useLast } from './last'
import { Mailbox, MailProvider } from './mail'
import { Path } from './Path'
import { askAbout as askAboutIn, DbcatCommand, useAskable } from './ask'
import { usePageViews } from './views'
import { QuickLook } from './QuickLook'
import { ButtonMenu } from '@corecat/ui/components/button-menu'
import { VaultDialog } from '@corecat/ui/components/vault-dialog'
import { SearchBox } from './Search'
import { Sidebar } from './Sidebar'
import { askUsed, canWrite, pathOf, clearUploads, flat, found, hasKey, isMine, mayEdit, search, showIn, lock, moveAsked, nameOf, vaultKey, copy, files, folderOf, into, isStarred, makeFolder, moveInto, now, openable, openFile, pick, redo, refresh, rename as renameNode, restore, sealFor, star, step, toTrash, undo, up, upload, useSteps, useStore, viewKey, why, type Item } from './store'
import { useSwipe } from './swipe'

export function App() {
  useLang() // (all of it drawn anew in another language)
  const conn = useConn(), { absent } = useStore(), compact = useCompact(), [drawer, setDrawer] = useState(false), [swipes, setSwipes] = useState(false)
  useEffect(() => { void startHub() }, [])
  const connected = !!conn.hub.server && !!conn.hub.user
  useEffect(() => { if (connected) void refresh('side') }, [connected, conn.hub.user?.id])
  // (back to the page: asked again, as another browser or an app may have changed something)
  useEffect(() => {
    const again = () => { if (connected && document.visibilityState === 'visible') void refresh() }
    addEventListener('focus', again); document.addEventListener('visibilitychange', again)
    return () => { removeEventListener('focus', again); document.removeEventListener('visibilitychange', again) }
  }, [connected])
  useEffect(() => { if (!compact) setDrawer(false) }, [compact])
  if (!conn.loaded) return <Loading cover label="dbcat" />
  return (
    <MailProvider>
    <div className="flex h-dvh overflow-hidden">
      {!compact && <aside className="w-60 shrink-0 border-r"><Sidebar connected={connected} /></aside>}
      {compact && <Drawer open={drawer} onOpen={swipes ? undefined : () => setDrawer(true)} onClose={() => setDrawer(false)} label={t('menu')}>{() => <Sidebar connected={connected} onPicked={() => setDrawer(false)} />}</Drawer>}
      <main className="flex min-w-0 flex-1 flex-col">
        {connected && !absent ? <Browser compact={compact} drawer={drawer} onDrawer={setDrawer} onSwipes={setSwipes} /> : (
          <>
            {compact && <header className="flex h-12 shrink-0 items-center border-b px-3"><Button variant="ghost" size="icon" aria-label={t('menu')} onClick={() => setDrawer(true)}><Menu /></Button></header>}
            {connected && absent ? <Absent key={absent} why={absent} /> : <Welcome hub={conn.hub.hub} />}
          </>
        )}
      </main>
      <Uploads />
      <Mailbox />
      <VaultDialog lang={currentLang()} />
      <DriveHost files={files} lang={currentLang()} nameOf={nameOf} sealName={sealFor} />
      <Toaster /><Tooltips /><ConfirmHost lang={currentLang()} />
    </div>
    </MailProvider>
  )
}

function Welcome({ hub }: { hub: boolean }) {
  return (
    <motion.div initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} transition={transitions.base} className="m-auto grid max-w-md gap-4 p-8 text-center" id="welcome">
      <Logo className="text-primary mx-auto size-14" />
      <h1 className="text-xl font-semibold">{t('connectTitle')}</h1>
      <p className="text-muted-foreground break-keep">{hub ? t('connectText') : t('noHub')}</p>
      {hub && <Button className="justify-self-center" onClick={connect} id="connect">{t('connect')}</Button>}
    </motion.div>
  )
}

/** Connected to a server that has no dbcat (one not updated yet), or where it's turned off: said, in place of all that needs it */
function Absent({ why }: { why: 'none' | 'off' }) {
  const { loading } = useStore()
  return (
    <motion.div initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} transition={transitions.base} className="m-auto grid max-w-md gap-4 p-8 text-center" id="absent" data-why={why}>
      <Logo className="text-primary mx-auto size-14" />
      <h1 className="text-xl font-semibold text-balance break-keep">{t(why === 'off' ? 'offTitle' : 'absentTitle')}</h1>
      <p className="text-muted-foreground text-balance break-keep">{t(why === 'off' ? 'offText' : 'absentText')}</p>
      <Button className="justify-self-center" onClick={() => void refresh('side')} disabled={loading} id="try-again">{t('tryAgain')}</Button>
    </motion.div>
  )
}

/** Refresh: its arrows turn while the server is asked; done, they don't stop where they are but turn on, slowing, to where they began */
function RefreshButton({ busy, onClick }: { busy: boolean; onClick: () => void }) {
  const turn = useMotionValue(0), going = useRef<AnimationPlaybackControls | null>(null)
  useEffect(() => {
    going.current?.stop()
    if (busy) going.current = animate(turn, turn.get() + 360 * 100, { duration: 0.9 * 100, ease: 'linear' })
    else {
      const at = turn.get(), home = Math.ceil(at / 360) * 360
      if (home !== at) going.current = animate(turn, home, { duration: Math.max(0.35, ((home - at) / 360) * 1.1), ease: [0.22, 1, 0.36, 1] })
    }
  }, [busy])
  return (
    <Button size="icon-sm" variant="ghost" title={`${t('refresh')} (Shift+R)`} aria-label={t('refresh')} id="refresh" data-busy={busy || undefined} onClick={onClick}>
      <motion.span style={{ rotate: turn }} className="grid place-items-center"><RefreshCw /></motion.span>
    </Button>
  )
}

function Browser({ compact, drawer, onDrawer, onSwipes }: { compact: boolean; drawer: boolean; onDrawer: (open: boolean) => void; /** a finger swept rightward is this page's own now: the side isn't pulled out by it */ onSwipes: (own: boolean) => void }) {
  const s = useStore(), steps = useSteps(), v = s.view, writable = canWrite(v), inTrash = v.kind === 'trash'
  const [naming, setNaming] = useState<{ title: string; start: string; save: (n: string) => Promise<void> } | null>(null)
  const [versions, setVersions] = useState<Item | null>(null)
  const [sharing, setSharing] = useState<Item | null>(null), [linking, setLinking] = useState<Item | null>(null)
  const field = useRef<HTMLInputElement>(null), [searching, setSearching] = useState(false), finding = v.kind === 'find'
  const [dropping, setDropping] = useState(false), [editingPath, setEditingPath] = useState(false)
  const shareBackend = useMemo(() => nodeShares(files, sharing?.id ?? ''), [sharing?.id])
  // (what each dialog shows while it fades out: the last it was opened with)
  const namingShown = useLast(naming), sharingShown = useLast(sharing)
  const [sortKept, setSortKept] = useKept<string>('order', 'name up'), [view, setView] = useKept<'list' | 'grid'>('view', 'list')
  // (the trash's own, by the time left: elsewhere there's none, and the order chosen there stays)
  const [soonKept, setSoonKept] = useKept<'' | 'up' | 'down'>('order-trash', ''), shownTrash = s.shownView.kind === 'trash'
  const sort: Sort = shownTrash && soonKept ? { by: 'goes', down: soonKept === 'down' } : { by: sortKept.split(' ')[0] as Sort['by'], down: sortKept.endsWith('down') }
  const pickerRef = useRef<HTMLInputElement>(null), lockNext = useRef(false)
  /** Files picked to upload (`locked`: with the vault) */
  const pickFiles = (locked: boolean) => { lockNext.current = locked; pickerRef.current?.click() }
  const fail = (e: unknown) => toast.error(why(e))
  const run = (fn: () => Promise<unknown>, said?: string) => () => void fn().then(() => { if (said) toast(said); void refresh() }, fail)
  // (what's shown is of the place it was asked for: till the new one's come, the old one stays, and then they slide)
  const nodes = useMemo(() => sorted(s.nodes, sort), [s.nodes, sortKept, sort.by, sort.down])
  const picked = nodes.filter((n) => s.picked.has(n.id)), pickedOne = picked.length === 1 ? picked[0]! : null
  // (a phone picking: held, or Select pressed; × or another place leaves it)
  const [selectMode, setSelectMode] = useState(false), selecting = compact && (selectMode || s.picked.size > 0)
  const stopSelecting = () => { setSelectMode(false); pick(new Set()) }
  useEffect(() => { setSelectMode(false) }, [s.shown, compact])

  // The quick look: of the one picked, following it as the arrows pick another; Space (or ×, Escape) closes it
  const [lookId, setLookId] = useState<string | null>(null), looking = lookId !== null
  // (on a phone it's looked at without being picked: a tap there picks only once something's held)
  const [lookInfo, setLookInfo] = useState(false)
  const lookAt = (n: Item, info = false) => { if (!compact) pick(new Set([n.id])); setLookInfo(info); setLookId(n.id) }
  const setLooking = (on: boolean) => { if (!on) setLookId(null) }
  // (the one picked, at once: not the one before for a moment, which may be gone)
  const lookNow = looking && !compact && s.picked.size === 1 ? [...s.picked][0]! : lookId
  const lookNode = lookNow ? nodes.find((x) => x.id === lookNow) ?? null : null
  // To the trash; the one looked at among them: the next is picked and looked at (none after it: the one before; none at all: closed)
  const seen = useRef({ nodes, lookNow })
  seen.current = { nodes, lookNow }
  const trash = (ids: string[]) => {
    const next = () => {
      const { nodes, lookNow } = seen.current, at = nodes.findIndex((n) => n.id === lookNow), stays = (n: Item) => !ids.includes(n.id)
      const to = nodes.slice(at + 1).find(stays) ?? nodes.slice(0, at).findLast(stays)
      // (the keys go on from there)
      if (to) document.querySelector<HTMLElement>('#list [data-place=here] [role=listbox]')?.focus({ preventScroll: true })
      else (document.activeElement as HTMLElement | null)?.blur()
      return to?.id ?? null
    }
    void toTrash(ids, lookNow && ids.includes(lookNow) ? next : undefined)
  }
  useEffect(() => { if (looking && !compact) { if (s.picked.size === 1) setLookId([...s.picked][0]!); else setLookId(null) } }, [s.picked])
  useEffect(() => { setLookId(null) }, [s.shown])
  const open = (n: Item) => { if (inTrash) return; if (n.kind === 'folder') void into(n); else lookAt(n) }
  const rename = (n: Item) => setNaming({ title: t('rename'), start: n.name, save: (name) => renameNode(n, name).then(() => {}) })
  const newFolder = () => setNaming({ title: t('newFolder'), start: t('newFolderName', { n: String(100 + Math.floor(Math.random() * 900)) }), save: (name) => makeFolder(name, folderOf() ?? undefined) })
  const purge = (ns: Item[]) => void askUsed(ns, true).then((yes) => yes && confirm({ title: ns.length === 1 ? t('purgeTitle', { name: ns[0]!.name }) : t('purgeTitleN', { n: String(ns.length) }), text: t('purgeText'), ok: t('purge'), danger: true }))
    .then((yes) => { if (yes) run(async () => { for (const n of ns) await files.purge(n.id) })() })
  const emptyTrash = () => void askUsed(s.nodes, true).then((yes) => yes && confirm({ title: t('emptyTrashTitle', { n: String(s.nodes.length) }), text: t('purgeText'), ok: t('emptyTrash'), danger: true }))
    .then((yes) => { if (yes) run(async () => { for (const n of now().nodes) await files.purge(n.id) }, t('trashEmptied'))() })
  /** From the search to the first found, the keys going on from there (a phone: only its keyboard put away) */
  const toFound = async () => {
    if (compact) return field.current?.blur()
    if (now().loading) await found()
    requestAnimationFrame(() => {
      const first = seen.current.nodes[0]
      if (!first || now().view.kind !== 'find') return
      document.querySelector<HTMLElement>('#list [data-place=here] [role=listbox]')?.focus({ preventScroll: true })
      pick(new Set([first.id]))
    })
  }
  const all = () => pick(new Set(nodes.map((n) => n.id)))
  const stars = s.stars !== null
  // Asking askcat about those picked, or the one in Quick look: the command window opened about them (corecat 1.13; askcat's cat, at
  // the bottom right, opens it too, about what's picked or the place open). None when askcat isn't on the server: no menu row
  const askable = useAskable()
  // (askcat's page view tools: open, show, search, sort, list or grid, pick; as the person would, here)
  usePageViews({ sort: (by, down) => { setSoonKept(''); setSortKept(`${by} ${down ? 'down' : 'up'}`) }, view: setView, look: (id) => { pick(new Set([id])); setLookId(id) } })
  const askAbout = (ns: Item[]) => askAboutIn(ns, flat(v) ? null : pathOf(v))

  /** What can be done with those picked (or the one a menu's opened on) */
  const menu = (ids: Set<string>): MenuItem[][] => {
    const ns = nodes.filter((n) => ids.has(n.id)), n = ns.length === 1 ? ns[0]! : null, some = ns.length > 0
    // (the shared order, csw-studio's 07: open and look | change | share and arrange | the trash, alone; Select all is the empty space's)
    if (inTrash) return [[item('info', n ? () => lookAt(n, true) : undefined)], [item('restore', some ? () => void restore(ns) : undefined)], [item('purge', some ? () => purge(ns) : undefined)]]
    // (found by a search, they may be from anywhere: what's done to them all, only if it may be to each)
    const mine = v.kind === 'space' || (finding && ns.every(isMine)), edit = writable || (finding && ns.every(mayEdit)), copied = !finding || ns.every((x) => isMine(x) || !!x.path?.length)
    const filesOnly = some && ns.every((x) => x.kind === 'file'), starredAll = some && ns.every(isStarred)
    const sharing = mine && n ? [item('share', () => setSharing(n)), ...(!n.locked ? [item('link', () => setLinking(n))] : [])] : []
    return [
      n ? [...(n.kind === 'folder' ? [item('openFolder', () => void into(n)), item('open', () => lookAt(n))] : [item('open', () => lookAt(n))]), ...(finding ? [item('showIn', () => void showIn(n))] : []), ...(n.kind === 'file' ? [item('download', () => void openFile(n, true).catch(fail)), ...(openable(n) ? [item('openTab', () => void openFile(n).catch(fail))] : [])] : []), item('info', () => lookAt(n, true))] : [],
      askable && some ? [item('ask', () => askAbout(ns))] : [],
      !edit || !some ? [] : [
        ...(n ? [item('rename', () => rename(n))] : []),
        ...(filesOnly && copied ? [item('copy', () => void copy(ns, folderOf() ?? undefined))] : []),
        ...(mine ? [ns.every((x) => (x.kind === 'file' ? x.locked : x.name_locked)) ? item('unlock', () => void lock(ns, false)) : item('lock', () => void lock(ns.filter((x) => !(x.kind === 'file' ? x.locked : x.name_locked)), true))] : []),
      ],
      [
        // (Share ▸: with accounts, a link; one only, as a locked file has: that row)
        ...(sharing.length > 1 ? [{ ...item('shareMenu'), items: sharing }] : sharing),
        ...(mine && some ? [item('moveTo', () => void moveAsked(ns))] : []),
        ...(stars && some ? [starredAll ? item('unstar', () => void star(ns, false)) : item('star', () => void star(ns.filter((x) => !isStarred(x)), true))] : []),
      ],
      mine && some ? [item('remove', () => trash(ns.map((x) => x.id)))] : [],
    ]
  }
  /** What can be done with the place itself (a right click where there's nothing) */
  const placeMenu = (): MenuItem[][] => [
    [view === 'grid' ? item('asList', () => setView('list')) : item('asGrid', () => setView('grid')), item('refresh', () => void refresh()), ...(s.nodes.some((n) => n.hidden) && !hasKey() ? [item('showLocked', () => void vaultKey())] : [])],
    writable ? [item('newFolder', newFolder), item('upload', () => pickFiles(false)), ...(v.kind === 'space' ? [item('uploadLocked', () => pickFiles(true))] : [])] : [],
    [item('selectAll', nodes.length ? all : undefined)],
  ]

  // Keys, as the menus say (a dialog or a menu open has its own, askcat's window too, wherever the focus is; typing, the field's)
  useEffect(() => {
    const key = (e: KeyboardEvent) => {
      // (an Escape that closed a question or a menu was that one's: it's closed by now, and what's under it stays as it was)
      if (e.key === 'Escape' && e.defaultPrevented) return
      if (document.querySelector('[role=dialog][data-state=open], [role=alertdialog][data-state=open], [role=menu][data-state=open], [data-drawer], [data-command-box]:not([data-pinned])')) return
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'l') { e.preventDefault(); return setEditingPath(true) }
      if (pressed(e, 'search') || (e.key === '/' && !isTyping(e.target) && !e.ctrlKey && !e.metaKey && !e.altKey)) { e.preventDefault(); field.current?.focus(); field.current?.select(); return }
      if (isTyping(e.target) || (e.target as Element | null)?.closest?.('[data-ask-box]')) return
      const go_ = (fn: () => void) => { e.preventDefault(); fn() }
      if (looking && (e.key === ' ' || e.key === 'Escape')) return go_(() => setLooking(false))
      if (looking && pressed(e, 'info')) return go_(() => (inTrash ? setLooking(false) : setLookInfo(!lookInfo)))
      if (pressed(e, 'undo')) return go_(() => void undo())
      if (pressed(e, 'redo')) return go_(() => void redo())
      if ((e.altKey && e.key === 'ArrowUp') || (e.key === 'Backspace' && !e.altKey && !e.ctrlKey)) return go_(() => void up())
      if (e.altKey && (e.key === 'ArrowLeft' || e.key === 'ArrowRight')) return go_(() => void step(e.key === 'ArrowLeft' ? 'back' : 'forth'))
      if (pressed(e, 'selectAll')) return go_(all)
      if (pressed(e, 'refresh')) return go_(() => void refresh())
      if (e.key === 'Escape' && picked.length) return go_(() => pick(new Set()))
      if (e.key === 'Escape' && finding) return go_(() => search(''))
      if (inTrash) {
        if (pressed(e, 'restore') && picked.length) go_(() => void restore(picked))
        else if (pressed(e, 'purge') && picked.length) go_(() => purge(picked))
        else if (pressed(e, 'info') && picked.length === 1) go_(() => lookAt(picked[0]!, true))
        return
      }
      if (writable && pressed(e, 'newFolder')) return go_(newFolder)
      // (locked only by its owner: not in what's shared with one)
      if (v.kind === 'space' && pressed(e, 'uploadLocked')) return go_(() => pickFiles(true))
      if (writable && pressed(e, 'upload')) return go_(() => pickFiles(false))
      if (!picked.length) return
      // (Versions: not in the menu, in Info; its key as before, where the menu had it)
      const one = picked.length === 1 ? picked[0]! : null
      if (one?.kind === 'file' && one.versions && (writable || (finding && mayEdit(one))) && pressed(e, 'versions')) return go_(() => setVersions(one))
      // (one picked: what its menu has; several: what's done to all of them at once)
      const items = menu(s.picked).flat().flatMap((i) => [i, ...(i.items ?? [])])
      const hit = items.find((i) => i.run && i.key && (isKey(e, i.key) || (i.destructive && e.key === 'Delete')))
      if (hit) go_(hit.run!)
    }
    window.addEventListener('keydown', key, { capture: false })
    return () => window.removeEventListener('keydown', key)
  })
  // The mouse's Back and Forward buttons: where it's been (none before: up), not the browser's (this page would be left)
  useEffect(() => {
    const press = (e: MouseEvent) => {
      if (e.button !== 3 && e.button !== 4) return
      e.preventDefault()
      if (e.type === 'mouseup') step(e.button === 3 ? 'back' : 'forth')
    }
    window.addEventListener('mousedown', press); window.addEventListener('mouseup', press)
    return () => { window.removeEventListener('mousedown', press); window.removeEventListener('mouseup', press) }
  }, [])
  // A touch screen of any width (and a narrow window): the system's Back, each thing its own step (corecat's useBack: a menu or dialog
  // open first, then whatever was opened last): the quick look, what's picked, each folder or place gone to; the side's is the drawer's
  // own. With none of them, dbcat is left. A swipe from the left does the last two, with nothing over the page
  const depth = Math.min(40, s.back.length || (flat(v) ? 0 : v.trail.length)), deeper = depth > 0
  // (what was searched for is one of the places gone to; its box open with nothing written yet, a step of its own)
  useBack(compact, depth, () => { field.current?.blur(); void step('back') })
  useBack(compact, searching && !finding, () => field.current?.blur())
  useBack(compact, selectMode || s.picked.size > 0, stopSelecting)
  useBack(compact, looking, () => setLooking(false))
  useSwipe(compact && !drawer && !looking && (selecting || deeper), () => (selecting ? stopSelecting() : void step('back')))
  // (one finger, one thing: the side is pulled out only where a swipe has nothing of these to do, and what's looked at scrolls sideways itself)
  const own = looking || selecting || deeper
  useEffect(() => { onSwipes(own); return () => onSwipes(false) }, [own])
  // Files dropped anywhere on it: uploaded where it is
  useEffect(() => {
    const over = (e: DragEvent) => { if (e.dataTransfer?.types.includes('Files') && canWrite()) { e.preventDefault(); setDropping(true) } }
    const leave = (e: DragEvent) => { if (!e.relatedTarget) setDropping(false) }
    const drop = (e: DragEvent) => {
      setDropping(false)
      const list = [...(e.dataTransfer?.files ?? [])]
      if (!list.length || !canWrite()) return
      e.preventDefault()
      void upload(list)
    }
    window.addEventListener('dragover', over); window.addEventListener('dragleave', leave); window.addEventListener('drop', drop)
    return () => { window.removeEventListener('dragover', over); window.removeEventListener('dragleave', leave); window.removeEventListener('drop', drop) }
  }, [])

  // (what an empty place says: of the place shown, which, while another's asked for, is still the one left: it fades out as it was)
  const sv = s.shownView, svWritable = canWrite(sv)
  const emptyText = sv.kind === 'trash' ? t('trashIsEmpty') : sv.kind === 'recent' ? t('recentNone') : sv.kind === 'find' ? t('findNone', { text: sv.text.trim() }) : sv.kind === 'shared' && !sv.trail.length ? t('emptyShared') : svWritable ? t('empty') : t('emptyHere')
  const empty = (
    <div className="m-auto flex max-w-sm flex-col items-center gap-3 p-10 text-center" id="list-empty">
      {!s.shown ? null : <>
        {sv.kind === 'trash' ? <Trash2 className="text-muted-foreground/60 size-10 stroke-[1.4]" /> : <Logo className="text-primary/70 size-12" />}
        <p className="text-muted-foreground text-sm [text-wrap:balance] break-keep whitespace-pre-line">{emptyText}</p>
        {svWritable && <Button size="sm" variant="outline" onClick={() => pickFiles(false)}><Upload />{t('upload')}</Button>}
      </>}
    </div>
  )
  const where = flat(v) ? t(v.kind) : v.trail.at(-1)?.name ?? (v.kind === 'shared' ? t('shared') : t('myFiles'))

  return (
    <div className="relative flex min-h-0 flex-1 flex-col">
      {/* (a phone picking (held, or Select): how many, all of them, and what's most done with them as buttons (download, move, to the
          trash), the rest in More; × leaves it) */}
      <AnimatePresence>
        {selecting && (
          <motion.div key="picked" initial={{ opacity: 0, y: -8 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, y: -8 }} transition={transitions.fast} id="picked-bar"
            className="bg-background absolute inset-x-0 top-0 z-20 flex h-12 items-center gap-0.5 border-b px-1.5">
            <Button size="icon" variant="ghost" id="picked-close" aria-label={t('close')} onClick={stopSelecting}><X /></Button>
            <span className="min-w-0 flex-1 truncate text-sm font-medium" id="picked-count">{t('selectedN', { n: String(s.picked.size) })}</span>
            <Button size="icon" variant="ghost" id="picked-all" aria-label={t('selectAll')} title={t('selectAll')} onClick={all}><CheckCheck /></Button>
            {pickedOne?.kind === 'file' && !inTrash && <Button size="icon" variant="ghost" id="picked-download" aria-label={t('download')} onClick={() => void openFile(pickedOne, true).catch(fail)}><Download /></Button>}
            {(v.kind === 'space' || (finding && picked.every(isMine))) && <Button size="icon" variant="ghost" id="picked-move" aria-label={t('moveTo')} disabled={!picked.length} onClick={() => void moveAsked(picked)}><FolderInput /></Button>}
            {(v.kind === 'space' || (finding && picked.every(isMine))) && <Button size="icon" variant="ghost" id="picked-trash" aria-label={t('remove')} disabled={!picked.length} onClick={() => { void toTrash(picked.map((x) => x.id)); stopSelecting() }}><Trash2 /></Button>}
            <ButtonMenu label={t('more')} items={menu(s.picked)}>
              <Button size="icon" variant="ghost" aria-label={t('more')} id="picked-more" disabled={!picked.length}><MoreHorizontal /></Button>
            </ButtonMenu>
          </motion.div>
        )}
      </AnimatePresence>
      <header id="head" data-compact={compact || undefined} data-searching={(compact && searching) || undefined} className="flex h-12 shrink-0 items-center gap-1 border-b px-3">
        {compact && <Button variant="ghost" size="icon" aria-label={t('menu')} onClick={() => onDrawer(true)}><Menu /></Button>}
        <Button size="icon-sm" variant="ghost" id="up" aria-label={t('up')} title={`${t('up')} (Alt+↑)`} disabled={flat(v) || !v.trail.length} onClick={() => void up()}><ArrowUp /></Button>
        <Path view={v} editing={editingPath} onEditing={setEditingPath} />
        <SearchBox text={finding ? v.text : ''} onText={search} field={field} onOpen={setSearching} onDone={toFound} />
        {!compact && <motion.span layout="position" className="flex">
          <Button size="icon-sm" variant="ghost" id="undo" aria-label={t('undo')} title={`${t('undo')} (Ctrl+Z)`} disabled={!steps.undo} onClick={() => void undo()}><Undo2 /></Button>
          <Button size="icon-sm" variant="ghost" id="redo" aria-label={t('redo')} title={`${t('redo')} (Ctrl+Shift+Z)`} disabled={!steps.redo} onClick={() => void redo()}><Redo2 /></Button>
        </motion.span>}
        {compact && nodes.length > 0 && !inTrash && <Button size="icon-sm" variant="ghost" id="select" aria-label={t('select')} title={t('select')} onClick={() => setSelectMode(true)}><SquareCheck /></Button>}
        {!compact && <RefreshButton busy={s.loading} onClick={() => void refresh()} />}
        {!compact && <Button size="icon-sm" variant="ghost" id="view" aria-label={t(view === 'grid' ? 'viewList' : 'viewGrid')} title={t(view === 'grid' ? 'viewList' : 'viewGrid')} onClick={() => setView(view === 'grid' ? 'list' : 'grid')}>
          <AnimatePresence initial={false} mode="popLayout">
            <motion.span key={view} initial={{ opacity: 0, scale: 0.6, rotate: -45 }} animate={{ opacity: 1, scale: 1, rotate: 0 }} exit={{ opacity: 0, scale: 0.6, rotate: 45 }} transition={transitions.fast} className="grid place-items-center">{view === 'grid' ? <List /> : <LayoutGrid />}</motion.span>
          </AnimatePresence>
        </Button>}
        {/* (a phone has no room for these, with the search: under More there, as bibcat's) */}
        {compact && (
          <ButtonMenu label={t('more')} items={[view === 'grid' ? item('asList', () => setView('list')) : item('asGrid', () => setView('grid')), item('refresh', () => void refresh()), item('undo', steps.undo ? () => void undo() : undefined), item('redo', steps.redo ? () => void redo() : undefined)]}>
            <Button size="icon-sm" variant="ghost" id="head-more" aria-label={t('more')}><MoreHorizontal /></Button>
          </ButtonMenu>
        )}
        <AnimatePresence initial={false} mode="popLayout">
          {writable && (
            <motion.span key="new" layout initial={{ opacity: 0, scale: 0.9 }} animate={{ opacity: 1, scale: 1 }} exit={{ opacity: 0, scale: 0.9 }} transition={transitions.fast}>
              <Button size="sm" variant="ghost" id="new-folder" title={`${t('newFolder')} (Shift+N)`} onClick={newFolder} className="max-sm:px-2"><FolderPlus /><span className="max-sm:sr-only">{t('newFolder')}</span></Button>
            </motion.span>
          )}
        </AnimatePresence>
        {/* (Upload, or in the trash, Empty the trash: the one button, its colour and words going from one to the other) */}
        <AnimatePresence initial={false} mode="popLayout">
          {(writable || inTrash) && (
            <motion.button
              key="main" type="button" layout id={inTrash ? 'empty-trash' : 'upload'} data-main-action={inTrash ? 'empty' : 'upload'} title={inTrash ? undefined : `${t('upload')} (U)`}
              initial={{ opacity: 0, scale: 0.9 }} animate={{ opacity: 1, scale: 1 }} exit={{ opacity: 0, scale: 0.9 }} transition={transitions.fast}
              disabled={inTrash && !s.nodes.length} onClick={() => (inTrash ? emptyTrash() : pickerRef.current?.click())}
              className={cn('ml-1 flex h-8 shrink-0 items-center gap-1.5 overflow-hidden rounded-md px-3 text-sm font-medium whitespace-nowrap transition-[background-color,color,border-color,opacity] duration-300 outline-none disabled:opacity-50',
                inTrash ? 'text-destructive hover:bg-destructive/10 border-destructive/40 border bg-transparent' : 'bg-action text-primary-foreground hover:bg-action-hover border border-transparent shadow-xs')}
            >
              <AnimatePresence mode="popLayout" initial={false}>
                <motion.span key={inTrash ? 'empty' : 'upload'} initial={{ opacity: 0, filter: 'blur(2px)' }} animate={{ opacity: 1, filter: 'blur(0px)' }} exit={{ opacity: 0, filter: 'blur(2px)' }} transition={transitions.fast} className="flex items-center gap-1.5">
                  {inTrash ? <Trash2 className="size-4" /> : <Upload className="size-4" />}<span className="max-sm:sr-only">{t(inTrash ? 'emptyTrash' : 'upload')}</span>
                </motion.span>
              </AnimatePresence>
            </motion.button>
          )}
        </AnimatePresence>
        <input ref={pickerRef} type="file" multiple hidden id="upload-input" onChange={(e) => { const l = [...(e.target.files ?? [])]; e.target.value = ''; if (l.length) void upload(l, undefined, lockNext.current); lockNext.current = false }} />
      </header>
      <FileList
        nodes={nodes} place={s.shown} way={s.way} grid={view === 'grid'} compact={compact} picked={s.picked} onPick={pick} sort={sort} trash={shownTrash}
        onSort={(to) => { const way = to.down ? 'down' : 'up'; if (to.by === 'goes') return setSoonKept(way); setSoonKept(''); setSortKept(`${to.by} ${way}`) }}
        onOpen={open} onDownload={(n) => void openFile(n, true).catch(fail)} selecting={selecting} menu={menu} placeMenu={placeMenu} movable={(writable && v.kind === 'space') || finding} finding={s.shownView.kind === 'find' ? s.shownView.text : null}
        onDrop={(ids, on) => (finding && !nodes.every((n) => isMine(n) || !ids.includes(n.id)) ? void toast.error(t('errNotAllowed')) : on.kind === 'trash' ? trash(ids) : void moveInto(ids, on.id))}
        empty={empty} error={s.error ? <p className="text-destructive p-4 text-sm" id="list-error">{s.error}</p> : null}
      />
      <AnimatePresence initial={false}>
        {finding && s.more && nodes.length > 0 && <motion.p key="more" id="find-more" initial={{ opacity: 0, height: 0 }} animate={{ opacity: 1, height: 'auto' }} exit={{ opacity: 0, height: 0 }} transition={transitions.base} className="text-muted-foreground shrink-0 overflow-hidden border-t px-4 text-xs leading-8">{t('findMore', { n: String(nodes.length) })}</motion.p>}
      </AnimatePresence>
      <div aria-hidden id="drop-here" data-on={dropping || undefined} className={cn('border-primary/60 bg-primary/5 pointer-events-none absolute inset-2 z-30 grid place-items-center rounded-xl border-2 border-dashed transition-opacity duration-200', dropping ? 'opacity-100' : 'opacity-0')}>
        <p className="bg-card rounded-full px-4 py-2 text-sm font-medium shadow">{t('dropHere', { where })}</p>
      </div>
      <QuickLook node={lookNode} compact={compact} info={lookInfo || inTrash} onInfo={setLookInfo} onClose={() => setLooking(false)} onVersions={setVersions}
        onAsk={askable && lookNode && !lookNode.trashed && !(lookNode.kind === 'file' && lookNode.locked) ? () => askAbout([lookNode]) : undefined} />
      <DbcatCommand />
      <NameDialog open={!!naming} title={namingShown?.title ?? ''} start={namingShown?.start ?? ''} onClose={() => setNaming(null)} onSave={(n) => naming!.save(n)} />
      <VersionsDialog node={versions} onClose={() => setVersions(null)} />
      {/* (corecat's, as tabcat's and bibcat's: people found as their name's typed, their photos, roles; shared at once) */}
      <NodeShareDialog open={!!sharing} onClose={() => setSharing(null)} name={sharingShown?.name ?? ''} lang={currentLang()} words={{ 'node.title': t('shareTitle') }} backend={shareBackend} onChange={() => void refresh()} />
      <LinkDialog node={linking} onClose={() => { setLinking(null); void refresh() }} />
    </div>
  )
}

/** The uploads under way, at the bottom right: as wide as names need (wrapped, never sideways); folded to its heading if asked */
function Uploads() {
  const s = useStore(), [folded, setFolded] = useState(false)
  const busy = s.uploads.filter((u) => u.stage === 'hash' || u.stage === 'send'), done = s.uploads.filter((u) => u.stage === 'done').length
  const sent = s.uploads.reduce((sum, u) => sum + (u.stage === 'done' ? u.all : u.done), 0), whole = s.uploads.reduce((sum, u) => sum + u.all, 0)
  return (
    <AnimatePresence>
      {s.uploads.length > 0 && (
        <motion.section
          key="uploads" initial={{ opacity: 0, y: 16 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, y: 16 }} transition={transitions.base}
          className="bg-popover fixed right-4 bottom-4 z-40 flex w-[min(26rem,calc(100vw-2rem))] flex-col overflow-hidden rounded-lg border shadow-lg" id="uploads" aria-label={t('uploads')} data-folded={folded || undefined}
        >
          <header className="flex items-center gap-1 px-1.5 py-1.5 text-sm font-medium">
            <button type="button" id="uploads-fold" aria-expanded={!folded} onClick={() => setFolded(!folded)} className="hover:bg-accent/70 flex min-w-0 flex-1 items-center gap-2 rounded-md px-2 py-1 text-left transition-colors">
              <span className="min-w-0 flex-1 truncate">{busy.length ? t('uploadsBusy', { n: String(busy.length) }) : t('uploadsDone', { n: String(done), all: String(s.uploads.length) })}</span>
              {folded && busy.length > 0 && <span className="text-muted-foreground text-xs tabular-nums">{bytes(sent)} / {bytes(whole)}</span>}
              <ChevronDown className={cn('text-muted-foreground ease-out-soft size-4 shrink-0 transition-[rotate] duration-300', folded && 'rotate-180')} />
            </button>
            {!busy.length && <Button size="icon-xs" variant="ghost" aria-label={t('close')} title={t('close')} onClick={clearUploads}><X /></Button>}
          </header>
          <AnimatePresence initial={false}>
            {!folded && (
              <motion.div key="list" initial={{ height: 0, opacity: 0 }} animate={{ height: 'auto', opacity: 1 }} exit={{ height: 0, opacity: 0 }} transition={transitions.base} className="overflow-hidden border-t">
                <ScrollArea slim className="max-h-72">
                  <ul className="text-sm">
                    <AnimatePresence initial={false}>
                      {s.uploads.map((u) => (
                        <motion.li key={u.id} layout="position" initial={{ opacity: 0, height: 0 }} animate={{ opacity: 1, height: 'auto' }} exit={{ opacity: 0, height: 0 }} transition={transitions.base} className="overflow-hidden" data-upload={u.name} data-stage={u.stage}>
                          <div className="grid gap-1 px-3 py-2">
                            <div className="flex items-start gap-2">
                              <span className="min-w-0 flex-1 break-all">{u.name}</span>
                              {(u.stage === 'hash' || u.stage === 'send') && <Button size="icon-xs" variant="ghost" className="-my-0.5" aria-label={t('uploadCancel')} title={t('uploadCancel')} onClick={() => u.stop.abort()}><X /></Button>}
                            </div>
                            <div className="bg-foreground/10 h-1 overflow-hidden rounded-full"><div className={cn('h-full rounded-full transition-[width] duration-300', u.stage === 'failed' ? 'bg-destructive' : 'bg-primary')} style={{ width: `${u.stage === 'done' ? 100 : u.all ? (u.done / u.all) * 100 : 0}%` }} /></div>
                            <span className={cn('text-xs break-words', u.stage === 'failed' ? 'text-destructive' : 'text-muted-foreground')}>
                              {u.stage === 'hash' ? t('uploadHash') : u.stage === 'send' ? t('uploadSend', { done: bytes(u.done), all: bytes(u.all) }) : u.stage === 'done' ? t('uploadDone') : t('uploadFailed', { why: u.error ?? '' })}
                            </span>
                          </div>
                        </motion.li>
                      ))}
                    </AnimatePresence>
                  </ul>
                </ScrollArea>
              </motion.div>
            )}
          </AnimatePresence>
        </motion.section>
      )}
    </AnimatePresence>
  )
}
