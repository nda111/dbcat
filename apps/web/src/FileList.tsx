// What's in the place shown: as a list of rows with columns (sorted by any of them, each widened by its edge or fitted to what's in it,
// and chosen; as bibcat's references are), or as a grid of cards (as pdfcat's shelf). Clicked, one is picked (Ctrl, Shift: several;
// dragged over from where there are none: those between); double-clicked (a finger: tapped), it's opened. Rows are dragged, the things
// themselves, onto a folder (here or at the side) or the trash. A right click: what can be done with those picked, or, where there are
// none, with the place itself.
import { ActionMenu, type MenuItem } from '@corecat/ui/components/action-menu'
import { ButtonMenu } from '@corecat/ui/components/button-menu'
import { Checkbox } from '@corecat/ui/components/checkbox'
import { LongList, LongRow, type LongListHandle } from '@corecat/ui/components/long-list'
import { ScrollArea } from '@corecat/ui/components/scroll-area'
import { startBoxing } from '@corecat/ui/lib/marquee'
import { onlyClickOn, press } from '@corecat/ui/lib/press'
import { transitions } from '@corecat/ui/motion'
import { cn } from 'cn'
import { ArrowUp, Check, Columns3, Folder, Link2, Lock, MoreVertical, MoveHorizontal, Star, Users } from 'lucide-react'
import { endingOf, kindOf } from './kinds'
import { AnimatePresence, motion, useIsPresent } from 'motion/react'
import { createContext, Fragment, memo, useContext, useEffect, useLayoutEffect, useMemo, useRef, useState, useSyncExternalStore, type CSSProperties, type KeyboardEvent, type PointerEvent, type ReactNode, type RefObject } from 'react'
import { drag, dropOf } from './drag'
import { FadeText } from './FadeText'
import { bytes, currentLang, daysTill, goesOn, t, timeLeft, when, type TextKey } from './i18n'
import { useKept } from './kept'
import { marked } from './Search'
import { isMine, isStarred, placeText, previewUrl, shownAs, thumbOf, useStarred, type Item, type Way } from './store'

// ---- the columns: which are shown, how wide, kept in this browser
export type Col = 'name' | 'size' | 'type' | 'changed' | 'made' | 'from' | 'where' | 'goes'
const NAME_MIN = 160
const COLS: { id: Col; label: TextKey; width: number; min: number; value: (n: Item) => string | number }[] = [
  { id: 'name', label: 'name', width: 0, min: NAME_MIN, value: (n) => n.name.toLocaleLowerCase() },
  { id: 'size', label: 'size', width: 90, min: 60, value: (n) => n.size ?? (n.kind === 'file' ? 0 : -1) },
  { id: 'type', label: 'type', width: 100, min: 60, value: (n) => typeOf(n).toLocaleLowerCase() },
  { id: 'changed', label: 'changed', width: 130, min: 80, value: (n) => n.trashed ?? n.changed },
  { id: 'made', label: 'made', width: 130, min: 80, value: (n) => n.made },
  { id: 'from', label: 'from', width: 120, min: 70, value: (n) => (n.from ?? '').toLocaleLowerCase() },
  // (only of what's found by a search: the folder it's in)
  { id: 'where', label: 'where', width: 200, min: 90, value: (n) => placeText(n).toLocaleLowerCase() },
  // (only in the trash: how long it's kept still)
  { id: 'goes', label: 'timeLeft', width: 90, min: 60, value: (n) => n.goes ?? Infinity },
]
/** A column's heading: in the trash, `changed` is when it was put there */
const labelOf = (c: { id: Col; label: TextKey }, trash: boolean) => t(trash && c.id === 'changed' ? 'trashedAt' : c.label)
/** (`goes`: kept since there's been that column; from before, it's shown to begin with) */
type Columns = { shown: Col[]; widths: Partial<Record<Col, number>>; goes?: true }
const KEY = 'dbcat:columns', DEFAULT: Columns = { shown: ['name', 'size', 'type', 'changed', 'goes'], widths: {}, goes: true }
function useColumns() {
  const [cols, set] = useState<Columns>(() => {
    try {
      const own = JSON.parse(localStorage.getItem(KEY) ?? '{}') as Partial<Columns>, kept: Columns = { ...DEFAULT, ...own }
      return { ...kept, shown: COLS.map((c) => c.id).filter((c) => c === 'name' || kept.shown.includes(c) || (c === 'goes' && !own.goes)) }
    } catch { return DEFAULT }
  })
  useEffect(() => { try { localStorage.setItem(KEY, JSON.stringify(cols)) } catch { /* not kept */ } }, [cols])
  return [cols, set] as const
}

export type Sort = { by: Col; down: boolean }
/** In the order asked for, folders first; the same by it, by name */
export function sorted(nodes: Item[], sort: Sort) {
  const def = COLS.find((c) => c.id === sort.by) ?? COLS[0]!, way = sort.down ? -1 : 1
  const name = (n: Item) => n.name.toLocaleLowerCase()
  return [...nodes].sort((a, b) => {
    if (a.kind !== b.kind) return a.kind === 'folder' ? -1 : 1
    const x = def.value(a), y = def.value(b)
    return (x < y ? -1 : x > y ? 1 : 0) * way || name(a).localeCompare(name(b))
  })
}

/** How big it is: a file, or all that's in a folder (the server says; null: it doesn't) */
export const sizeOf = (n: Item) => (n.size != null ? bytes(n.size) : n.kind === 'file' ? bytes(0) : null)

/** What kind of file it is, for a person: its ending's (PDF), or what the server says it is */
export function typeOf(n: Item): string {
  if (n.kind === 'folder') return t('folder')
  const dot = n.name.lastIndexOf('.')
  if (dot > 0 && n.name.length - dot <= 6) return n.name.slice(dot + 1).toUpperCase()
  return n.type?.split('/')[1]?.toUpperCase() ?? t('file')
}
/** A file's picture, by its kind (its ending), in its kind's colour; a folder's in dbcat's */
export function IconOf({ n, className }: { n: Pick<Item, 'kind' | 'name' | 'type'>; className?: string }) {
  if (n.kind === 'folder') return <Folder className={cn('text-primary', className)} />
  const k = kindOf(n.name, n.type)
  return <k.icon data-kind-of={k.group} className={cn(k.tone, className)} />
}

