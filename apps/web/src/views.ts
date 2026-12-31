// askcat's page view tools (corecat 1.13.0, addPageView): what askcat may do to what this page shows, at once and with no card: open a
// folder, show a file where it is, open one, search, sort, show as a list or a grid, pick. Each moves through dbcat's own places (go,
// with its Back and Forward), never changes any file, and says in a few words what's shown now. They're there only while dbcat is open
import { addPageView } from '@corecat/client'
import { useEffect, useRef } from 'react'
import { found, goPath, goTo, lookUp, now, pathOf, pick, search, type Item } from './store'

type Ctl = { sort: (by: string, down: boolean) => void; view: (as: 'list' | 'grid') => void; look: (id: string) => void }
const BY = ['name', 'size', 'type', 'changed', 'made'] as const

const str = (v: unknown) => (typeof v === 'string' ? v.trim() : '')
/** What's shown now, for the model: the place, how many things, which picked */
function shown(): string {
  const s = now(), names = s.nodes.filter((n) => s.picked.has(n.id)).map((n) => n.name)
  const where = s.view.kind === 'find' ? `What's found for “${s.view.text}”` : `“${pathOf(s.view).join('/')}”`
  return `${where} is shown: ${s.nodes.length} thing${s.nodes.length === 1 ? '' : 's'}` + (names.length ? `; picked: ${names.slice(0, 10).join(', ')}${names.length > 10 ? ` and ${names.length - 10} more` : ''}.` : '.')
}
/** One found by its name (exactly, else in part), of this kind */
async function named(name: string, kind: 'file' | 'folder'): Promise<Item | null> {
  const got = (await lookUp(name)).filter((n) => n.kind === kind), low = name.toLocaleLowerCase()
  return got.find((n) => n.name === name) ?? got.find((n) => n.name.toLocaleLowerCase() === low) ?? got.find((n) => n.name.toLocaleLowerCase().includes(low)) ?? null
}
/** The picked one, once it's drawn, scrolled into sight */
function inSight(id: string) {
  requestAnimationFrame(() => requestAnimationFrame(() => document.querySelector(`#list [data-item="${CSS.escape(id)}"]`)?.scrollIntoView({ block: 'nearest' })))
}
/** A file by path or name, shown in its folder, it picked: its id, or why not */
async function reveal(a: Record<string, unknown>): Promise<string | { why: string }> {
  const path = str(a.path), name = str(a.name)
  if (path) {
    if (!(await goPath(path))) return { why: `There is no “${path}”.` }
  } else if (name) {
    const n = await named(name, 'file')
    if (!n) return { why: `No file named like “${name}” was found.` }
    await goTo(n)
  } else return { why: 'Say the file: path or name.' }
  const id = [...now().picked][0]
  if (!id) return { why: `“${path || name}” is a folder, not a file.` }
  inSight(id)
  return id
}

const PLACE = { type: 'string', description: 'A place as dbcat shows it, from the top: "My files/Papers/2026"' }
const NAME = { type: 'string', description: "Its name, or part of it, when the path isn't known: found wherever it is" }

