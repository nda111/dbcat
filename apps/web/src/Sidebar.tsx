// The side, as bibcat's: dbcat's name at the top; the places (My files, what's shared with the account, the trash with how much is in
// it); the favourites; each app's space; and at the bottom the account's use, the account, and the language. A space's top, a favourite
// folder and the trash take what's dragged onto them.
import { ActionMenu } from '@corecat/ui/components/action-menu'
import { AccountButton, AccountDialog } from '@corecat/ui/account'
import { Button } from '@corecat/ui/components/button'
import { ChangingText } from '@corecat/ui/components/changing-text'
import { ChoiceMenu } from '@corecat/ui/components/choice-menu'
import { ScrollArea } from '@corecat/ui/components/scroll-area'
import { transitions } from '@corecat/ui/motion'
import { cn } from 'cn'
import { AppWindow, Clock, Folder, Languages, Star, Trash2, Users } from 'lucide-react'
import { SIDE_LABEL, SIDE_ROW, SideFoot, SideHead, SideRow } from '@corecat/ui/components/app-sidebar'
import { AnimatePresence, motion } from 'motion/react'
import { useState, type ReactNode } from 'react'
import { item } from './commands'
import { FadeText } from './FadeText'
import { IconOf } from './FileList'
import { connect, hubName, manageUrl, photo, useConn } from './hub'
import { bytes, currentLang, LANGS, setLang, t, useLang } from './i18n'
import { Logo } from './icons'
import { go, goTo, openFile, star, useStore, why, type Item, type View } from './store'
import { toast } from 'sonner'
import { AboutDialog } from './About'
import { MailButton } from './mail'
import { NEWS, RELEASES } from './news'
import { install, useInstallable } from './install'

/** How full, as a colour: blue when there's plenty of room, then green, yellow, orange, red as it fills (each blended into the next) */
const STOPS = ['#2f6fd0', '#1f9d55', '#e2b203', '#f08a24', '#e5484d']
export function fullness(part: number) {
  const at = Math.max(0, Math.min(1, part)) * (STOPS.length - 1), k = Math.min(STOPS.length - 2, Math.floor(at)), f = Math.round((at - k) * 100)
  return `color-mix(in oklch, ${STOPS[k + 1]} ${f}%, ${STOPS[k]})`
}

// (a row that comes and goes: it grows from nothing, and shrinks back)
const grows = (key: string, children: ReactNode) => (
  <motion.div key={key} layout="position" initial={{ opacity: 0, height: 0 }} animate={{ opacity: 1, height: 'auto' }} exit={{ opacity: 0, height: 0 }} transition={transitions.base} className="overflow-hidden">{children}</motion.div>
)

