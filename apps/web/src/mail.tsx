// The mailbox, as bibcat's (corecat's app mail: @corecat/ui/share's MailButton and MailboxDialog, over @corecat/client/share's live
// mail). What comes there for dbcat: a file or folder another account shared with this one ({ kind: 'store-share' }), with Open,
// which goes to it under Shared with me.
import { useEffect, useSyncExternalStore, type ReactNode } from 'react'
import { createShareLive, shareApi, type Mail } from '@corecat/client/share'
import { fillNodes, MailboxDialog, MailButton as CorecatMailButton, ShareUiProvider, type ShareUiConfig } from '@corecat/ui/share'
import { confirm } from '@corecat/ui/components/confirm'
import { hub, useConn } from './hub'
import { currentLang, t, useLang } from './i18n'
import { files, goTo, type Item } from './store'

export const api = shareApi('dbcat', (m, p, b, h) => hub.api(m, p, b, h))
export const live = createShareLive(api)

type Shared = { kind: 'store-share'; node: string; name: string | null; node_kind: 'file' | 'folder'; role: 'viewer' | 'editor' }
const whoOf = (p: { name: string; username: string }) => p.name || p.username
/** "{name} shared “Papers” with you", and Open: there, under Shared with me (gone since: said so) */
function appMail(m: Mail): ReturnType<NonNullable<ShareUiConfig['appMail']>> {
  const b = m.body as Partial<Shared> | null
  if (b?.kind !== 'store-share' || !b.node) return {}
  return {
    text: fillNodes(t('mailShared', { what: b.name ?? t('lockedName') }), { name: <b>{whoOf(m.from)}</b> }),
    act: {
      label: t('open'),
      run: async () => {
        set(false)
        try { await goTo({ ...(await files.get(b.node!)), from: whoOf(m.from) } as Item) } catch { (await import('sonner')).toast.error(t('errNotFound')) }
        return null
      },
    },
  }
}
const config = (lang: 'en' | 'ko'): ShareUiConfig => ({ live, lang, appMail, confirm: (o) => confirm(o) })
export function MailProvider({ children }: { children: ReactNode }) {
  useLang()
  const conn = useConn(), on = !!conn.hub.server && !!conn.hub.user
  useEffect(() => { if (on) live.start() }, [on])
  return <ShareUiProvider config={config(currentLang())}>{children}</ShareUiProvider>
}

let open = false
const told = new Set<() => void>()
const set = (to: boolean) => { open = to; told.forEach((f) => f()) }
const useOpen = () => useSyncExternalStore((f) => { told.add(f); return () => { told.delete(f) } }, () => open)
export const openMailbox = () => set(true)

/** The mailbox, on the page once */
export function Mailbox() {
  const o = useOpen()
  return <MailboxDialog open={o} onClose={() => set(false)} />
}
/** The side's Mailbox button, with its badge (once connected) */
export function MailButton({ className }: { className?: string }) {
  const conn = useConn()
  if (!conn.hub.server || !conn.hub.user) return null
  return <CorecatMailButton onOpen={openMailbox} className={className} labelClassName="min-w-0 flex-1 truncate text-left" />
}