export function usePageViews(ctl: Ctl) {
  const at = useRef(ctl)
  at.current = ctl
  useEffect(() => {
    const offs = [
      addPageView({
        name: 'open_folder', about: "Open a folder of the person's files in dbcat's page (by path, or by its name found anywhere), or the folder a file is in (file).",
        params: { type: 'object', properties: { path: PLACE, name: NAME, file: { type: 'string', description: 'A file (path or name): open the folder it is in, it picked' } } },
        done: { en: 'Opened the folder', ko: '폴더를 열었어요' },
        run: async (a) => {
          if (str(a.file)) { const got = await reveal(str(a.file).includes('/') ? { path: a.file } : { name: a.file }); return typeof got === 'string' ? shown() : got.why }
          const path = str(a.path), name = str(a.name)
          if (path) return (await goPath(path)) ? shown() : `There is no “${path}”.`
          if (!name) return 'Say the folder: path or name.'
          const n = await named(name, 'folder')
          if (!n) return `No folder named like “${name}” was found.`
          await goTo(n)
          return shown()
        },
      }),
      addPageView({
        name: 'reveal_file', about: 'Show a file where it is in dbcat: its folder opened, it picked and scrolled into sight.',
        params: { type: 'object', properties: { path: PLACE, name: NAME } },
        done: { en: 'Showed the file', ko: '파일을 찾아 보여 줬어요' },
        run: async (a) => { const got = await reveal(a); return typeof got === 'string' ? shown() : got.why },
      }),
      addPageView({
        name: 'open_file', about: "Open a file in dbcat's Quick look, to see it (shown where it is first).",
        params: { type: 'object', properties: { path: PLACE, name: NAME } },
        done: { en: 'Opened the file', ko: '파일을 열었어요' },
        run: async (a) => {
          const got = await reveal(a)
          if (typeof got !== 'string') return got.why
          at.current.look(got)
          return `${shown()} It is open in Quick look.`
        },
      }),
      addPageView({
        name: 'search', about: "Search the person's files in dbcat's page, and show what's found (by name, or a text file's text).",
        params: { type: 'object', properties: { text: { type: 'string', description: 'What to search for' } }, required: ['text'] },
        done: { en: 'Searched for “{text}”', ko: '“{text}” 검색 결과를 보여 줬어요' },
        run: async (a) => {
          const text = str(a.text)
          if (!text) return 'Say what to search for.'
          search(text)
          await found()
          return shown()
        },
      }),
      addPageView({
        name: 'sort_by', about: "Sort what dbcat's page shows: by name, size, type, changed or made, up or down.",
        params: { type: 'object', properties: { by: { type: 'string', enum: [...BY] }, order: { type: 'string', enum: ['up', 'down'], description: 'up: A to Z, smallest, oldest first' } }, required: ['by'] },
        done: { en: 'Sorted by {by}', ko: '정렬을 바꿨어요' },
        run: (a) => {
          const by = str(a.by)
          if (!(BY as readonly string[]).includes(by)) return `Sort by one of: ${BY.join(', ')}.`
          at.current.sort(by, str(a.order) === 'down')
          return `Sorted by ${by}, ${str(a.order) === 'down' ? 'down' : 'up'}. ${shown()}`
        },
      }),
      addPageView({
        name: 'view_as', about: "Show dbcat's page as a list or as a grid of pictures.",
        params: { type: 'object', properties: { as: { type: 'string', enum: ['list', 'grid'] } }, required: ['as'] },
        done: { en: 'Shown as a {as}', ko: '보기를 바꿨어요' },
        run: (a) => {
          const as = str(a.as) === 'grid' ? 'grid' : 'list'
          at.current.view(as)
          return `Shown as a ${as}. ${shown()}`
        },
      }),
      addPageView({
        name: 'select', about: "Pick things in what dbcat's page shows now, by their names (all: every one; none: no one), for the person to act on.",
        params: { type: 'object', properties: { names: { type: 'array', items: { type: 'string' }, description: 'Names of things shown now' }, all: { type: 'boolean' }, none: { type: 'boolean' } } },
        done: { en: 'Picked them', ko: '골라 뒀어요' },
        run: (a) => {
          const s = now()
          if (a.none) { pick(new Set()); return shown() }
          const want = Array.isArray(a.names) ? a.names.map(str).filter(Boolean) : []
          const low = new Set(want.map((w) => w.toLocaleLowerCase()))
          const ids = a.all ? s.nodes.map((n) => n.id) : s.nodes.filter((n) => low.has(n.name.toLocaleLowerCase())).map((n) => n.id)
          if (!ids.length) return `None of those is shown here. ${shown()}`
          pick(new Set(ids))
          inSight(ids[0]!)
          const missed = want.filter((w) => !s.nodes.some((n) => n.name.toLocaleLowerCase() === w.toLocaleLowerCase()))
          return shown() + (missed.length ? ` Not shown here: ${missed.join(', ')}.` : '')
        },
      }),
    ]
    return () => { for (const off of offs) off() }
  }, [])
}
