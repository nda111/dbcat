// askcat in dbcat (corecat 1.13's CommandWindow: csw-studio's task 04, the same window in every app): askcat's cat sits at the bottom
// right, holding a server in dbcat's blue; a click on it, or ⌘K / Ctrl+K, opens the box, about what's picked, else the place open,
// else all of dbcat. The menus' "Ask askcat" and Quick look's button open it about those (openCommand). The cat and the box are
// askcat's, in askcat's cornflower: dbcat's blue is only on what the cat holds. A change askcat wants to make is a card first, every
// time, the rows it would change marked in the list as it waits (preview).
//
// What it's given: each thing as a reference (its id, and where it is as dbcat shows it), never its contents; askcat reads and changes
// them with dbcat's tools, as the person may. A file locked with the vault: its name shown as "Locked", and the tools never open it.
import { createAsk } from '@corecat/client'
import { AskcatMark, CommandWindow, openCommand, type CommandSuggestion, type PreviewCard, type ScopeItem } from '@corecat/ui/ask'
import { Button } from '@corecat/ui/components/button'
import { useEffect, useRef, useState } from 'react'
import { useConn } from './hub'
import { currentLang, t } from './i18n'
import { flat, pathOf, useStore, type Item } from './store'

/** At most this many things named in a scope (corecat's scope part takes 50) */
const MOST = 50
const ask = createAsk('dbcat')

/** Whether askcat may be asked here: it's on the server and not turned off (for this account or not: the box says why it can't) */
export function useAskable() {
  const conn = useConn(), uid = conn.hub.user?.id ?? 0, server = conn.hub.server ?? ''
  const [on, setOn] = useState(false)
  useEffect(() => {
    if (!uid || !server) return setOn(false)
    let live = true
    const look = () => ask.status().then((s) => live && setOn(s.ready || !['none', 'off', 'offline'].includes(s.why)), () => live && setOn(false))
    // (looked at again as the page is come back to: askcat turned on, or off, in another tab meanwhile)
    const back = () => { if (document.visibilityState === 'visible') void look() }
    void look(); document.addEventListener('visibilitychange', back)
    return () => { live = false; document.removeEventListener('visibilitychange', back) }
  }, [uid, server])
  return on
}

const nameOf = (n: Item) => (n.name_locked ? t('lockedName') : n.name)

/** Those picked, as a scope: each by its id, with where it is (the place open's path, if they're in it) */
export function pickedScope(ns: Item[], where: string[] | null): ScopeItem {
  const items = ns.slice(0, MOST).map((n) => ({ id: n.id, label: where ? [...where, nameOf(n)].join('/') : nameOf(n) }))
  return { id: 'picked', of: 'picked', label: ns.length === 1 ? nameOf(ns[0]!) : t('scopePicked', { n: String(ns.length) }), items, ...(ns.length > MOST ? { more: ns.length - MOST } : {}), needs: ['items'] }
}

/** The command window opened about these (the menus' "Ask askcat", Quick look's button) */
export function askAbout(ns: Item[], where: string[] | null) {
  if (ns.length) openCommand({ scope: pickedScope(ns, where) })
}

/** What the cat holds in dbcat: a server, in dbcat's blue, over its belly (the cat's 120×140 box) */
const SERVER = (
  <g>
    <rect x="36" y="80" width="48" height="40" rx="6" fill="#1d5fbf" />
    {[0, 1, 2].map((i) => (
      <g key={i}>
        <rect x="42" y={86 + i * 11} width="36" height="7" rx="2" fill="#fff" opacity="0.22" />
        <circle cx="73" cy={89.5 + i * 11} r="1.7" fill={i === 0 ? '#8fe3a1' : '#fff'} opacity={i === 0 ? 1 : 0.7} />
      </g>
    ))}
  </g>
)

/** The rows a card would change, marked in the list while it waits (its ticks followed); the function clearing them. Rows drawn
 *  while it waits (a folder gone into, the list shown as a grid, the list come back) are marked as they come */
