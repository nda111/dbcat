// dbcat's dialogs: a name (a new folder, renaming), where to move to, a file's versions, sharing, links.
import { useEffect, useState, type ReactNode } from 'react'
import { toast } from 'sonner'
import { Button } from '@corecat/ui/components/button'
import { confirm } from '@corecat/ui/components/confirm'
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from '@corecat/ui/components/dialog'
import { Grows } from '@corecat/ui/components/grows'
import { Input } from '@corecat/ui/components/input'
import { transitions } from '@corecat/ui/motion'
import { cn } from 'cn'
import { AnimatePresence, motion } from 'motion/react'
import { ChevronRight, Copy, Folder, Trash2 } from 'lucide-react'
import { FilesError, type Node } from '@corecat/client/files'
import { hub } from './hub'
import { bytes, t, when } from './i18n'
import { useLast } from './last'
import { files, moveInto, now, openFile, restoreVersion, spaceName, why, type Crumb, type Item } from './store'

/** A field in dbcat's look (bibcat's): the card's colour, its edge in dbcat's blue while it's written in */
export const FIELD = 'bg-card h-9 w-full min-w-0 rounded-md border px-2.5 text-sm outline-none transition-[border-color,box-shadow] duration-200 focus:border-primary/60 focus:ring-3 focus:ring-primary/15 placeholder:text-muted-foreground'
/** An error said under what it's about: it grows in, and out */
const Said = ({ text }: { text: string }) => <Grows when={!!text} gap={0}><p className="text-destructive text-sm">{text}</p></Grows>

function Shell({ open, onClose, title, text, children, id }: { open: boolean; onClose: () => void; title: string; text?: string; children: ReactNode; id: string }) {
  return (
    <Dialog open={open} onOpenChange={(o) => { if (!o) onClose() }}>
      <DialogContent id={id} className="sm:max-w-md">
        <DialogHeader>
          <DialogTitle>{title}</DialogTitle>
          {text ? <DialogDescription>{text}</DialogDescription> : <DialogDescription className="sr-only">{title}</DialogDescription>}
        </DialogHeader>
        {children}
      </DialogContent>
    </Dialog>
  )
}

/** A name: a new folder's, or a new one for something. Its field in dbcat's look; what's wrong grows in under it */
export function NameDialog({ open, title, start, onClose, onSave }: { open: boolean; title: string; start: string; onClose: () => void; onSave: (name: string) => Promise<void> }) {
  const [name, setName] = useState(start), [busy, setBusy] = useState(false), [err, setErr] = useState('')
  useEffect(() => { if (open) { setName(start); setErr('') } }, [open, start])
  const save = async () => {
    if (!name.trim()) return
    setBusy(true)
    try { await onSave(name.trim()); onClose() } catch (e) { setErr(why(e)) } finally { setBusy(false) }
  }
  return (
    <Shell open={open} onClose={onClose} title={title} id="dialog-name">
      <form onSubmit={(e) => { e.preventDefault(); void save() }} className="grid gap-3">
        {/* (on a phone corecat's dialog doesn't focus it by itself: no keyboard over the dialog till it's tapped) */}
        <input autoFocus value={name} onChange={(e) => { setName(e.target.value); setErr('') }} aria-label={t('name')} placeholder={t('folderName')} aria-invalid={!!err || undefined}
          onFocus={(e) => { const dot = e.target.value.lastIndexOf('.'); e.target.setSelectionRange(0, dot > 0 ? dot : e.target.value.length) }}
          className={cn(FIELD, err && 'border-destructive focus:border-destructive focus:ring-destructive/15')} />
        <Said text={err} />
        <DialogFooter>
          <Button type="button" variant="outline" onClick={onClose}>{t('cancel')}</Button>
          <Button type="submit" disabled={busy || !name.trim()}>{t('save')}</Button>
        </DialogFooter>
      </form>
    </Shell>
  )
}

/** A file's versions: each downloaded, made the file again, or deleted for good (one, or all the earlier ones: corecat 1.13) */
export function VersionsDialog({ node: asked, onClose }: { node: Node | null; onClose: () => void }) {
  const node = useLast(asked)
  const [list, setList] = useState<{ object: string; at: number; size: number }[] | null>(null), [err, setErr] = useState('')
  useEffect(() => { if (asked) { setList(null); setErr(''); files.versions(asked.id).then(setList, (e) => setErr(why(e))) } }, [asked])
  const back = async (object: string) => {
    onClose()
    await restoreVersion(node!, object)
  }
  const drop = async (object?: string) => {
    const n = list?.length ?? 0
    const yes = await confirm({ title: object ? t('versionDeleteTitle') : t('versionsDeleteTitle', { n: String(n) }), text: t('purgeText'), ok: t('versionDelete'), danger: true })
    if (!yes) return
    setErr('')
    try {
      const r = await hub.api('DELETE', `/api/dbcat/store/${node!.id}/versions${object ? `/${object}` : ''}`)
      if (r.status >= 400) throw new FilesError(r.status, String((r.body as { detail?: unknown } | null)?.detail ?? r.status))
      setList((r.body as { versions: { object: string; at: number; size: number }[] }).versions)
      toast(t(object ? 'versionDeleted' : 'versionsDeleted'))
    } catch (e) { setErr(why(e)) }
  }
  return (
    <Shell open={!!asked} onClose={onClose} title={node ? t('versionsTitle', { name: node.name }) : ''} id="dialog-versions">
      <ul className="divide-y rounded-md border text-sm">
        {node && <li className="flex items-center gap-2 px-3 py-2"><span className="flex-1 font-medium">{t('versionNow')}</span><span className="text-muted-foreground">{bytes(node.size ?? 0)} · {when(node.changed)}</span></li>}
        {list?.length === 0 && <li className="text-muted-foreground px-3 py-2">{t('versionsNone')}</li>}
        {list?.map((v) => (
          <li key={v.object} className="flex items-center gap-2 px-3 py-2">
            <span className="flex-1">{when(v.at)}</span><span className="text-muted-foreground">{bytes(v.size)}</span>
            <Button size="xs" variant="outline" onClick={() => void openFile(node!, true, v.object).catch((e) => setErr(why(e)))}>{t('download')}</Button>
            <Button size="xs" variant="outline" onClick={() => void back(v.object)}>{t('restore')}</Button>
            <Button size="icon-xs" variant="ghost" aria-label={t('versionDelete')} title={t('versionDelete')} data-version-delete onClick={() => void drop(v.object)}><Trash2 /></Button>
          </li>
        ))}
      </ul>
      {!!list?.length && list.length > 1 && <Button size="sm" variant="ghost" className="text-destructive self-start" data-versions-delete onClick={() => void drop()}>{t('versionsDelete')}</Button>}
      <Said text={err} />
    </Shell>
  )
}

