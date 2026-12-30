// A quick look (Space, as a Mac's): the file picked, shown big in a panel beside it (a picture, a video or a song, a PDF's pages, a
// text; else its kind's picture and what it is). The arrow keys go on picking in the list; the panel slides to the one picked then,
// and what it shows fades into the next (as pdfcat's page preview does). Close (×) at its top, Open and Download at its bottom. A
// locked file is opened here with the vault's key. On a phone it's a sheet over the page.
import { Button } from '@corecat/ui/components/button'
import { ScrollArea } from '@corecat/ui/components/scroll-area'
import { Spinner } from '@corecat/ui/components/spinner'
import { transitions } from '@corecat/ui/motion'
import { cn } from 'cn'
import { ChevronRight, Download, ExternalLink, Folder, Info, KeyRound, X } from 'lucide-react'
import { AnimatePresence, motion } from 'motion/react'
import { useEffect, useLayoutEffect, useRef, useState } from 'react'
import { toast } from 'sonner'
import { AskButton } from './ask'
import { IconOf, sizeOf, typeOf } from './FileList'
import { bytes, full, t, timeLeft, when } from './i18n'
import { factsOf, type Fact } from './meta'
import { hasShape, learnShape, shapeKept, type Shape } from './shape'
import { listZip, readerOf, treeOf, type Branch } from './zip'
import { hasKey, openable, openFile, openLockedUrl, peek, previewUrl, files, sharedWith, shownAs, usesOf, vaultKey, whereIs, why, type Item, type Use } from './store'

const MARGIN = 12
const CHROME = 44 + 48 + 2 // (the header, the footer, the border: what's around the content)
const LEAST = 320 // (as narrow as the buttons fit in)
type Size = { width: number; height: number }
type Box = Size & { x: number; y: number }

/** As big as there's room for, in the proportions of what's shown: not past its own size, never too small for the buttons (then it's
 *  whole in the middle, with room around it) */
function fitted({ w, h, own }: Shape, room: Size): Size {
  const most = { w: room.width - 2, h: room.height - CHROME }, ratio = w / h
  const width = Math.max(Math.min(LEAST, most.w), Math.min(most.w, most.h * ratio, own ? w : Infinity))
  const height = Math.min(most.h, Math.max(120, Math.min(width / ratio, own ? Math.max(h, LEAST) : Infinity)))
  return { width: width + 2, height: height + CHROME }
}

/** Where the panel goes: in a grid, beside the one picked, where there's more room; in a list, just right of the longest name shown
 *  (where there's no room there, at the list's right), level with its file. On a phone, over the page. `sized`: how much of the room
 *  it takes */
function placeFor(id: string, compact: boolean, sized: (room: Size) => Size): Box {
  if (compact) return { x: MARGIN, y: MARGIN, width: innerWidth - 2 * MARGIN, height: innerHeight - 2 * MARGIN }
  const here = document.querySelector<HTMLElement>('#list [data-place=here]'), el = here?.querySelector<HTMLElement>(`[data-item="${CSS.escape(id)}"]`)
  const area = document.querySelector<HTMLElement>('#list')?.getBoundingClientRect() ?? new DOMRect(0, 0, innerWidth, innerHeight)
  const high = Math.min(660, innerHeight - 2 * MARGIN), cell = el?.getBoundingClientRect() ?? area
  const row = !!el && cell.width > area.width * 0.6 // (a list's row)
  if (row) {
    // (each name's end, with its marks; the widest of those in sight; those far from it have nothing in them)
    const ends = [...(here?.querySelectorAll<HTMLElement>('[data-long-row=near] [data-item]') ?? [])].flatMap((r) => {
      const b = r.getBoundingClientRect()
      if (b.bottom < area.top || b.top > area.bottom) return []
      const name = r.querySelector<HTMLElement>('[data-cell=name]') ?? r, parts = [...name.querySelectorAll<HTMLElement>('.fades-out, [data-mark]')]
      return parts.map((x) => { if (!x.classList.contains('fades-out')) return x.getBoundingClientRect().right; const range = document.createRange(); range.selectNodeContents(x); return Math.min(range.getBoundingClientRect().right, x.getBoundingClientRect().right) })
    })
    const from = Math.max(area.left + 80, ...ends) + 20
    const { width, height } = sized({ width: Math.min(620, Math.max(360, Math.min(area.right - MARGIN - from, innerWidth * 0.45))), height: high })
    const x = from + width <= area.right - MARGIN ? from : area.right - width - MARGIN
    return { x, y: Math.max(MARGIN, Math.min(innerHeight - MARGIN - height, cell.top - 6)), width, height }
  }
  const { width, height } = sized({ width: Math.min(560, Math.max(320, innerWidth * 0.42)), height: high }), right = innerWidth - cell.right - 2 * MARGIN, left = cell.left - 2 * MARGIN
  const x = right >= width || right >= left ? cell.right + MARGIN : Math.max(MARGIN, cell.left - MARGIN - width)
  const y = Math.max(MARGIN, Math.min(innerHeight - MARGIN - height, cell.top + cell.height / 2 - height / 2))
  return { x: Math.min(x, innerWidth - MARGIN - width), y, width, height }
}