function mark(card: PreviewCard, answer: Record<string, unknown> | null): () => void {
  const ticked = answer && Array.isArray(answer.items) ? (answer.items as string[]) : null
  const named = [card.args.id, card.args.path, ...(Array.isArray(card.args.paths) ? card.args.paths : [])].filter((x): x is string => typeof x === 'string')
  const ids = new Set(ticked ?? [...card.marks, ...named])
  const apply = () => {
    for (const r of document.querySelectorAll<HTMLElement>('[data-row]')) if (ids.has(r.dataset.row!) && r.dataset.askMark === undefined) r.dataset.askMark = ''
  }
  let frame = 0
  const watch = new MutationObserver(() => { if (!frame) frame = requestAnimationFrame(() => { frame = 0; apply() }) })
  apply(); watch.observe(document.body, { childList: true, subtree: true })
  return () => {
    watch.disconnect(); cancelAnimationFrame(frame)
    for (const r of document.querySelectorAll<HTMLElement>('[data-row][data-ask-mark]')) delete r.dataset.askMark
  }
}

const SUGGEST = {
  picked: ['sugSummarize', 'sugIntoFolder', 'sugRename'],
  place: ['sugTidy', 'sugBiggest', 'sugFind'],
  app: ['sugRecentPdfs', 'sugTrash', 'sugShared'],
} as const

/** askcat's cat and its box, for the whole page (none where askcat isn't on the server: corecat's) */
export function DbcatCommand() {
  const s = useStore(), conn = useConn(), now = useRef(s)
  now.current = s
  const scope = (): ScopeItem[] => {
    const st = now.current, v = st.shownView, where = flat(v) ? null : pathOf(v)
    const out: ScopeItem[] = []
    const picked = st.nodes.filter((n) => st.picked.has(n.id))
    if (picked.length) out.push(pickedScope(picked, where))
    const here = flat(v) ? (v.kind === 'find' ? t('scopeFound', { text: v.text }) : t(v.kind)) : where!.join('/')
    const at = !flat(v) ? v.trail.at(-1) : undefined
    out.push({ id: 'place', of: 'place', label: flat(v) ? here : (where!.at(-1) ?? here), ...(at ? { items: [{ id: at.id, label: here }] } : {}), ref: here })
    out.push({ id: 'app', of: 'app', label: t('scopeAll') })
    return out
  }
  // (the uploads' panel, at the bottom right too while files go up: the cat sits above it)
  const [bottom, setBottom] = useState<number | undefined>(undefined), going = s.uploads.length > 0
  useEffect(() => {
    const el = document.getElementById('uploads')
    if (!going || !el) return setBottom(undefined)
    const fit = () => setBottom(Math.round(window.innerHeight - el.getBoundingClientRect().top + 8))
    const watch = new ResizeObserver(fit)
    watch.observe(el); fit()
    // (the window's height changed: the panel moves with the bottom, its size the same)
    window.addEventListener('resize', fit)
    return () => { watch.disconnect(); window.removeEventListener('resize', fit) }
  }, [going])
  const suggestions = (sc: ScopeItem | null): CommandSuggestion[] =>
    SUGGEST[sc?.of ?? 'app'].map((k) => ({ label: t(k), prompt: t(`${k}Prompt`) }))
  return <CommandWindow app="dbcat" ask={ask} lang={currentLang()} account={conn.hub.user?.id} item={{ at: 'paws', svg: SERVER }} scope={scope} suggestions={suggestions}
    place={bottom === undefined ? undefined : { bottom }} preview={(card, answer) => mark(card, answer as Record<string, unknown> | null)} />
}

/** Quick look's button that opens it about the file looked at: askcat's mark, in askcat's colour (its small text's, #4a72d8) */
export function AskButton({ id, onClick, size = 'icon-sm' }: { id: string; onClick: (at: HTMLElement) => void; size?: 'icon-sm' | 'icon' }) {
  return (
    <Button size={size} variant="ghost" id={id} aria-label={t('ask')} title={t('ask')} data-ask onClick={(e) => onClick(e.currentTarget)}
      className="text-[#4a72d8] hover:bg-[#6495ed]/12 hover:text-[#4a72d8] dark:text-[#8eaaf2] dark:hover:text-[#8eaaf2]">
      <AskcatMark className="size-[18px]" />
    </Button>
  )
}
