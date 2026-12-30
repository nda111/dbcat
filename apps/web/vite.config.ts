import { existsSync, readdirSync, readFileSync, realpathSync, writeFileSync } from 'node:fs'
import { dirname } from 'node:path'
import { fileURLToPath } from 'node:url'
import tailwindcss from '@tailwindcss/vite'
import react from '@vitejs/plugin-react'
import corecatUi from '@corecat/ui/vite'
import { defineConfig, type Plugin } from 'vite'

// The published page connects nowhere but its own site. The one frame of another site it puts in is the hub (src/hub.ts: the user's
// server is reached through it, by messages); a file's bytes come straight from the server by a signed address (a download: a page
// the browser goes to, not a request of this page's), so nothing else is let in. (And a hub on this computer, for the tests.)
// The published page connects nowhere but its own site and the user's server, which isn't known as this is built (https:; a file
// locked in the browser is read straight from it by its signed address: corecat's openLocked fetches only that, sending nothing of the
// page; pictures and videos shown small, and PDFs drawn, read it the same way). The one frame of another site it puts in is the hub (src/hub.ts). Nothing inline, nothing evaluated, no plugins, no forms.
// A test build (DBCAT_TEST=1, into dist-test: never the one published) also takes a server and hub on this computer, over http.
const TEST = !!process.env.DBCAT_TEST
const LOCAL = TEST ? ' http://localhost:* http://127.0.0.1:* http://*.localhost:*' : ''
const CSP = [
  "default-src 'self'", "script-src 'self'", "style-src 'self' 'unsafe-inline'",
  `img-src 'self' blob: data: https:${LOCAL}`, `media-src 'self' blob: https:${LOCAL}`, "font-src 'self' data:", `connect-src 'self' blob: https:${LOCAL}`, "worker-src 'self'",
  `frame-src 'self' https:${LOCAL}`, "object-src 'none'", "base-uri 'self'", "form-action 'none'",
].join('; ')
const csp: Plugin = {
  name: 'dbcat-csp',
  apply: 'build',
  transformIndexHtml: () => [{ tag: 'meta', attrs: { 'http-equiv': 'Content-Security-Policy', content: CSP }, injectTo: 'head-prepend' }],
}

// What others wrote that's in the page: each package it's made of, with its licence (as bibcat's), for About's "Open source used"
const here = (path: string) => fileURLToPath(new URL(path, import.meta.url))
type Package = { name: string; version: string; license?: string; dependencies?: Record<string, string> }
const notices = new Map<string, string>()
function note(dir: string, name: string) {
  let at = dir
  while (!existsSync(`${at}/node_modules/${name}/package.json`)) {
    if (dirname(at) === at) return
    at = dirname(at)
  }
  const there = realpathSync(`${at}/node_modules/${name}`), about = JSON.parse(readFileSync(`${there}/package.json`, 'utf8')) as Package, key = `${about.name} ${about.version}`
  if (notices.has(key)) return
  const texts = readdirSync(there, { withFileTypes: true }).filter((f) => f.isFile()).map((f) => f.name).filter((f) => /^(licen[cs]e|copying|notice)/i.test(f) && !/\.(js|ts|json)$/i.test(f)).map((f) => readFileSync(`${there}/${f}`, 'utf8').trim())
  notices.set(key, name.startsWith('@corecat/') ? '' : `${key}${about.license ? ` (${about.license})` : ''}\n\n${texts.join('\n\n')}`)
  for (const next of Object.keys(about.dependencies ?? {})) note(there, next)
}
for (const name of Object.keys((JSON.parse(readFileSync(here('package.json'), 'utf8')) as Package).dependencies ?? {})) note(here('.'), name)
// (the fonts corecat keeps: every page's letters)
const fonts = realpathSync(['.', '..', '../..'].map((up) => here(`${up}/node_modules/@corecat/ui`)).find((at) => existsSync(at))!) + '/src/fonts'
notices.set('ui-fonts', [['archivo', 'Archivo: Latin letters'], ['pretendard', 'Pretendard: Korean']].map(([dir, what]) => `${what} (OFL-1.1)\n\n${readFileSync(`${fonts}/${dir}/OFL.txt`, 'utf8').trim()}`).join('\n\n'))
const told = `THIRD-PARTY NOTICES\n\ndbcat is made with the software below, each under its own licence.\ndbcat's own licence is another: the GNU Affero General Public License, version 3 (the file LICENSE).\nThis file is written by the build (apps/web/vite.config.ts).\n\n${[...notices].sort(([a], [b]) => a.localeCompare(b)).flatMap(([, text]) => text || []).join(`\n\n${'-'.repeat(80)}\n\n`)}\n`
for (const to of [here('../../THIRD_PARTY_NOTICES.txt'), here('public/licenses.txt')]) if (!existsSync(to) || readFileSync(to, 'utf8') !== told) writeFileSync(to, told)

export default defineConfig({
  define: { __TEST__: JSON.stringify(TEST), __VERSION__: JSON.stringify(JSON.parse(readFileSync(new URL('../../package.json', import.meta.url), 'utf8')).version), __BUILT__: JSON.stringify(process.env.DBCAT_BUILT || new Date().toISOString()) },
  base: './',
  // (corecatUi first: React loaded once, the app's; and corecat's loading between pages in each)
  // (corecat beside it while 2.0 is made: its own vite types, the same in all but name)
  plugins: [corecatUi() as unknown as Plugin, react(), tailwindcss(), csp],
  server: { port: 5176, strictPort: true },
  build: { rollupOptions: { input: [here('index.html'), here('privacy.html')] } },
})