export function QuickLook({ node, compact, info, onInfo, onClose, onVersions, onAsk }: { node: Item | null; compact: boolean; /** what it is, rather than what's in it */ info: boolean; onInfo: (on: boolean) => void; onClose: () => void; /** its earlier versions' window (Info's "Show"; none: not shown) */ onVersions?: (n: Item) => void; /** askcat asked about it, the box by this button (none: no askcat here, or it can't be: locked, in the trash) */ onAsk?: (at: HTMLElement) => void }) {
  // (its place is found anew each time it opens: closed, the old one is forgotten, and it opens at the new file's, not sliding from there)
  const [box, setBox] = useState<Box | null>(null)
  // (a picture, a video, a PDF: the panel takes its shape. Till that's known (a moment), it isn't opened yet, or stays the size it was
  // for the one before; longer than that, it's as any other's, and glides to its shape once it comes)
  const shaped = !!node && !compact && !info && hasShape(node) && (!node.locked || hasKey()), of = shaped ? `${node.id} ${node.object ?? node.changed}` : ''
  const [told, setTold] = useState<{ of: string; shape: Shape | null } | null>(null)
  const shape = !shaped ? null : shapeKept(node) ?? (told?.of === of ? told.shape : undefined)
  useEffect(() => {
    if (!node || !of || shapeKept(node)?.own) return
    let on = true
    const late = setTimeout(() => setTold((was) => (was?.of === of ? was : { of, shape: null })), 250)
    void learnShape(node, (s) => { if (on) { clearTimeout(late); setTold({ of, shape: s }) } })
    return () => { on = false; clearTimeout(late) }
  }, [of])
  const place = (was: Box | null) => {
    if (!node) return null
    if (shape === undefined) return was && placeFor(node.id, compact, (room) => ({ width: Math.min(was.width, room.width), height: Math.min(was.height, room.height) }))
    return placeFor(node.id, compact, (room) => (shape ? fitted(shape, room) : room))
  }
  const latest = useRef(place)
  latest.current = place
  useLayoutEffect(() => { setBox(place) }, [node?.id, compact, shape === undefined, shape?.w, shape?.h, shape?.own])
  useEffect(() => {
    if (!node) return
    const again = () => setBox((was) => latest.current(was))
    // (the rows may still be closing up over one just gone: level with its file once they have)
    const settled = setTimeout(again, 450)
    addEventListener('resize', again)
    return () => { clearTimeout(settled); removeEventListener('resize', again) }
  }, [node?.id, compact])
  return (
    <AnimatePresence>
      {node && box && (
        <motion.section
          key="look" id="quick-look" aria-label={node.name} role="dialog" aria-modal={false}
          initial={{ opacity: 0, scale: 0.96, ...box }} animate={{ opacity: 1, scale: 1, ...box }} exit={{ opacity: 0, scale: 0.96, transition: { duration: 0.18, ease: 'easeOut' } }}
          transition={{ default: transitions.move, opacity: transitions.fast, scale: transitions.fast }}
          className="bg-popover fixed top-0 left-0 z-50 flex flex-col overflow-hidden rounded-xl border shadow-2xl"
        >
          <header className="flex h-11 shrink-0 items-center gap-2 border-b pr-1.5 pl-3.5">
            <IconOf n={node} className="size-4 shrink-0" />
            <AnimatePresence initial={false} mode="popLayout">
              <motion.span key={node.id} initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }} transition={transitions.fast} className="min-w-0 flex-1 truncate text-sm font-medium" id="quick-look-name">{node.name}</motion.span>
            </AnimatePresence>
            {/* (in the trash, only what it is: the server gives nothing of what's in it till it's restored) */}
            {onAsk && <AskButton id="quick-look-ask" onClick={onAsk} />}
            {!node.trashed && <Button size="icon-sm" variant="ghost" id="quick-look-info" aria-pressed={info} aria-label={t('info')} title={`${t('info')} (I)`} onClick={() => onInfo(!info)} className={cn(info && 'bg-selected text-primary')}><Info /></Button>}
            <Button size="icon-sm" variant="ghost" id="quick-look-close" aria-label={t('close')} title={`${t('close')} (Space)`} onClick={onClose}><X /></Button>
          </header>
          <div className="relative min-h-0 flex-1" id="quick-look-content">
            <AnimatePresence initial={false}>
              <motion.div key={`${node.id} ${info ? 'info' : 'look'}`} initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }} transition={transitions.base} className="absolute inset-0 flex flex-col">
                {info ? <About n={node} onVersions={onVersions} /> : <Shown key={node.object} n={node} compact={compact} />}
              </motion.div>
            </AnimatePresence>
          </div>
          <footer className="flex h-12 shrink-0 items-center gap-2 border-t px-3">
            <span className="text-muted-foreground min-w-0 flex-1 truncate text-xs">{node.kind === 'file' ? `${typeOf(node)} · ${bytes(node.size ?? 0)} · ${when(node.changed)}` : [t('folder'), sizeOf(node) ?? '', when(node.changed)].filter(Boolean).join(' · ')}</span>
            {node.kind === 'file' && !node.trashed && <Button size="sm" variant="outline" id="quick-look-download" onClick={() => void openFile(node, true).catch((e) => toast.error(why(e)))}><Download />{t('download')}</Button>}
            {node.kind === 'file' && !node.trashed && openable(node) && <Button size="sm" id="quick-look-open" onClick={() => void openFile(node).catch((e) => toast.error(why(e)))}><ExternalLink />{t('open')}</Button>}
          </footer>
        </motion.section>
      )}
    </AnimatePresence>
  )
}