// (another place: deeper in, it comes from the right, the one left going left; out, the other way; elsewhere, it fades up)
const PLACE = {
  enter: (w: Way) => (w === 'in' ? { opacity: 0, x: 28 } : w === 'out' ? { opacity: 0, x: -28 } : { opacity: 0, y: 10 }),
  shown: { opacity: 1, x: 0, y: 0 },
  leave: (w: Way) => (w === 'in' ? { opacity: 0, x: -28 } : w === 'out' ? { opacity: 0, x: 28 } : { opacity: 0 }),
}

type Props = {
  nodes: Item[]; place: string; way: Way; grid: boolean; compact: boolean
  picked: Set<string>; onPick: (ids: Set<string>) => void; sort: Sort; onSort: (to: Sort) => void
  /** a folder gone into; a file looked at (a finger's tap) */
  onOpen: (n: Item) => void
  /** a file double-clicked: downloaded */
  onDownload: (n: Item) => void
  /** a finger's picking (held, or Select): each tap picks or unpicks one */
  selecting?: boolean
  /** what can be done with those picked; with the place itself (a right click where there are none) */
  menu: (ids: Set<string>) => MenuItem[][]; placeMenu: () => MenuItem[][]
  /** what's dropped on a folder or the trash */
  onDrop: (ids: string[], on: NonNullable<ReturnType<typeof dropOf>>) => void
  /** may be dragged (not in the trash, nor what's only seen) */
  movable: boolean
  empty: ReactNode; error: ReactNode
  /** what's searched for (else null): marked in the names, and each shown with where it is */
  finding?: string | null
  /** the trash: when each was put there, and how long it's kept still */
  trash?: boolean
}

// ---- a long list: only the rows near sight have anything in them (corecat's long-list), and a row is drawn again only as it changes:
// what's lit is asked row by row, not by drawing the list again
/** What's shown as picked: what is, or, while a box is drawn, what it would be */
function createLit() {
  let lit: ReadonlySet<string> = new Set()
  const heard = new Set<() => void>()
  const subscribe = (f: () => void) => { heard.add(f); return () => void heard.delete(f) }
  return {
    set(next: ReadonlySet<string>) { if (next !== lit) { lit = next; heard.forEach((f) => f()) } },
    useHas: (id: string) => useSyncExternalStore(subscribe, () => lit.has(id)),
  }
}
type Column = (typeof COLS)[number]
/** What every row is drawn by: the columns, their widths, what can be done with a row (`does`: as it is at the press, not as it was drawn) */
type Look = {
  compact: boolean; movable: boolean; resizing: boolean; /** (a phone: the boxes to pick by are out) */ any: boolean
  shown: Column[]; template: CSSProperties | undefined; cellStyle: (c: Column) => CSSProperties | undefined
  finding: string | null; trash: boolean
  lit: ReturnType<typeof createLit>
  does: RefObject<{ toggle: (id: string) => void; grab: (e: PointerEvent, id: string) => void; doubled: (n: Item) => void; menu: (id: string) => MenuItem[] }>
}
const RowLook = createContext<Look | null>(null)
const dropOn = (n: Item, movable: boolean) => (n.kind === 'folder' && movable && isMine(n) ? `folder ${n.id}` : undefined)
// (how high one not seen yet is thought to be: a list's row, a phone's, a card)
const HIGH = { list: 32, phone: 58, card: 150.7 }

/** The rows, or the cards, of one place. Drawn again only as what's in the place changes, not as something's picked. `longs`: where each
 *  list says how it's reached (two for a moment, one sliding out as another comes) */
const Rows = memo(function Rows({ nodes, grid, compact, movable, still, at, longs }: { nodes: Item[]; grid: boolean; compact: boolean; movable: boolean; still: boolean; at: string; longs: Map<string, LongListHandle> }) {
  const long = useRef<LongListHandle>(null), keys = useMemo(() => nodes.map((n) => n.id), [nodes])
  useLayoutEffect(() => { const own = long.current!; longs.set(at, own); return () => { if (longs.get(at) === own) longs.delete(at) } }, [at, longs])
  return (
    <LongList ref={long} keys={keys} grid={grid} still={still} estimate={grid ? HIGH.card : compact ? HIGH.phone : HIGH.list}>
      {nodes.map((n) => (
        <LongRow key={n.id} id={n.id} data-row={n.id} className={grid ? 'w-[148px]' : 'shrink-0 overflow-clip'}
          far={{ role: 'option', 'aria-label': n.name, 'data-item': n.id, 'data-name': n.name, 'data-kind': n.kind, 'data-drop': dropOn(n, movable) }}>
          {grid ? <Card n={n} /> : <Row n={n} />}
        </LongRow>
      ))}
    </LongList>
  )
})

/** Its box, to pick it by. (Its tick shrinks away first, then the box fades: nothing goes at once at the end; on a phone, the boxes come
 *  in by opening their room when something's picked (held), the names sliding over, and go the same way) */
