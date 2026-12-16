// The path at the top: the space, then each folder down to the one shown, each pressed to go there. Too long for its room, the last
// stays whole; those between give way first (the nearest kept in sight), then the first, fading out where they're cut (no dots). A
// folder gone into comes in at the end; one left goes. Pressed where there's no name (or Ctrl+L), it's a field with the path written
// out, to be written over: Enter goes there, Escape leaves it as it was.
import { transitions } from '@corecat/ui/motion'
import { cn } from 'cn'
import { ChevronRight } from 'lucide-react'
import { AnimatePresence, motion, useIsPresent } from 'motion/react'
import { Fragment, useEffect, useLayoutEffect, useRef, useState, type KeyboardEvent, type RefObject } from 'react'
import { FadeText } from './FadeText'
import { t } from './i18n'
import { canWrite, flat, folderOf, go, goPath, pathOf, viewKey, type View } from './store'

type Crumb = { key: string; label: string; to: View | null; /** the folder it is, to drop things into */ folder?: string }
function crumbsOf(v: View): Crumb[] {
  if (flat(v)) return [{ key: v.kind, label: t(v.kind), to: null }]
  const top = pathOf(v)[0]!
  const root = v.kind === 'space' ? folderOf({ ...v, trail: [] }) ?? undefined : undefined
  return [{ key: `top ${v.kind === 'space' ? v.space : 'shared'}`, label: top, to: { ...v, trail: [] } as View, folder: root }, ...v.trail.map((c, i) => ({ key: c.id, label: c.name, to: { ...v, trail: v.trail.slice(0, i + 1) } as View, folder: c.id }))]
}

export function Path({ view, editing, onEditing }: { view: View; editing: boolean; onEditing: (on: boolean) => void }) {
  const crumbs = crumbsOf(view), first = crumbs[0]!, last = crumbs.length > 1 ? crumbs.at(-1)! : null, between = crumbs.slice(1, -1)
  const [text, setText] = useState(''), field = useRef<HTMLInputElement>(null), mid = useRef<HTMLSpanElement>(null)
  // (from path to field and back, each name glides from where it was to where it is: measured as it's about to change, then moved by the
  // browser's own animation; nothing is left behind, as a shared layout of motion's could leave)
  const whole = useRef<HTMLDivElement>(null), was_ = useRef(editing), from = useRef(new Map<string, DOMRect>())
  if (was_.current !== editing) {
    was_.current = editing
    from.current = new Map([...(whole.current?.querySelectorAll<HTMLElement>('[data-word]') ?? [])].map((el) => [el.dataset.word!, el.getBoundingClientRect()]))
  }
  useLayoutEffect(() => {
    if (!from.current.size || matchMedia('(prefers-reduced-motion: reduce)').matches) return
    const at = whole.current?.querySelectorAll<HTMLElement>(editing ? '[data-path-words] [data-word]' : '#crumbs [data-word]') ?? []
    for (const el of at) {
      const a = from.current.get(el.dataset.word!), b = el.getBoundingClientRect()
      if (a && a.width && b.width) el.animate([{ transform: `translate(${a.left - b.left}px, ${a.top - b.top}px)` }, { transform: 'none' }], { duration: 260, easing: 'cubic-bezier(.22, 1, .36, 1)' })
    }
    from.current = new Map()
  }, [editing])
  // (just back from the field: the names glide back from where they were written, rather than coming in anew)
  const [back, setBack] = useState(false), was = useRef(editing)
  useEffect(() => { if (was.current && !editing) { setBack(true); const k = setTimeout(() => setBack(false), 400); was.current = editing; return () => clearTimeout(k) } was.current = editing }, [editing])
  // (focused at once: a key pressed right after Ctrl+L is the field's)
  useLayoutEffect(() => { if (editing) { setText(`/${pathOf(view).join('/')}`); field.current?.focus({ preventScroll: true }); requestAnimationFrame(() => field.current?.select()) } }, [editing])
  // (those between cut: they fade at both ends)
  useLayoutEffect(() => {
    const el = mid.current
    if (!el) return
    // (what spills out to the left isn't in its scrollWidth: what's in it, measured)
    const look = () => { const need = [...el.children].reduce((sum, c) => sum + c.getBoundingClientRect().width, 0); if (need > el.clientWidth + 1) el.dataset.over = ''; else delete el.dataset.over }
    look()
    const seen = new ResizeObserver(look)
    seen.observe(el)
    for (const c of el.children) seen.observe(c)
    return () => seen.disconnect()
  })
  const sep = <ChevronRight data-sep className="text-muted-foreground/60 size-3.5 shrink-0" />
  const crumb = (c: Crumb, at: 'first' | 'between' | 'last') => {
    const current = at === 'last' || (at === 'first' && !last)
    return (
      <motion.span key={c.key} layout="position" initial={back ? false : { opacity: 0, x: -8 }} animate={{ opacity: 1, x: 0 }} exit={{ opacity: 0, x: -8 }} transition={transitions.base}
        className={cn('flex min-w-0 items-center gap-0.5', at === 'between' && 'shrink-0', at === 'first' && last && 'shrink-[0.25]', at === 'last' && 'max-w-[60%] shrink-0')}>
        {at !== 'first' && (back ? <motion.span initial={{ opacity: 0 }} animate={{ opacity: 1 }} transition={transitions.base} className="grid">{sep}</motion.span> : sep)}
        {/* (a folder above: what's dragged from the list may be dropped on it) */}
        <button type="button" data-crumb={c.label} disabled={!c.to || current} onClick={() => c.to && void go(c.to)} data-drop={!current && c.folder && view.kind === 'space' && canWrite(view) ? `folder ${c.folder}` : undefined}
          className={cn('data-[drop-into]:bg-primary/15 data-[drop-into]:ring-primary/50 min-w-0 rounded-md px-1.5 py-0.5 transition-[background-color,color,box-shadow] duration-200 data-[drop-into]:ring-2', current ? 'text-foreground font-medium' : 'text-muted-foreground hover:bg-accent/70 hover:text-foreground')}>
          <FadeText><span data-word={c.key} data-crumb-label className="inline-block">{c.label}</span></FadeText>
        </button>
      </motion.span>
    )
  }
  const done = async () => { if (await goPath(text)) onEditing(false) }
  return (
    <div ref={whole} className="relative flex h-8 min-w-0 flex-1 items-center">
      <AnimatePresence initial={false} mode="popLayout">
        {editing ? (
          <Field key="field" crumbs={crumbs} text={text} onText={setText} field={field}
            onKey={(e) => { e.stopPropagation(); if (e.key === 'Enter') { e.preventDefault(); void done() } if (e.key === 'Escape') { e.preventDefault(); onEditing(false) } }}
            onBlur={() => onEditing(false)} />
        ) : (
          <CrumbsNav
            key="crumbs" id="crumbs" aria-label={t('path')}
            title={`${t('pathEdit')} (Ctrl+L)`} onClick={(e) => { if (!(e.target as Element).closest('button:not(:disabled)')) onEditing(true) }}
            className="hover:bg-accent/30 flex h-8 w-full min-w-0 cursor-text items-center rounded-md text-sm transition-colors"
          >
            <AnimatePresence initial={false} mode="popLayout">{crumb(first, 'first')}</AnimatePresence>
            <span ref={mid} data-between className="fades-mid flex min-w-0 shrink items-center justify-end overflow-hidden">
              <AnimatePresence initial={false} mode="popLayout">{between.map((c) => crumb(c, 'between'))}</AnimatePresence>
            </span>
            <AnimatePresence initial={false} mode="popLayout">{last && crumb(last, 'last')}</AnimatePresence>
            <span className="min-w-4 flex-1 self-stretch" aria-hidden />
          </CrumbsNav>
        )}
      </AnimatePresence>
    </div>
  )
}