/** What's being read, then shown: the spinner (if it takes a moment) fades out, and it fades in after. There at once (read before):
 *  no spinner and no fade of its own, it comes with the panel. `children`: given what to call once there's something to see */
function Comes({ of, children }: { of: string; children: (ready: () => void) => React.ReactNode }) {
  const began = useRef(performance.now()), [after, setAfter] = useState<number | null>(null)
  const ready = useRef(() => setAfter((was) => was ?? performance.now() - began.current)).current
  const there = after !== null
  return (
    <>
      <AnimatePresence>
        {!there && <motion.div key="wait" data-look-wait initial={{ opacity: 0 }} animate={{ opacity: 1, transition: { ...transitions.fast, delay: 0.15 } }} exit={{ opacity: 0, transition: transitions.fast }} className="pointer-events-none absolute inset-0 grid place-items-center"><Spinner className="size-6" /></motion.div>}
      </AnimatePresence>
      <motion.div data-look-shown={there ? of : undefined} initial={{ opacity: 0 }} animate={{ opacity: there ? 1 : 0 }} transition={there && after < 100 ? { duration: 0 } : { ...transitions.base, delay: (after ?? 0) > 150 ? 0.14 : 0 }} className="absolute inset-0 flex flex-col">
        {children(ready)}
      </motion.div>
    </>
  )
}
/** Told once it's drawn (its panel's to fade in then) */
function useReady(ready: () => void, is: boolean) { useLayoutEffect(() => { if (is) ready() }, [is]) }
type Loads = { /** there's something to see */ ready: () => void }