function PickBox({ n, on, className }: { n: Item; on: boolean; className?: string }) {
  const { compact, any, does } = useContext(RowLook)!
  return (
    <Checkbox data-pick-box checked={on} aria-label={n.name} onCheckedChange={() => does.current.toggle(n.id)} onPointerDown={(e) => e.stopPropagation()} onDoubleClick={(e) => e.stopPropagation()}
      style={compact ? { width: any ? 16 : 0, marginRight: any ? 0 : -10, opacity: any ? 1 : 0, borderWidth: any ? undefined : 0 } : undefined}
      className={cn('bg-card shrink-0 overflow-hidden', compact ? 'pick-box-room' : 'pick-box-fade opacity-0 group-hover/row:opacity-100 data-[state=checked]:opacity-100 [[data-any-picked]_&]:opacity-100', className)} />
  )
}
/** Its name, what was searched for marked in it */
function NameOf({ n }: { n: Item }) { const { finding } = useContext(RowLook)!; return <>{finding && !n.hidden ? marked(n.name, finding) : n.name}</> }
function Marks({ n }: { n: Item }) {
  const starred = useStarred(n)
  return (
    <>
      {starred && <Star data-mark="star" className="fill-primary/80 text-primary/80 size-3.5 shrink-0" aria-label={t('star')} />}
      {n.linked && <Link2 data-mark="link" className="text-primary/75 size-3.5 shrink-0" aria-label={t('hasLink')} />}
      {n.shared && <Users data-mark="shared" className="text-primary/75 size-3.5 shrink-0" aria-label={t('isShared')} />}
      {n.locked && <Lock className="text-muted-foreground size-3.5 shrink-0" aria-label={t('locked')} />}
    </>
  )
}
/** On a phone, its menu, a press away: what a right click gives elsewhere; gone while picking. What's in it is made as it's pressed */
function RowMenu({ n }: { n: Item }) {
  const { any, does } = useContext(RowLook)!, [items, setItems] = useState<MenuItem[]>([])
  const make = () => setItems(does.current.menu(n.id))
  return (
    <span onPointerDownCapture={make} onKeyDownCapture={make} onPointerDown={(e) => e.stopPropagation()} className={cn('-my-1 -mr-1.5 shrink-0 transition-opacity duration-200', any && 'pointer-events-none opacity-0')}>
      <ButtonMenu label={n.name} items={items}>
        <button type="button" data-row-menu aria-label={t('more')} className="text-muted-foreground active:bg-accent grid size-9 place-items-center rounded-md"><MoreVertical className="size-4" /></button>
      </ButtonMenu>
    </span>
  )
}
/** How long it's kept still; the last three days in a warning's colour */
function Left({ at, line = false }: { at: number; line?: boolean }) {
  const soon = daysTill(at) <= 3
  return <span data-left={soon ? 'soon' : 'later'} title={goesOn(at)} className={cn('tabular-nums', soon && 'font-medium text-[color:light-dark(#8f5208,#e8b65a)]')}>{timeLeft(at, line)}</span>
}
/** A line of facts, those there are, between dots */
const line = (...facts: ReactNode[]) => facts.filter(Boolean).map((f, k) => <Fragment key={k}>{k > 0 && ' · '}{f}</Fragment>)
function Cell({ c, n, on }: { c: Column; n: Item; on: boolean }): ReactNode {
  const dash = <span className="text-muted-foreground/60">-</span>
  switch (c.id) {
    case 'name': return (
      <span className="flex min-w-0 flex-1 items-center gap-2.5">
        <PickBox n={n} on={on} />
        <IconOf n={n} className="size-4 shrink-0" />
        <FadeText className={cn('min-w-0 pr-1', n.hidden && 'text-muted-foreground italic')}><NameOf n={n} /></FadeText>
        <Marks n={n} />
      </span>
    )
    case 'size': return <span className="text-muted-foreground text-xs tabular-nums">{sizeOf(n) ?? dash}</span>
    case 'type': return <span className="text-muted-foreground truncate text-xs">{typeOf(n)}</span>
    case 'changed': return <span className="text-muted-foreground truncate text-xs tabular-nums">{when(n.trashed ?? n.changed)}</span>
    case 'made': return <span className="text-muted-foreground truncate text-xs tabular-nums">{when(n.made)}</span>
    case 'from': return <span className="text-muted-foreground truncate text-xs">{n.from ?? dash}</span>
    case 'where': return <span className="text-muted-foreground min-w-0 truncate text-xs" title={placeText(n)}>{placeText(n)}</span>
    case 'goes': return <span className="text-muted-foreground truncate text-xs">{n.goes ? <Left at={n.goes} /> : dash}</span>
  }
}
/** What a row and a card have the same */
function useRow(n: Item) {
  const look = useContext(RowLook)!, on = look.lit.useHas(n.id), { compact, movable, does } = look
  return { look, on, own: {
    'data-item': n.id, 'data-name': n.name, 'data-kind': n.kind, 'data-drop': dropOn(n, movable), role: 'option', 'aria-selected': on,
    onPointerDown: (e: PointerEvent) => does.current.grab(e, n.id), onDoubleClick: () => does.current.doubled(n), onContextMenu: (e: { preventDefault(): void }) => { if (compact) e.preventDefault() },
  } }
}
const Row = memo(function Row({ n }: { n: Item }) {
  const { look: { compact, any, resizing, template, shown, cellStyle, finding, trash }, on, own } = useRow(n)
  return (
    <div {...own} data-easing={!resizing || undefined} style={template}
      className={cn('group/row data-[drop-into]:bg-primary/15 data-[drop-into]:ring-primary/50 mx-1.5 cursor-default rounded-md py-1.5 pl-2.5 text-sm transition-[background-color,box-shadow,opacity] duration-200 select-none data-[drop-into]:ring-2',
        compact ? 'flex items-center gap-2.5 py-2.5 pr-2.5' : 'grid items-center pr-[62px]', on ? 'bg-selected' : 'hover:bg-accent/60')}>
      {compact ? (
        <>
          <PickBox n={n} on={on} />
          <IconOf n={n} className="size-5 shrink-0" />
          <span className="grid min-w-0 flex-1 gap-0.5">
            <span className="flex min-w-0 items-center gap-1.5"><FadeText className="font-medium"><NameOf n={n} /></FadeText><Marks n={n} /></span>
            <span className="text-muted-foreground truncate text-xs">{line(sizeOf(n), finding ? placeText(n) : trash && n.goes ? <Left at={n.goes} line /> : when(n.trashed ?? n.changed), n.from && t('sharedBy', { name: n.from }))}</span>
          </span>
          <RowMenu n={n} />
        </>
      ) : shown.map((c) => <span key={c.id} data-cell={c.id} style={cellStyle(c)} className="flex min-w-0 overflow-hidden"><Cell c={c} n={n} on={on} /></span>)}
    </div>
  )
})
const Card = memo(function Card({ n }: { n: Item }) {
  const { look: { compact, finding, trash }, on, own } = useRow(n)
  return (
    <div {...own} className={cn('group/row data-[drop-into]:bg-primary/15 data-[drop-into]:ring-primary/50 flex cursor-default flex-col gap-1 rounded-lg p-2 transition-[background-color,box-shadow] duration-200 select-none data-[drop-into]:ring-2', on ? 'bg-selected' : 'hover:bg-accent/60')}>
      {/* (its picture: a preview where there's one, on a card of its own; else its kind's, drawn in lines, on nothing) */}
      <span data-card={n.kind} className="relative grid aspect-[4/3] place-items-center">
        {n.kind === 'folder' ? <Folder className="text-primary size-14 stroke-[1.25]" /> : <Thumb n={n} fill={compact} />}
        <span className="absolute top-0.5 right-0.5 flex items-center gap-1"><Marks n={n} /></span>
        <PickBox n={n} on={on} className="absolute top-0.5 left-0.5" />
      </span>
      <span className="flex min-w-0 flex-col items-center px-0.5">
        <span className={cn('w-full truncate text-center text-xs font-medium', n.hidden && 'text-muted-foreground italic')} title={n.name}><NameOf n={n} /></span>
        <span className="text-muted-foreground w-full truncate text-center text-[11px] tabular-nums" title={finding ? placeText(n) : undefined}>{finding ? placeText(n) : trash && n.goes ? line(sizeOf(n), <Left at={n.goes} line />) : n.kind === 'file' ? sizeOf(n) : [sizeOf(n) ?? '', n.from ? t('sharedBy', { name: n.from }) : ''].filter(Boolean).join(' · ') || t('folder')}</span>
      </span>
    </div>
  )
})

