// The server, through the hub (hubcat.ghyeok.com's hidden iframe: @corecat/client), as bibcat's hub.ts: whether this browser is
// connected, to which server and as whom. Only on this computer (localhost, *.localhost: tests, development) another hub may be
// given, in localStorage 'dbcat:hub'.
import { useSyncExternalStore } from 'react'
import { HUB, hub, type HubState } from '@corecat/client'
import { hubOrigin as siteHub } from '@corecat/client/site'
import { forgetRecentCommands } from '@corecat/ui/ask'

export type Me = { id: number; username: string; name: string; avatar: string | null; color?: string; admin?: boolean }
export type Conn = { loaded: boolean; hub: HubState; me: Me | null }

const local = () => ['localhost', '127.0.0.1'].includes(location.hostname) || location.hostname.endsWith('.localhost')
function triedHub() {
  if (!local()) return null
  try { const h = localStorage.getItem('dbcat:hub'); return h ? new URL(h).origin : null } catch { return null }
}
let hubAt: Promise<string | null> | null = null
const hubOrigin = () => (hubAt ??= (async () => triedHub() ?? (['localhost', '127.0.0.1'].includes(location.hostname) ? null : await siteHub().catch(() => null)))())
let hubKnown: string | null = null

let conn: Conn = { loaded: false, hub: hub.state, me: null }
const listeners = new Set<() => void>()
const set = (patch: Partial<Conn>) => { conn = { ...conn, ...patch }; for (const l of listeners) l() }
export const useConn = () => useSyncExternalStore((f) => { listeners.add(f); return () => { listeners.delete(f) } }, () => conn)

// (asked once for each account, and, if that failed, once more when the server's back: not at every 'change', as a question that failed
// makes one too)
let meFor = 0, busOpen = false
async function lookMeUp() {
  const id = conn.hub.user?.id ?? 0, back = conn.hub.bus === 'open' && !busOpen
  busOpen = conn.hub.bus === 'open'
  if (!conn.hub.server || !id) { meFor = 0; if (conn.me) set({ me: null }); return }
  if (meFor === id && (conn.me || !back)) return
  meFor = id
  try {
    const r = await hub.api('GET', '/api/core/me')
    if (meFor === id && r.status < 300) set({ me: r.body as Me })
  } catch { /* (not reached: again once it's back) */ }
}

let started: Promise<Conn> | null = null
export function startHub(): Promise<Conn> {
  started ??= (async () => {
    hubKnown = await hubOrigin()
    if (!hubKnown) { set({ loaded: true }); return conn }
    // (signed out: the hub answered, with no server: the commands asked before go from this browser with the account (csw-studio's
    // CLAUDE.md); offline is no sign-out, and nothing goes)
    hub.on('change', (s) => { if (s.hub && !s.server) forgetRecentCommands(); set({ hub: s }); void lookMeUp() })
    const s = await hub.ready({ hub: hubKnown, wait: 8000 }).catch(() => hub.state)
    set({ loaded: true, hub: s })
    await lookMeUp()
    return conn
  })()
  return started
}

export const connect = () => hub.connect(location.href)
export const manageUrl = () => `${hubKnown ?? HUB}/account/`
export const hubName = () => new URL(hubKnown ?? HUB).host

const photos = new Map<string, Promise<string | null>>()
export function photo(me: Me | null): Promise<string | null> {
  if (!me?.avatar) return Promise.resolve(null)
  if (!photos.has(me.avatar)) photos.set(me.avatar, hub.download(me.avatar).then((r) => (r.status < 300 && r.body instanceof Blob ? URL.createObjectURL(r.body) : null), () => null))
  return photos.get(me.avatar)!
}
export { hub }