/** What's shown of it */
function Shown({ n, compact }: { n: Item; compact: boolean }) {
  const as = n.kind === 'file' ? shownAs(n) : null
  const [url, setUrl] = useState<string | null>(null), [err, setErr] = useState(''), [needKey, setNeedKey] = useState(false)
  useEffect(() => {
    let on = true
    setUrl(null); setErr(''); setNeedKey(false)
    if (!as) return
    if (n.locked) {
      if (!hasKey()) { setNeedKey(true); return }
      void openLockedUrl(n).then((u) => { if (on) setUrl(u) }, (e) => { if (on) setErr(why(e)) })
    } else void previewUrl(n).then((u) => { if (on) setUrl(u) }, (e) => { if (on) setErr(why(e)) })
    return () => { on = false }
  }, [n.id, n.object, needKey])
  if (n.kind === 'folder') return <Comes of={n.id}>{(ready) => <Inside folder={n} ready={ready} />}</Comes>
  if (!as) return <Plain n={n} text={t('noPreview')} />
  if (needKey) return <Plain n={n} text={t('lockedPreview')}><Button size="sm" variant="outline" className="mt-2" onClick={() => void vaultKey().then((k) => { if (k) setNeedKey(false) })}><KeyRound />{t('showLocked')}</Button></Plain>
  if (err) return <Plain n={n} text={err} />
  if (as === 'audio' && url) return <Plain n={n}><audio src={url} controls className="mt-3 w-64" /></Plain>
  const broken = () => setErr(t('noPreview'))
  return (
    <Comes of={n.id}>
      {(ready) => !url ? null
        : as === 'image' ? <div className={cn('absolute', compact ? 'inset-3' : 'inset-0')}><img src={url} alt={n.name} onLoad={ready} onError={broken} className={cn('absolute inset-0 m-auto max-h-full max-w-full object-contain', compact && 'rounded-sm')} /></div>
        : as === 'video' ? <div className="absolute inset-0 bg-black/90"><video src={url} controls playsInline preload="metadata" onLoadedMetadata={ready} onError={broken} className="absolute inset-0 m-auto max-h-full max-w-full" /></div>
        : as === 'pdf' ? <Pages url={url} shape={shapeKept(n)} ready={ready} />
        : as === 'zip' ? <Zip url={url} n={n} ready={ready} />
        : <Text url={url} ready={ready} />}
    </Comes>
  )
}

function Plain({ n, text, children }: { n: Item; text?: string; children?: React.ReactNode }) {
  return (
    <div className="m-auto flex max-w-xs flex-col items-center gap-2 p-6 text-center">
      {children && n.kind === 'folder' ? children : <IconOf n={n} className="size-20 stroke-[1.1]" />}
      <p className="text-sm font-medium break-all">{n.name}</p>
      {text && <p className="text-muted-foreground text-xs break-keep">{text}</p>}
      {n.kind === 'file' && children}
    </div>
  )
}

/** A folder's look: what's in it, as dbcat lists it, only to see (nothing picked, opened or changed here) */
function Inside({ folder, ready }: { folder: Item } & Loads) {
  const [list, setList] = useState<Item[] | null>(null), [err, setErr] = useState('')
  useEffect(() => { let on = true; void peek(folder).then((l) => { if (on) setList(l) }, (e) => { if (on) setErr(why(e)) }); return () => { on = false } }, [folder.id, folder.changed])
  useReady(ready, !!list || !!err)
  if (err) return <Plain n={folder} text={err} />
  if (!list) return null
  if (!list.length) return <Plain n={folder} text={t('emptyHere')}><Folder className="text-primary size-20 stroke-[1.1]" /></Plain>
  return (
    <ScrollArea className="flex-1" label={folder.name}>
      <ul className="flex flex-col py-1.5" id="quick-look-folder" aria-label={folder.name}>
        {list.map((n) => (
          <li key={n.id}
            data-peek={n.name} className="mx-1.5 flex items-center gap-2.5 rounded-md px-2.5 py-1.5 text-sm select-none">
            <IconOf n={n} className="size-4 shrink-0" />
            <span className={cn('min-w-0 flex-1 truncate', n.hidden && 'text-muted-foreground italic')}>{n.name}</span>
            <span className="text-muted-foreground shrink-0 text-xs tabular-nums">{n.kind === 'file' ? bytes(n.size ?? 0) : ''}</span>
            <span className="text-muted-foreground w-24 shrink-0 text-right text-xs tabular-nums">{when(n.changed)}</span>
          </li>
        ))}
      </ul>
    </ScrollArea>
  )
}

