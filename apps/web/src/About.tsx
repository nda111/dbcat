// What dbcat is, how new it is, where the files are kept, and where more about it is (as bibcat's About)
import { Button } from '@corecat/ui/components/button'
import { Dialog, DialogContent, DialogFooter, DialogHeader, DialogTitle } from '@corecat/ui/components/dialog'
import type { ReactNode } from 'react'
import { useConn } from './hub'
import { currentLang, t } from './i18n'
import { Logo } from './icons'
import { install, useInstallable } from './install'

const CODE = 'github.com/nda111/dbcat'

export function AboutDialog({ open, onClose }: { open: boolean; onClose: () => void }) {
  const installable = useInstallable(), conn = useConn()
  const link = (to: string, text: string) => <a href={to} target="_blank" rel="noopener noreferrer" className="text-primary rounded-xs underline-offset-2 outline-none hover:underline">{text}</a>
  const server = conn.hub.server ? new URL(conn.hub.server).host : null
  const rows = [
    [t('aboutVersionHead'), `${__VERSION__} · ${new Date(__BUILT__).toLocaleDateString(currentLang(), { dateStyle: 'long' })}`],
    [t('aboutKept'), server ? t('aboutServer', { host: server }) : t('aboutNone')],
    ...(installable ? [[t('aboutApp'), <Button key="app" size="xs" variant="outline" className="mt-0.5" onClick={() => void install()}>{t('installApp')}</Button>] as const] : []),
    [t('aboutSource'), link(`https://${CODE}`, CODE)],
    [t('aboutPrivacy'), link('privacy.html', t('aboutPrivacyText'))],
    [t('aboutIssues'), link(`https://${CODE}/issues`, `${CODE}/issues`)],
    [t('aboutOthers'), link('licenses.txt', t('aboutOthersText'))],
  ] as (readonly [string, ReactNode])[]
  return (
    <Dialog open={open} onOpenChange={(now) => { if (!now) onClose() }}>
      <DialogContent id="about" showCloseButton={false} aria-describedby={undefined} className="sm:max-w-md">
        <DialogHeader><DialogTitle className="flex items-center gap-2.5"><Logo className="text-primary size-8" /> {t('about')}</DialogTitle></DialogHeader>
        <p className="text-muted-foreground text-sm break-keep">{t('aboutText')}</p>
        <dl className="flex flex-col gap-3 text-sm">
          {rows.map(([name, value]) => <div key={name}><dt className="text-muted-foreground text-xs">{name}</dt><dd className="mt-0.5 break-words select-text">{value}</dd></div>)}
        </dl>
        <DialogFooter className="items-center sm:justify-between"><span className="text-muted-foreground text-xs">© 2026 Yu Geunhyeok · {link(`https://${CODE}/blob/main/LICENSE`, 'AGPL-3.0')}</span><Button autoFocus onClick={onClose}>{t('close')}</Button></DialogFooter>
      </DialogContent>
    </Dialog>
  )
}
