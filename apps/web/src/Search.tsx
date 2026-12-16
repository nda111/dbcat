// The search at the head, as bibcat's (and tabcat's): a glass until it's wanted; pressed (or Ctrl+F, or /), it stretches into a field, a
// little past and back; left empty, its words fade and it glides back round the glass, and gives a little squish as it stops. What's
// found is a place like any other (store.ts: `find`), shown as it's typed. Enter or ↓: to the first of them, the keys going on from
// there; Escape, or emptied: back where one was.
import { cn } from 'cn'
import { Search, X } from 'lucide-react'
import { AnimatePresence, motion } from 'motion/react'
import { useEffect, useRef, useState, type ReactNode, type RefObject } from 'react'
import { t } from './i18n'

export function SearchBox({ text, onText, field, onOpen, onDone }: { text: string; onText: (text: string) => void; field: RefObject<HTMLInputElement | null>; /** open or not (a phone's head is the search only then) */ onOpen: (open: boolean) => void; /** to what's found */ onDone: () => void }) {
  const [open, setOpen] = useState(false), wide = open || !!text, [settle, setSettle] = useState(false), box = useRef<HTMLLabelElement>(null)
  useEffect(() => onOpen(wide), [wide])
  return (
    <label
      ref={box} id="search" data-search={wide ? 'open' : 'closed'} data-settle={settle || undefined}
      onClick={() => { setOpen(true); field.current?.focus() }}
      onTransitionEnd={(e) => { if (e.propertyName === 'width' && e.target === box.current && !wide) setSettle(true) }} onAnimationEnd={() => setSettle(false)}
      className={cn('search-box bg-card flex h-8 shrink-0 cursor-text items-center overflow-hidden rounded-full border', wide ? '' : 'hover:bg-accent/60 cursor-pointer border-transparent bg-transparent')}
      title={wide ? undefined : `${t('search')} (Ctrl+F)`}
    >
      <Search className="text-muted-foreground mx-[8px] size-4 shrink-0" />
      <input
        ref={field} type="search" value={text} onChange={(e) => onText(e.currentTarget.value)} placeholder={t('search')} aria-label={t('search')} tabIndex={wide ? 0 : -1} autoComplete="off" spellCheck={false}
        onFocus={() => setOpen(true)} onBlur={() => setOpen(false)}
        onKeyDown={(e) => {
          if (e.nativeEvent.isComposing) return // (Enter ends a Hangul syllable first)
          if (e.key === 'Escape') { e.preventDefault(); e.stopPropagation(); onText(''); e.currentTarget.blur() }
          else if ((e.key === 'Enter' || e.key === 'ArrowDown') && text.trim()) { e.preventDefault(); e.stopPropagation(); onDone() }
        }}
        className="search-words min-w-0 flex-1 bg-transparent text-sm outline-none"
      />
      <AnimatePresence>{text && <motion.button key="clear" type="button" id="search-clear" aria-label={t('clear')} initial={{ opacity: 0, scale: 0.6 }} animate={{ opacity: 1, scale: 1 }} exit={{ opacity: 0, scale: 0.6 }} onClick={(e) => { e.preventDefault(); e.stopPropagation(); onText(''); field.current?.focus() }} className="mr-2 shrink-0"><X className="text-muted-foreground size-3.5" /></motion.button>}</AnimatePresence>
    </label>
  )
}

/** A name with what was searched for marked in it */
export function marked(name: string, text: string): ReactNode {
  const q = text.trim().toLowerCase(), low = name.toLowerCase()
  if (!q || low.length !== name.length) return name
  const out: ReactNode[] = []
  let at = 0
  for (let k = low.indexOf(q); k >= 0; k = low.indexOf(q, at)) { out.push(name.slice(at, k), <mark key={k} className="text-primary bg-transparent font-semibold">{name.slice(k, k + q.length)}</mark>); at = k + q.length }
  return at ? [...out, name.slice(at)] : name
}