/** A zip: what's in it, as a tree (its list only, read from its end; nothing unpacked), each folder pressed to open or fold */
function Zip({ url, n, ready }: { url: string; n: Item } & Loads) {
  const [tree, setTree] = useState<{ roots: Branch[]; total: number } | null>(null), [err, setErr] = useState(false), [open, setOpen] = useState<Set<string>>(new Set())
  useEffect(() => {
    let on = true
    void listZip(readerOf(url, n.size ?? 0)).then(({ entries, total }) => {
      if (!on) return
      const roots = treeOf(entries)
      // (one folder holding everything: opened; a few: all the top ones)
      setOpen(new Set(roots.filter((b) => b.folder).length <= 2 ? roots.filter((b) => b.folder).map((b) => b.path) : []))
      setTree({ roots, total })
    }, () => { if (on) setErr(true) })
    return () => { on = false }
  }, [url])
  useReady(ready, !!tree || err)
  if (err) return <Plain n={n} text={t('zipOdd')} />
  if (!tree) return null
  const toggle = (path: string) => setOpen((s) => { const x = new Set(s); if (x.has(path)) x.delete(path); else x.add(path); return x })
  const rows = (bs: Branch[], depth: number): React.ReactNode => bs.map((b) => (
    <li key={b.path} data-zip={b.path}>
      <div className={cn('flex items-center gap-2 rounded-md py-1 pr-2.5 text-sm transition-colors duration-200', b.folder && 'hover:bg-accent/60 cursor-default')} style={{ paddingLeft: 8 + depth * 16 }} onClick={b.folder ? () => toggle(b.path) : undefined}>
        <ChevronRight className={cn('text-muted-foreground ease-out-soft size-3.5 shrink-0 transition-[rotate] duration-300', !b.folder && 'invisible', open.has(b.path) && 'rotate-90')} />
        <IconOf n={{ kind: b.folder ? 'folder' : 'file', name: b.name, type: '' }} className="size-4 shrink-0" />
        <span className="max-w-[28rem] flex-1 truncate" title={b.name}>{b.name}</span>
        {!b.folder && <span className="text-muted-foreground shrink-0 text-xs tabular-nums">{bytes(b.size)}</span>}
      </div>
      <AnimatePresence initial={false}>
        {b.folder && open.has(b.path) && b.kids.length > 0 && (
          <motion.ul key="kids" initial={{ opacity: 0, height: 0 }} animate={{ opacity: 1, height: 'auto' }} exit={{ opacity: 0, height: 0 }} transition={transitions.base} className="overflow-hidden">{rows(b.kids, depth + 1)}</motion.ul>
        )}
      </AnimatePresence>
    </li>
  ))
  return (
    <ScrollArea className="flex-1" label={n.name} sideways>
      {/* (as wide as its deepest names need: scrolled sideways, not cut to nothing) */}
      <ul id="quick-look-zip" aria-label={n.name} className="w-max min-w-full p-1.5">{rows(tree.roots, 0)}</ul>
    </ScrollArea>
  )
}

/** What a file or folder is: its kind, size, dates, where it is, whose it is, who else sees it, whether it's locked, its versions, where
 *  else its content is; then what it says of itself (a picture's size and how it was taken, a PDF's pages and author, a song's length) */