export function Sidebar({ connected, onPicked }: { connected: boolean; /** one chosen (in a drawer: it closes) */ onPicked?: () => void }) {
  const s = useStore(), conn = useConn(), lang = useLang(), [account, setAccount] = useState(false), [about, setAbout] = useState(false), installable = useInstallable()
  const v = s.view
  const to = (view: View) => { void go(view); onPicked?.() }
  // (corecat's rows, as every app's; those that take what's dragged onto them lit while it's over them)
  const row = (on: boolean, icon: ReactNode, label: ReactNode, click: () => void, extra: { id?: string; n?: number; drop?: string } = {}) => (
    <SideRow id={extra.id} data-drop={extra.drop} active={on} icon={icon} label={<FadeText>{label}</FadeText>} onClick={click}
      className="data-[drop-into]:bg-primary/15 data-[drop-into]:ring-primary/50 transition-[background-color,color,box-shadow] duration-200 data-[drop-into]:ring-2"
      end={extra.n !== undefined ? <span className="text-muted-foreground shrink-0 text-[11px] whitespace-nowrap tabular-nums">{extra.n ? <ChangingText keeps="digits" text={String(extra.n)} /> : ''}</span> : undefined} />
  )
  const heading = (text: string, icon?: ReactNode) => <h2 className="text-muted-foreground mt-4 flex h-7 items-center gap-1.5 px-3 text-xs font-medium">{icon}{text}</h2>
  const mine = s.spaces.find((x) => x.space === 'files'), apps = s.spaces.filter((x) => x.space.startsWith('apps/'))
  const openStar = (n: Item) => { if (n.kind === 'folder') void goTo(n).then(() => onPicked?.()); else void openFile(n).catch((e) => toast.error(why(e))) }
  const u = s.usage, part = u && u.quota >= 0 ? Math.min(1, u.used / Math.max(1, u.quota)) : 0

  return (
    <nav aria-label={t('places')} className="bg-muted flex h-full min-h-0 flex-col">
      {!onPicked && <SideHead logo={<Logo />} name="dbcat" />}
      <ScrollArea slim className="flex-1">
        {connected && !s.absent && (
          <div className="flex flex-col gap-0.5 px-2 pt-1 pb-3">
            {row(v.kind === 'space' && v.space === 'files', <Folder />, t('myFiles'), () => to({ kind: 'space', space: 'files', trail: [] }), { id: 'nav-files', drop: mine && `folder ${mine.root.id}` })}
            <AnimatePresence initial={false}>{s.recent && grows('recent', row(v.kind === 'recent', <Clock />, t('recent'), () => to({ kind: 'recent' }), { id: 'nav-recent' }))}</AnimatePresence>
            {row(v.kind === 'shared', <Users />, t('shared'), () => to({ kind: 'shared', trail: [] }), { id: 'nav-shared' })}
            {row(v.kind === 'trash', <Trash2 />, t('trash'), () => to({ kind: 'trash' }), { id: 'nav-trash', n: s.trashed, drop: 'trash' })}
            <AnimatePresence initial={false}>
              {s.stars && grows('stars', heading(t('favourites'), <Star className="size-3.5" />))}
              {s.stars?.map((n) => grows(`star ${n.id}`, (
                <ActionMenu groups={[[item('unstar', () => void star([n], false))]]}>
                  <div data-star={n.id}>{row(false, <IconOf n={n} />, n.name, () => openStar(n), { drop: n.kind === 'folder' ? `folder ${n.id}` : undefined })}</div>
                </ActionMenu>
              )))}
              {s.stars?.length === 0 && grows('stars-none', <p className="text-muted-foreground px-3 py-1 text-xs break-keep" id="stars-none">{t('favouritesNone')}</p>)}
            </AnimatePresence>
            <AnimatePresence initial={false}>
              {apps.length > 0 && grows('apps', heading(t('apps')))}
              {apps.map((a) => grows(a.space, row(v.kind === 'space' && v.space === a.space, <AppWindow />, a.space.slice(5), () => to({ kind: 'space', space: a.space, trail: [] }), { id: `nav-${a.space.replace('/', '-')}`, drop: `folder ${a.root.id}` })))}
            </AnimatePresence>
          </div>
        )}
      </ScrollArea>
      <div className="flex shrink-0 flex-col gap-0.5 border-t px-2 py-2">
        {connected && !s.absent && u && (
          <div className="px-3 pt-1 pb-2 text-xs" id="usage" title={u.quota >= 0 ? `${Math.round(part * 100)}%` : undefined}>
            {u.quota >= 0 && (
              <div className="bg-foreground/15 mb-1.5 h-1.5 overflow-hidden rounded-full" role="meter" aria-valuemin={0} aria-valuemax={u.quota} aria-valuenow={u.used} aria-label={t('storage')}>
                {/* (from empty, it fills to what's used, and fills or empties as that changes; its colour from blue, through green, yellow and
                    orange, to red as it fills) */}
                <motion.div data-fill className="h-full rounded-full transition-[background-color] duration-500" initial={{ width: '0%' }} animate={{ width: `${Math.max(part > 0 ? 2 : 0, part * 100)}%` }}
                  transition={{ duration: 0.7, ease: [0.22, 1, 0.36, 1] }} style={{ backgroundColor: fullness(part) }} />
              </div>
            )}
            <span className="text-muted-foreground">{u.quota >= 0 ? t('used', { used: bytes(u.used), quota: bytes(u.quota) }) : t('usedNoLimit', { used: bytes(u.used) })}</span>
          </div>
        )}
        {/* (the foot, as every app's: Install the app, Mailbox, Account, Language, About; corecat's words) */}
        <SideFoot lang={currentLang()} news={NEWS} releases={RELEASES}
          install={installable ? () => void install().then((done) => { if (done) toast.success(t('installed')) }) : null}
          mail={<MailButton className={SIDE_ROW} />}
          account={conn.hub.hub ? <AccountButton conn={conn} lang={currentLang()} photo={photo} onOpen={() => setAccount(true)} className={SIDE_ROW} labelClassName={SIDE_LABEL} /> : null}
          language={(
            <ChoiceMenu fit label={t('language')} value={lang} options={[{ value: 'auto', label: t('languageAuto') }, ...LANGS]} onChange={setLang}>
              <SideRow id="language" icon={<Languages />} label={LANGS.find((l) => l.value === currentLang())!.label} />
            </ChoiceMenu>
          )}
          about={() => setAbout(true)} />
        <AccountDialog open={account} onClose={() => setAccount(false)} conn={conn} lang={currentLang()} app="dbcat" logo={<Logo className="text-primary size-[22px] shrink-0" />}
          intro={t('accountIntro')} photo={photo} onConnect={connect} hubName={hubName()} manageUrl={manageUrl()}
          storage={u ? { used: u.used, quota: u.quota, trashed: s.trashed, uploading: s.uploads.filter((x) => x.stage === 'hash' || x.stage === 'send').length } : undefined} />
        <AboutDialog open={about} onClose={() => setAbout(false)} />
      </div>
    </nav>
  )
}