export function FileList({ nodes, place, way, grid, compact, picked, onPick, sort, onSort, onOpen, onDownload, selecting = false, menu, placeMenu, onDrop, movable, empty, error, finding = null, trash = false }: Props) {
  const anchor = useRef<string | null>(null), last = useRef<string | null>(null), reveal = useRef<string | null>(null)
  // (the list of the place shown: while one place slides out and another in, there are two, and only the coming one's is meant)
  const list = { get current() { return document.querySelector<HTMLDivElement>('#list [data-place=here] [role=listbox]') } }
  const longs = useRef(new Map<string, LongListHandle>()).current, at$ = `${place} ${grid ? 'grid' : 'list'}`, long = () => longs.get(at$)
  const [cols, setCols] = useColumns()
  const [turns, setTurns] = useState(sort.down ? 1 : 0), [band, setBand] = useState<{ top: number; height: number; left: number; width: number } | null>(null)
  // (`lit`: those shown as picked; while a box is drawn, those it would pick)
  const [lit] = useState(createLit), boxing = useRef(false)
  useLayoutEffect(() => { if (!boxing.current) lit.set(picked) }, [picked])
  useEffect(() => { if (turns % 2 !== (sort.down ? 1 : 0)) setTurns((n) => n + 1) }, [sort.down])
  const [fading, setFading] = useState<ReadonlyMap<Col, 'in' | 'out'>>(new Map())
  const ids = useMemo(() => nodes.map((n) => n.id), [nodes]), searched = finding !== null, timed = trash && nodes.some((n) => n.goes), shows = (id: Col) => (id === 'where' ? searched : cols.shown.includes(id) && (id !== 'goes' || timed)), shown = COLS.filter((c) => shows(c.id) || fading.get(c.id) === 'out')
  // (where each is: its column comes in as something's searched for, and goes after, as one chosen does)
  function useComing(id: Col, here: boolean) {
    const was = useRef(here)
    useLayoutEffect(() => {
      if (was.current === here) return
      was.current = here
      if (id !== 'where' && !cols.shown.includes(id)) return
      const less = () => setFading((m) => { const n = new Map(m); n.delete(id); return n })
      setFading((m) => new Map(m).set(id, here ? 'in' : 'out'))
      if (here) requestAnimationFrame(() => requestAnimationFrame(less)); else { const k = setTimeout(less, 320); return () => { clearTimeout(k); less() } }
    }, [here])
  }
  useComing('where', searched)
  useComing('goes', timed) // (in the trash, how long each is kept: the same)
  const [fit, setFit] = useKept<'fit' | 'set'>('columns-fit', 'set'), [room, setRoom] = useState(0)
  const fitted = useMemo(() => (fit === 'fit' && !compact && room ? fittedWidths(nodes, shown.map((c) => c.id), room - 12 * (shown.length - 1), trash) : null), [fit, compact, nodes, cols.shown.join(), searched, timed, trash, room])
  const [nameHeld, setNameHeld] = useState<number | null>(null), [, setEasing] = useState(false), [resizing, setResizing] = useState(false)
  const head$ = useRef<HTMLDivElement>(null), [menuFor, setMenuFor] = useState<Set<string> | null>(null), [onPlace, setOnPlace] = useState(false)
  const lastCol = shown.at(-1)?.id, gone = (c: (typeof COLS)[number]) => fading.has(c.id)
  const nameFitted = () => Math.max(NAME_MIN, Math.floor(room - shown.filter((c) => c.id !== 'name').reduce((sum, c) => sum + (gone(c) ? 0 : parseFloat(widthOf(c)) + (c.id === lastCol ? 0 : 12)), 0) - 12))
  const widthOf = (c: (typeof COLS)[number]): string => (c.id === 'name' ? (nameHeld !== null ? `${nameHeld}px` : fitted ? `${nameFitted()}px` : cols.widths.name ? `${cols.widths.name}px` : `minmax(${c.min}px,1fr)`) : `${fitted?.[c.id] ?? cols.widths[c.id] ?? c.width}px`)
  const trackOf = (c: (typeof COLS)[number]) => {
    if (gone(c)) return '0px'
    const w = widthOf(c), gap = c.id === lastCol ? 0 : 12
    return !gap ? w : w.startsWith('minmax(') ? w.replace(/^minmax\((\d+)px,/, (_, min: string) => `minmax(${Number(min) + gap}px,`) : `${parseFloat(w) + gap}px`
  }
  const template = compact ? undefined : { gridTemplateColumns: shown.map(trackOf).join(' ') }
  const cellStyle = (c: (typeof COLS)[number]) => (compact ? undefined : { paddingRight: c.id === lastCol || gone(c) ? 0 : 12, opacity: gone(c) ? 0 : 1, transition: 'opacity .2s ease' })
  const fittedKey = fitted ? JSON.stringify(fitted) : '', firstFit = useRef(true)
  useEffect(() => { if (firstFit.current) return void (firstFit.current = false); setEasing(true); const done = setTimeout(() => setEasing(false), 320); return () => clearTimeout(done) }, [fittedKey])
  useEffect(() => {
    const head = head$.current
    if (!head) return
    const look = () => { const css = getComputedStyle(head); setRoom(head.clientWidth - parseFloat(css.paddingLeft) - parseFloat(css.paddingRight)) }
    look()
    const seen = new ResizeObserver(look)
    seen.observe(head)
    return () => seen.disconnect()
  }, [compact, grid])

  // (fitted on or off: the name's column from as wide as it is to as wide as it'll be, in px; then as it's to be: a fraction of what's
  // left and px can't be glided between)
  function toggleFit() {
    const at = head$.current?.querySelector<HTMLElement>('[data-col=name]')?.getBoundingClientRect().width
    if (at === undefined) return setFit(fit === 'fit' ? 'set' : 'fit')
    const off = fit === 'fit', frame = (then: () => void) => requestAnimationFrame(() => requestAnimationFrame(then))
    setResizing(true); setNameHeld(Math.round(at) - 12)
    frame(() => {
      setResizing(false)
      if (!off) { setFit('fit'); setNameHeld(null); return }
      setFit('set')
      const others = COLS.filter((c) => shows(c.id) && c.id !== 'name').reduce((sum, c, k, all) => sum + (cols.widths[c.id] ?? c.width) + (k === all.length - 1 ? 0 : 12), 0)
      setNameHeld(cols.widths.name ?? Math.max(NAME_MIN, Math.floor(room - others - 12)))
      setTimeout(() => { setResizing(true); setNameHeld(null); frame(() => setResizing(false)) }, 330)
    })
  }
  function toggleColumn(id: Col) {
    if (cols.shown.includes(id) && fading.get(id) !== 'in') {
      setFading((m) => new Map(m).set(id, 'out'))
      setTimeout(() => { setCols((now) => ({ ...now, shown: now.shown.filter((x) => x !== id) })); setFading((m) => { const n = new Map(m); n.delete(id); return n }) }, 320)
    } else {
      setFading((m) => new Map(m).set(id, 'in'))
      setCols((now) => ({ ...now, shown: COLS.map((x) => x.id).filter((x) => x === id || now.shown.includes(x)) }))
      requestAnimationFrame(() => requestAnimationFrame(() => setFading((m) => { const n = new Map(m); n.delete(id); return n })))
    }
  }
  // Widened or narrowed by its edge (the name's too, then as wide as it's made); double-clicked, as it was
  function resize(e: PointerEvent, c: (typeof COLS)[number]) {
    e.preventDefault(); e.stopPropagation()
    const shownWidth = (e.currentTarget.parentElement?.getBoundingClientRect().width ?? 312) - 12
    if (fitted) { setCols((now) => { const widths = { ...now.widths, ...fitted }; delete widths.name; return { ...now, widths: c.id === 'name' ? { ...widths, name: Math.round(shownWidth) } : widths } }); setFit('set') }
    const from = e.clientX, was = fitted ? (fitted[c.id] ?? Math.round(shownWidth)) : cols.widths[c.id] ?? (c.id === 'name' ? shownWidth : c.width)
    setResizing(true)
    press(e, { slack: 1, end: () => setResizing(false), move: ({ x }) => setCols((now) => ({ ...now, widths: { ...now.widths, [c.id]: Math.max(c.min, Math.round(was + x - from)) } })) })
  }
  function unsize(c: (typeof COLS)[number]) {
    setEasing(true)
    const box = head$.current?.querySelector<HTMLElement>(`[data-col="${c.id}"]`)?.getBoundingClientRect().width
    if (c.id === 'name' && box && head$.current) {
      const css = getComputedStyle(head$.current), widths = css.gridTemplateColumns.split(' ').map(parseFloat), at = shown.findIndex((x) => x.id === 'name')
      const to = Math.max(c.min, Math.round(room - widths.reduce((sum, w, k) => (k === at ? sum : sum + w), 0)) - 12)
      setCols((now) => ({ ...now, widths: { ...now.widths, name: Math.round(box) - 12 } }))
      requestAnimationFrame(() => requestAnimationFrame(() => setCols((now) => ({ ...now, widths: { ...now.widths, name: to } }))))
      setTimeout(() => setCols((now) => { const widths = { ...now.widths }; delete widths.name; return { ...now, widths } }), 330)
    } else setCols((now) => { const widths = { ...now.widths }; delete widths[c.id]; return { ...now, widths } })
    setTimeout(() => setEasing(false), 320)
  }

  // ---- picking
  /** One's box ticked or not: it alone more or less, the others as they are */
  const toggle = (id: string) => { const next = new Set(latest.current.picked); if (next.has(id)) next.delete(id); else next.add(id); last.current = anchor.current = id; onPick(next) }
  const any = picked.size > 0 || selecting
  const allPicked = nodes.length > 0 && nodes.every((n) => picked.has(n.id))
  const latest = useRef({ picked, ids, onDrop, movable, selecting })
  useEffect(() => { latest.current = { picked, ids, onDrop, movable, selecting } })
  function pickByClick(e: { shiftKey: boolean; ctrlKey: boolean; metaKey: boolean }, id: string) {
    if (e.shiftKey && anchor.current && ids.includes(anchor.current)) {
      const [a, b] = [ids.indexOf(anchor.current), ids.indexOf(id)].sort((x, y) => x - y)
      reveal.current = last.current = id
      return onPick(new Set([...(e.ctrlKey || e.metaKey ? picked : []), ...ids.slice(a!, b! + 1)]))
    }
    reveal.current = last.current = anchor.current = id
    if (e.ctrlKey || e.metaKey) {
      const next = new Set(picked)
      if (next.has(id)) next.delete(id); else next.add(id)
      return onPick(next)
    }
    onPick(new Set([id]))
  }
  // (the arrows: up and down a list; in a grid, left and right too, and up and down a row's worth)
  function key(e: KeyboardEvent) {
    const across = grid ? long()?.across() ?? 1 : 1
    const step = { ArrowDown: across, ArrowUp: -across, ...(grid && { ArrowRight: 1, ArrowLeft: -1 }), Home: -Infinity, End: Infinity, PageDown: 10, PageUp: -10 }[e.key]
    if (step === undefined || e.altKey || e.ctrlKey || e.metaKey) return // (Alt+↑: up a folder; the page's)
    // (the pick moves, and the list scrolls only as much as keeps it in sight: corecat's scroll area leaves a listbox's keys to it)
    e.preventDefault()
    const at = last.current ? ids.indexOf(last.current) : -1, to = ids[Math.max(0, Math.min(ids.length - 1, at + step))]
    if (!to) return
    if (e.shiftKey) {
      const from = anchor.current && ids.includes(anchor.current) ? anchor.current : to, [a, b] = [ids.indexOf(from), ids.indexOf(to)].sort((x, y) => x - y)
      anchor.current = from
      onPick(new Set(ids.slice(a!, b! + 1)))
    } else { anchor.current = to; onPick(new Set([to])) }
    reveal.current = last.current = to
  }
  // (one picked from elsewhere (a favourite, a path typed): the keys go on from it)
  useEffect(() => { if (picked.size === 1) { const [id] = picked; if (id !== last.current) reveal.current = last.current = anchor.current = id! } }, [picked])
  // (the one picked by a click, a key or from elsewhere is brought into sight; not for a box drawn or all picked: the list stays there)
  useEffect(() => { const id = reveal.current; reveal.current = null; if (id) queueMicrotask(() => long()?.show(id)) }, [picked])

  // Dragged over from where there are none: those it covers picked (with Ctrl, besides those already); only clicked there: none. While
  // the box is drawn, only it and what it covers change (`lit`, this list's own): what's picked, and all that hangs on it (the boxes
  // to tick, the heading's, what's looked at), changes once, as it's let go. Escape: as it was
  function sweep(e: PointerEvent) {
    const box = list.current, area = e.currentTarget as HTMLElement
    if (!box) return
    const r0 = box.getBoundingClientRect(), from = { x: e.clientX - r0.left, y: e.clientY - r0.top }, before = e.ctrlKey || e.metaKey ? [...picked] : []
    const pointer = e.pointerId
    let hit: string[] = [], said = '', dropped = false, downward = true, boxed: (cancelled?: boolean) => void = () => {}
    press(e, { // (Escape is its own: ended with nothing dropped)
      slack: 4, scroller: box.closest<HTMLElement>('[data-scroller]'),
      click: () => { if (!(e.target as Element).closest('[data-item]')) onPick(new Set()) },
      start: () => { boxing.current = true; boxed = startBoxing(pointer); getSelection()?.removeAllRanges() },
      move: ({ x, y }) => {
        // (from where it was pressed, in the list, which may have been scrolled since)
        const r = box.getBoundingClientRect(), at = { x: r.left + from.x, y: r.top + from.y }, over = area.getBoundingClientRect()
        const top = Math.min(at.y, y), bottom = Math.max(at.y, y), left = Math.min(at.x, x), right = Math.max(at.x, x)
        const now = { top: top - over.top, height: bottom - top, left: left - over.left, width: right - left }, as = Object.values(now).join()
        if (as === said) return
        said = as
        setBand(now)
        // (those out of sight too, which have left the page but for their room)
        downward = y >= at.y
        hit = long()?.meeting({ top, bottom, left: grid ? left : -Infinity, right: grid ? right : Infinity }) ?? []
        lit.set(new Set([...before, ...hit]))
      },
      // (the keys go on from the end the pointer's at)
      drop: () => { dropped = true; if (hit[0]) { anchor.current = downward ? hit[0] : hit.at(-1)!; last.current = downward ? hit.at(-1)! : hit[0] } onPick(new Set([...before, ...hit])) },
      end: () => { setBand(null); boxing.current = false; if (!dropped) lit.set(latest.current.picked); boxed(!dropped) },
    })
  }
  // A row pressed: clicked, it's picked; dragged, those picked (it among them) are carried, to a folder or the trash
  function grab(e: PointerEvent, id: string) {
    if (e.button !== 0) return
    e.stopPropagation()
    if (compact) return touch(e, id)
    if (e.ctrlKey || e.metaKey || e.shiftKey || !latest.current.movable) return press(e, { slack: 4, click: () => pickByClick(e, id) })
    const box = list.current!
    let going: string[] = [id]
    drag.start(e, () => {
      const now = latest.current
      if (!now.picked.has(id)) onPick(new Set([id]))
      going = now.picked.has(id) ? now.ids.filter((x) => now.picked.has(x)) : [id]
      return { kind: 'nodes', ids: going }
    }, {
      label: t('dragging'), count: () => going.length, scroller: box.closest<HTMLElement>('[data-scroller]'), click: () => pickByClick(e, id),
      carry: () => { const all = new Set(going); return [...box.querySelectorAll<HTMLElement>('[data-row]:not(.corecat-lifted, [data-leaving])')].filter((row) => all.has(row.dataset.row!)).sort((a, b) => Number(b.dataset.row === id) - Number(a.dataset.row === id)) },
    })
  }
  // A finger (a phone, a narrow window): held a moment, it's picked (and from then each tap picks or unpicks one); tapped, it's gone
  // into, or looked at. Never dragged here, nor downloaded but when asked for.
  function touch(e: PointerEvent, id: string) {
    const from = { x: e.clientX, y: e.clientY }, on = e.target
    let held = false, gone = false
    const timer = setTimeout(() => { held = true; navigator.vibrate?.(12); toggle(id) }, 450)
    const stop = () => { clearTimeout(timer); removeEventListener('pointermove', move); removeEventListener('pointerup', up); removeEventListener('pointercancel', cancel) }
    const move = (m: globalThis.PointerEvent) => { if (Math.hypot(m.clientX - from.x, m.clientY - from.y) > 10) { gone = true; stop() } }
    const up = () => {
      stop()
      if (held || gone) return
      onlyClickOn(on) // (what it opens comes under the finger: the click the browser makes of this tap isn't for that)
      if (latest.current.picked.size || latest.current.selecting) return toggle(id)
      const n = nodes.find((x) => x.id === id)
      if (n) onOpen(n)
    }
    const cancel = () => stop()
    addEventListener('pointermove', move); addEventListener('pointerup', up); addEventListener('pointercancel', cancel)
  }
  // Where what's carried would go: a folder (here or at the side) or the trash, lit; not into itself
  useEffect(() => drag.addResolver((p, _at, el) => {
    if (p.kind !== 'nodes') return null
    const target = el?.closest<HTMLElement>('[data-drop]'), d = dropOf(target?.dataset.drop)
    if (!target || !d || (d.kind === 'folder' && p.ids.includes(d.id))) return null
    return { key: `drop ${target.dataset.drop}`, into: target, run: () => latest.current.onDrop(p.ids, d) }
  }), [])
  const dragging = drag.useDragging(), moving = dragging?.kind === 'nodes'

  const head = (c: (typeof COLS)[number]) => {
    const on = sort.by === c.id
    return (
      <div key={c.id} data-col={c.id} style={cellStyle(c)} className="relative flex min-w-0 items-center gap-2.5">
        {c.id === 'name' && <Checkbox id="pick-all" aria-label={t('selectAll')} title={`${t('selectAll')} (Ctrl+A)`} disabled={!nodes.length}
          checked={allPicked ? true : picked.size ? 'indeterminate' : false} onCheckedChange={() => onPick(allPicked ? new Set() : new Set(ids))} className="bg-card" />}
        <button type="button" data-sort={c.id} title={labelOf(c, trash)} aria-label={labelOf(c, trash)} onClick={() => onSort({ by: c.id, down: on ? !sort.down : c.id === 'changed' || c.id === 'made' || c.id === 'size' })}
          className={cn('hover:text-foreground flex min-w-0 items-center gap-1 text-left transition-colors', on && 'text-foreground')}>
          <span className="truncate">{labelOf(c, trash)}</span>
          <AnimatePresence initial={false}>
            {on && (
              <motion.span key="arrow" data-arrow={sort.down ? 'down' : 'up'} initial={{ opacity: 0, scale: 0.6, width: 0 }} animate={{ opacity: 1, scale: 1, rotate: turns * 180, width: 12 }} exit={{ opacity: 0, scale: 0.6, width: 0 }} transition={transitions.base} className="grid shrink-0 place-items-center overflow-visible">
                <ArrowUp className="size-3" />
              </motion.span>
            )}
          </AnimatePresence>
        </button>
        <span aria-hidden data-resize={c.id} onPointerDown={(e) => resize(e, c)} onDoubleClick={() => unsize(c)} className="group/edge absolute inset-y-0 right-0 z-10 flex w-3 cursor-col-resize justify-center">
          <span className="bg-muted-foreground/35 group-hover/edge:bg-primary/60 my-0.5 w-px rounded-full transition-[width,background-color] duration-150 group-hover/edge:w-[3px]" />
        </span>
      </div>
    )
  }
  // (double-clicked: a folder gone into, a file downloaded; a finger's taps are touch()'s)
  const does = useRef<Look['does']['current']>(null!)
  does.current = { toggle, grab, doubled: (n) => { if (!compact) (n.kind === 'folder' ? onOpen : onDownload)(n) }, menu: (id) => menu(new Set([id])).flat() }
  // (the same one while nothing in it changes: the rows are drawn again as it does)
  const look = useMemo((): Look => ({ compact, movable, resizing, any: compact && any, finding, trash, shown, template, cellStyle, lit, does }),
    [compact, movable, resizing, compact && any, finding, trash, JSON.stringify(template), shown.map((c) => `${c.id}${fading.get(c.id) ?? ''}`).join(), lastCol, currentLang(), new Date().toDateString()])

  const columnsMenu = COLS.filter((c) => c.id !== 'name' && c.id !== 'where' && (c.id !== 'goes' || timed)).map((c) => ({ label: labelOf(c, trash), icon: cols.shown.includes(c.id) ? Check : () => <span className="size-4" />, run: () => toggleColumn(c.id) }))
  return (
    <div className="flex min-h-0 flex-1 flex-col">
      <AnimatePresence initial={false}>
        {!compact && !grid && (
          <motion.div key="head" initial={{ height: 0, opacity: 0 }} animate={{ height: 32, opacity: 1 }} exit={{ height: 0, opacity: 0 }} transition={transitions.base} className="shrink-0 overflow-hidden border-b">
            <div ref={head$} style={template} data-easing={!resizing || undefined} className="text-muted-foreground relative grid h-8 items-center pr-[68px] pl-4 text-xs font-medium" id="columns">
              {shown.map(head)}
              <button type="button" aria-pressed={fit === 'fit'} aria-label={t('columnsFit')} title={t('columnsFit')} onClick={toggleFit}
                className={cn('absolute right-9 grid size-6 place-items-center rounded-md transition-colors', fit === 'fit' ? 'bg-primary/15 text-primary' : 'hover:bg-accent hover:text-foreground')}><MoveHorizontal className="size-3.5" /></button>
              <ButtonMenu label={t('columns')} items={columnsMenu}>
                <button type="button" aria-label={t('columns')} title={t('columns')} id="columns-menu" className="hover:bg-accent hover:text-foreground absolute right-2 grid size-6 place-items-center rounded-md transition-colors"><Columns3 className="size-3.5" /></button>
              </ButtonMenu>
            </div>
          </motion.div>
        )}
      </AnimatePresence>
      <MenuOn on={!compact} groups={() => (onPlace ? placeMenu() : menu(menuFor ?? picked))}>
        <div
          data-list-area id="list" className="relative flex min-h-0 flex-1 flex-col"
          onContextMenuCapture={(e) => {
            const id = (e.target as Element).closest<HTMLElement>('[data-item]')?.dataset.item
            setOnPlace(!id)
            if (compact) return setMenuFor(id && !picked.has(id) ? new Set([id]) : null)
            setMenuFor(null)
            if (id && !picked.has(id)) { last.current = anchor.current = id; onPick(new Set([id])) }
          }}
          onPointerDown={(e) => { if (e.button === 0 && !(e.target as Element).closest('[data-item], button, input, [data-scroll-thumb]')) sweep(e) }}
        >
          <AnimatePresence mode="popLayout" initial={false} custom={way}>
            <Place key={at$} way={way}>
              {error ?? (nodes.length ? (
                <ScrollArea className="flex-1" label={t('files')}>
                  <div role="listbox" aria-multiselectable aria-label={t('files')} tabIndex={0} onKeyDown={key} data-any-picked={any || undefined}
                    className={cn('relative min-h-full pt-1 pb-16 outline-none', grid ? 'grid grid-cols-[repeat(auto-fill,148px)] content-start justify-between gap-x-2 gap-y-1 px-4 pt-3' : 'flex flex-col')}>
                    <RowLook value={look}><Rows nodes={nodes} grid={grid} compact={compact} movable={movable} still={moving} at={at$} longs={longs} /></RowLook>
                  </div>
                </ScrollArea>
              ) : empty)}
            </Place>
          </AnimatePresence>
          {/* (the box drawn: from the press to the pointer, in the empty room too; cut at the list's edges, not at its last row) */}
          {band && <div aria-hidden className="pointer-events-none absolute inset-0 z-10 overflow-hidden"><div data-band className="corecat-marquee" style={{ ...band, position: 'absolute' }} /></div>}
        </div>
      </MenuOn>
    </div>
  )
}

/** What a place shows: it slides in as it's come to, and out as it's left (a place left can't be pressed, and says it's going) */
function Place({ way, children, ref }: { way: Way; children: ReactNode; ref?: React.Ref<HTMLDivElement> }) {
  const here = useIsPresent()
  return (
    <motion.div ref={ref} data-place={here ? 'here' : 'gone'} custom={way} variants={PLACE} initial="enter" animate="shown" exit="leave" transition={transitions.base}
      className={cn('flex min-h-0 flex-1 flex-col', !here && 'pointer-events-none')}>{children}</motion.div>
  )
}

/** The pictures of cards already shown in this page, by their version */
const seenPics = new Map<string, string>()
/** A card's picture: a picture's own (read through the hub), else its kind's */
function Thumb({ n, fill }: { n: Item; /** (a phone: the whole room, cut round its middle) */ fill?: boolean }) {
  // (seen before, scrolled out of sight and back: it's there at once, not its kind's and a fade again)
  const of = `${n.id} ${n.object ?? n.changed}`, was = !n.locked ? seenPics.get(of) : undefined
  const [src, setSrc] = useState<string | null>(was ?? null), [video, setVideo] = useState<string | null>(null), [shownOk, setShownOk] = useState(!!was)
  useEffect(() => {
    let on = true
    const kept = !n.locked ? seenPics.get(of) : undefined
    if (kept) { setSrc(kept); setShownOk(true); return }
    setSrc(null); setShownOk(false)
    if (!n.locked && shownAs(n) === 'video') void previewUrl(n).then((u) => { if (on) setVideo(`${u}#t=0.5`) }, () => {})
    else void thumbOf(n)?.then((s) => { if (on) setSrc(s) })
    return () => { on = false }
  }, [n.id, n.object, n.changed, (n as { thumb?: boolean }).thumb])
  const pic = (src || video) && shownOk
  return (
    <>
      <AnimatePresence initial={false}>
        {!pic && (
          <motion.span key="icon" initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }} transition={transitions.base} className="absolute inset-0 grid place-content-center justify-items-center gap-1">
            <IconOf n={n} className="size-14 stroke-[1.25]" />
            {endingOf(n.name) && <span className="text-muted-foreground text-[10px] font-semibold tracking-wide">{endingOf(n.name)}</span>}
          </motion.span>
        )}
      </AnimatePresence>
      {(src || video) && (
        // (in the same room as an icon has, as an OS shows them: all of it, in its own shape, never cut; on a phone, the card filled)
        <motion.span initial={false} animate={{ opacity: shownOk ? 1 : 0 }} transition={transitions.base} className={cn('absolute inset-0 grid place-items-center', fill && 'overflow-hidden rounded-md')} data-thumb={fill ? 'fill' : 'fit'}>
          {src ? <img src={src} alt="" draggable={false} decoding="sync" onLoad={() => { seenPics.set(of, src); setShownOk(true) }} onError={() => { seenPics.delete(of); setShownOk(false) }} className={cn('bg-card rounded-md border shadow-xs', fill ? 'absolute inset-0 size-full object-cover object-center' : 'max-h-[84px] max-w-[84px] object-contain')} />
            : <video src={video!} muted playsInline preload="metadata" onLoadedData={() => setShownOk(true)} className={cn('pointer-events-none rounded-md border shadow-xs', fill ? 'absolute inset-0 size-full object-cover object-center' : 'max-h-[84px] max-w-[84px] object-contain')} />}
        </motion.span>
      )}
    </>
  )
}