function About({ n, onVersions }: { n: Item; onVersions?: (n: Item) => void }) {
  const [where, setWhere] = useState(''), [seen, setSeen] = useState<{ people: string[]; links: number } | null>(null), [facts, setFacts] = useState<Fact[] | null>(null), [inside, setInside] = useState<{ count: number; size: number } | null>(null)
  const [also, setAlso] = useState<string[]>([]), [used, setUsed] = useState<{ uses: Use[]; total: number } | null>(null)
  useEffect(() => {
    let on = true
    const as = n.kind === 'file' && !n.locked && !n.trashed ? shownAs(n) : null
    setWhere(''); setSeen(null); setInside(null); setFacts(as && as !== 'text' ? null : [])
    setAlso([]); setUsed(null)
    void usesOf([n]).then((u) => { if (on) setUsed(u) }, () => {})
    void Promise.all((n.also ?? []).slice(0, 8).map((a) => files.get(a.node).then((x) => (x.name_locked ? t('lockedName') : x.name), () => null))).then((xs) => { if (on) setAlso(xs.filter((x): x is string => !!x)) })
    void whereIs(n).then((w) => { if (on) setWhere(w) }, () => {})
    if (!n.trashed) void sharedWith(n).then((x) => { if (on) setSeen(x) }, () => {})
    if (n.kind === 'folder' && !n.trashed) void peek(n).then((l) => { if (on) setInside({ count: l.length, size: l.reduce((s, x) => s + (x.size ?? 0), 0) }) }, () => {})
    if (as && as !== 'text') void previewUrl(n).then((u) => factsOf(as, u, n.size ?? 0)).then((f) => { if (on) setFacts(f) }, () => { if (on) setFacts([]) })
    return () => { on = false }
  }, [n.id, n.object, n.changed])
  const rows: [string, React.ReactNode][] = [
    [t('type'), n.kind === 'folder' ? t('folder') : typeOf(n)],
    ...(n.kind === 'file' ? [[t('size'), `${bytes(n.size ?? 0)} (${(n.size ?? 0).toLocaleString()} B)`] as [string, string]] : inside ? [[t('inside'), t('insideN', { n: String(inside.count), size: sizeOf(n) ?? bytes(inside.size) })] as [string, string]] : n.size != null ? [[t('size'), bytes(n.size)] as [string, string]] : []),
    [t('where'), where || '…'],
    [t('changed'), full(n.changed)], [t('made'), full(n.made)],
    ...(n.trashed ? [[t('trashedAt'), full(n.trashed)] as [string, string]] : []),
    ...(n.trashed && n.goes ? [[t('timeLeft'), `${timeLeft(n.goes)} (${full(n.goes)})`] as [string, string]] : []),
    [t('from'), n.from ?? t('you')],
    ...(seen ? [[t('isShared'), seen.people.length ? seen.people.join(', ') : t('noOne')] as [string, string], [t('link'), seen.links ? String(seen.links) : t('none')] as [string, string]] : []),
    [t('locked'), n.locked || n.name_locked ? t('yes') : t('no')],
    // (their window, from here: the menu hasn't it, V has)
    ...(n.kind === 'file' && n.versions ? [[t('versions'), <span key="versions" className="flex items-baseline gap-2">{String(n.versions)}{onVersions && !n.trashed && <button type="button" id="quick-look-versions" className="text-primary hover:underline" onClick={() => onVersions(n)}>{t('showVersions')}</button>}</span>] as [string, React.ReactNode]] : []),
    ...(also.length ? [[t('alsoAt'), also.join(', ')] as [string, string]] : []),
    ...(used && used.total ? [[t('usedIn'), <span key="used" className="flex flex-col gap-0.5" id="quick-look-used">{used.uses.slice(0, 12).map((u, k) => <span key={k}><span className="text-muted-foreground">{u.app}</span> {u.label || u.name}</span>)}{used.total > 12 && <span className="text-muted-foreground">{t('usedMore', { n: String(used.total - 12) })}</span>}</span>] as [string, React.ReactNode]] : []),
    ...(n.sha256 ? [['SHA-256', <span key="sha" className="font-mono text-xs break-all select-all">{n.sha256}</span>] as [string, React.ReactNode]] : []),
  ]
  return (
    <ScrollArea className="flex-1" label={t('info')}>
      <div className="flex flex-col gap-4 p-4" id="quick-look-about">
        <div className="flex items-center gap-3"><IconOf n={n} className="size-9 shrink-0 stroke-[1.4]" /><p className="min-w-0 text-sm font-medium break-all select-text">{n.name}</p></div>
        <dl className="grid grid-cols-[auto_minmax(0,1fr)] gap-x-4 gap-y-2 text-sm">{rows.map(([k, v]) => <Row key={k} k={k} v={v} />)}</dl>
        <AnimatePresence initial={false}>
          {facts === null ? <motion.div key="wait" exit={{ opacity: 0 }} className="grid place-items-center py-2"><Spinner className="size-5" /></motion.div>
            : facts.length > 0 && (
              <motion.div key="facts" initial={{ opacity: 0, height: 0 }} animate={{ opacity: 1, height: 'auto' }} transition={transitions.base} className="overflow-hidden border-t pt-4">
                <dl className="grid grid-cols-[auto_minmax(0,1fr)] gap-x-4 gap-y-2 text-sm" id="quick-look-facts">{facts.map(([k, v]) => <Row key={k} k={t(`fact_${k}`)} v={v} />)}</dl>
              </motion.div>
            )}
        </AnimatePresence>
      </div>
    </ScrollArea>
  )
}
function Row({ k, v }: { k: string; v: React.ReactNode }) {
  return <><dt className="text-muted-foreground whitespace-nowrap">{k}</dt><dd className="min-w-0 break-words select-text">{v}</dd></>
}