/** The path written out, to be written over. As it comes, each folder's name glides from its place in the path to its place in the
 *  words, the arrows between turning to slashes, the field's edge fading in round them; then they're the field's own words. Going,
 *  the same back (the path's names glide from here). */
function Field({ crumbs, text, onText, field, onKey, onBlur }: { crumbs: Crumb[]; text: string; onText: (t: string) => void; field: RefObject<HTMLInputElement | null>; onKey: (e: KeyboardEvent) => void; onBlur: () => void }) {
  const here = useIsPresent(), [settled, setSettled] = useState(false)
  useEffect(() => { const k = setTimeout(() => setSettled(true), 280); return () => clearTimeout(k) }, [])
  const own = here && settled
  return (
    <motion.div data-gone={here ? undefined : ''} className="path-field relative h-8 w-full min-w-0" initial={{ opacity: 1 }} animate={{ opacity: 1 }} exit={{ opacity: 0, transition: { delay: 0.24, duration: 0.06 } }}>
      <motion.span aria-hidden className="bg-card border-primary/60 absolute inset-0 rounded-md border" initial={{ opacity: 0 }} animate={{ opacity: here ? 1 : 0 }} transition={transitions.base} />
      <input ref={field} value={text} onChange={(e) => onText(e.currentTarget.value)} aria-label={t('pathField')} id="path-field" spellCheck={false} autoCapitalize="off" onKeyDown={onKey} onBlur={onBlur}
        style={{ color: own ? undefined : 'transparent' }} className="relative h-8 w-full min-w-0 bg-transparent px-2.5 text-sm outline-none" />
      <span aria-hidden data-path-words className="pointer-events-none absolute inset-y-0 right-2.5 left-2.5 flex items-center overflow-hidden text-sm whitespace-pre transition-opacity duration-100" style={{ opacity: own ? 0 : 1 }}>
        {crumbs.map((c) => (
          <Fragment key={c.key}>
            <motion.span initial={{ opacity: 0 }} animate={{ opacity: here ? 1 : 0 }} transition={transitions.base}>/</motion.span>
            <span data-word={c.key} data-crumb-label className="inline-block">{c.label}</span>
          </Fragment>
        ))}
      </span>
    </motion.div>
  )
}

/** The path's names and arrows. Going (to the field), the names leave at once (theirs glide on, in the field) and the arrows fade out,
 *  as the field's slashes fade in */
function CrumbsNav({ children, ...rest }: React.ComponentProps<typeof motion.nav>) {
  const here = useIsPresent()
  return (
    <motion.nav {...rest} data-gone={here ? undefined : ''} initial={{ opacity: 1 }} animate={{ opacity: 1 }} exit={{ opacity: 0, transition: { delay: 0.2, duration: 0.05 } }}>
      {children}
    </motion.nav>
  )
}