/** The right-click menu, but not for a finger (held there, it picks) */
function MenuOn({ on, groups, children }: { on: boolean; groups: () => MenuItem[][]; children: ReactNode }) {
  return on ? <ActionMenu groups={groups}>{children}</ActionMenu> : <>{children}</>
}

/** How wide each column is to be for what's shown in it now, and its heading, in `room` (as bibcat's): each as wide as its widest if
 *  they all fit (the name has what's left); else none wider than its share of what's left by those narrower */
function fittedWidths(nodes: Item[], ids: Col[], room: number, trash: boolean): Partial<Record<Col, number>> {
  const some = nodes.slice(0, 600), wants: { id: Col; min: number; most: number }[] = []
  for (const id of ids) {
    const c = COLS.find((x) => x.id === id)!
    let most = textWidth(labelOf(c, trash), '500 12px') + 16
    for (const n of some) {
      const w = id === 'name' ? textWidth(n.name, '14px') + 26 + (n.locked ? 20 : 0) + (isStarred(n) ? 20 : 0) + (n.linked ? 20 : 0)
        : id === 'size' ? textWidth(sizeOf(n) ?? '-', '12px') : id === 'type' ? textWidth(typeOf(n), '12px')
        : id === 'changed' ? textWidth(when(n.trashed ?? n.changed), '12px') : id === 'made' ? textWidth(when(n.made), '12px') : id === 'where' ? textWidth(placeText(n), '12px') : id === 'goes' ? textWidth(n.goes ? timeLeft(n.goes) : '-', '500 12px') : textWidth(n.from ?? '-', '12px')
      if (w > most) most = w
    }
    wants.push({ id, min: c.min, most: Math.ceil(most + (id === 'name' ? 22 : 4)) })
  }
  const out: Partial<Record<Col, number>> = {}
  let left = room
  wants.sort((a, b) => a.most - b.most).forEach((w, k, all) => {
    const width = Math.max(w.min, Math.min(w.most, Math.floor(left / (all.length - k))))
    left -= width
    if (w.id !== 'name') out[w.id] = width
  })
  return out
}

let pen: CanvasRenderingContext2D | null = null
function textWidth(text: string, font: string) {
  pen ??= document.createElement('canvas').getContext('2d')!
  pen.font = `${font} ${getComputedStyle(document.body).fontFamily}`
  return pen.measureText(text).width
}