/** A PDF's pages, drawn as they come into sight */
function Pages({ url, shape, ready }: { url: string; shape?: Shape } & Loads) {
  const [doc, setDoc] = useState<Awaited<ReturnType<typeof import('./pdf').pagesOf>> | null>(null), [err, setErr] = useState(false)
  useEffect(() => {
    let on = true, made: typeof doc = null
    void import('./pdf').then((p) => p.pagesOf(url)).then((d) => { made = d; if (on) setDoc(d); else d.close() }, () => { if (on) setErr(true) })
    return () => { on = false; made?.close() }
  }, [url])
  useReady(ready, err)
  if (err) return <p className="text-muted-foreground m-auto text-sm">{t('noPreview')}</p>
  if (!doc) return null
  return (
    <ScrollArea className="flex-1" label="PDF">
      <div className="flex flex-col items-center gap-3 p-3" id="quick-look-pages">
        {Array.from({ length: Math.min(doc.count, 200) }, (_, k) => <Page key={k} n={k + 1} draw={doc.page} ratio={shape ? shape.w / shape.h : 1 / 1.414} ready={k ? undefined : ready} />)}
      </div>
    </ScrollArea>
  )
}
function Page({ n, draw, ratio, ready }: { /** (the first's: it comes with the panel's fade, not its own) */ ready?: () => void; n: number; draw: (n: number, width: number) => Promise<string>; /** (its room till it's drawn) */ ratio: number }) {
  const el = useRef<HTMLDivElement>(null), [src, setSrc] = useState<string | null>(null)
  useEffect(() => {
    const seen = new IntersectionObserver(([e]) => {
      if (!e?.isIntersecting) return
      seen.disconnect()
      void draw(n, Math.min(600, innerWidth))
        .then(setSrc, () => ready?.()) // (not as wide as it is now: the panel may be gliding to its size)
    }, { rootMargin: '400px' })
    if (el.current) seen.observe(el.current)
    return () => seen.disconnect()
  }, [n])
  return (
    <div ref={el} data-page={n} className={cn('bg-card w-full overflow-hidden rounded-sm border shadow-xs')} style={src ? undefined : { aspectRatio: ratio }}>
      {src && <motion.img src={src} alt="" onLoad={ready} initial={ready ? false : { opacity: 0 }} animate={{ opacity: 1 }} transition={transitions.fast} className="block w-full" />}
    </div>
  )
}

/** A text's start (as much as a quick look needs) */
function Text({ url, ready }: { url: string } & Loads) {
  const [text, setText] = useState<string | null>(null)
  useEffect(() => {
    let on = true
    void fetch(url, { credentials: 'omit', referrerPolicy: 'no-referrer', ...(!url.startsWith('blob:') && { headers: { Range: 'bytes=0-262143' } }) }).then((r) => r.text()).then((x) => x.slice(0, 262144)).then((x) => { if (on) setText(x) }, () => { if (on) setText('') })
    return () => { on = false }
  }, [url])
  useReady(ready, text !== null)
  if (text === null) return null
  return <ScrollArea className="flex-1" label="text"><pre className="p-4 font-mono text-xs leading-relaxed break-words whitespace-pre-wrap" id="quick-look-text">{text}</pre></ScrollArea>
}