type Link = { id: string; expires: number | null; password: boolean; at: number; opened: number }
// (a link made or taken back: its row grows in, or shrinks away, those below going along)
const ROW = { initial: { opacity: 0, height: 0 }, animate: { opacity: 1, height: 'auto' }, exit: { opacity: 0, height: 0 }, transition: transitions.base }
/** Links anyone may open: made (its address shown once), and taken back */
export function LinkDialog({ node: asked, onClose }: { node: Node | null; onClose: () => void }) {
  const node = useLast(asked)
  const [list, setList] = useState<Link[] | null>(null), [pw, setPw] = useState(''), [days, setDays] = useState(''), [made, setMade] = useState(''), [err, setErr] = useState(''), [busy, setBusy] = useState(false)
  const load = () => files.links(node!.id).then(setList, (e) => setErr(why(e)))
  useEffect(() => { if (asked) { setList(null); setErr(''); setPw(''); setDays(''); setMade(''); void load() } }, [asked]) // eslint-disable-line react-hooks/exhaustive-deps
  const make = async () => {
    setErr(''); setBusy(true)
    try {
      const d = parseInt(days, 10)
      const r = await files.link(node!.id, { password: pw || undefined, expires: d > 0 ? Date.now() / 1000 + d * 86400 : undefined })
      setMade(`${(hub.state.server ?? '').replace(/\/$/, '')}/link#${r.token}`)
      setPw(''); setDays('')
      await load()
    } catch (e) { setErr(why(e)) } finally { setBusy(false) }
  }
  const takeBack = (l: Link) => {
    setList((now) => now?.filter((x) => x.id !== l.id) ?? null) // (gone at once, shrinking; back if the server says no)
    void files.unlink(l.id).then(load, (e) => { setErr(why(e)); void load() })
  }
  const copy = () => void navigator.clipboard.writeText(made).then(() => toast(t('linkCopied')))
  return (
    <Shell open={!!asked} onClose={onClose} title={t('linkTitle')} text={t('linkText')} id="dialog-link">
      <form className="grid gap-2" onSubmit={(e) => { e.preventDefault(); void make() }}>
        <div className="flex gap-2">
          <input type="password" value={pw} onChange={(e) => setPw(e.target.value)} placeholder={t('linkPassword')} aria-label={t('linkPassword')} autoComplete="new-password" className={cn(FIELD, 'flex-1')} />
          <input inputMode="numeric" value={days} onChange={(e) => setDays(e.target.value.replace(/\D/g, ''))} placeholder={t('linkDays')} aria-label={t('linkDays')} className={cn(FIELD, 'w-40')} />
        </div>
        <Button type="submit" className="justify-self-end" disabled={busy}>{t('linkMake')}</Button>
      </form>
      <Grows when={!!made}>
        <div className="grid gap-1.5 rounded-md border p-2.5 text-sm" id="link-made">
          <p className="text-muted-foreground">{t('linkMade')}</p>
          <div className="flex gap-2"><Input readOnly value={made} onFocus={(e) => e.target.select()} className="flex-1 font-mono text-xs" /><Button size="sm" variant="outline" onClick={copy}><Copy />{t('linkCopy')}</Button></div>
        </div>
      </Grows>
      <div className="rounded-md border text-sm" id="link-list">
        <AnimatePresence initial={false}>
          {list?.length === 0 && <motion.p key="none" {...ROW} className="text-muted-foreground overflow-hidden"><span className="block px-3 py-2">{t('linkNone')}</span></motion.p>}
          {list?.map((l, k) => (
            <motion.div key={l.id} layout="position" {...ROW} className="overflow-hidden" data-link={l.id}>
              <div className={cn('flex items-center gap-2 px-3 py-2', k > 0 && 'border-t')}>
                <span className="flex-1">{when(l.at)} · {l.expires ? t('linkEnds', { when: when(l.expires) }) : t('linkForever')}{l.password ? ` · ${t('linkWithPw')}` : ''}</span>
                <span className="text-muted-foreground">{t('linkOpened', { n: String(l.opened) })}</span>
                <Button size="icon-xs" variant="ghost" title={t('linkGone')} aria-label={t('linkGone')} onClick={() => takeBack(l)}><Trash2 /></Button>
              </div>
            </motion.div>
          ))}
        </AnimatePresence>
      </div>
      <Said text={err} />
    </Shell>
  )
}
