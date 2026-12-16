// What a file says of itself, read here from its first part (or, a PDF, by ranges): a picture's size and how it was taken (EXIF), a
// PDF's pages, title and author, a song's or a video's length and size. For the info panel: rows of words, nothing kept.
import { readerOf } from './zip'

export type Fact = [key: FactKey, value: string]
export type FactKey = 'dimensions' | 'camera' | 'lens' | 'taken' | 'exposure' | 'iso' | 'focal' | 'place' | 'pages' | 'title' | 'author' | 'subject' | 'producer' | 'length' | 'entries' | 'unpacked'

const clock = (s: number) => { if (!isFinite(s) || s <= 0) return ''; const h = Math.floor(s / 3600), m = Math.floor((s % 3600) / 60), r = Math.floor(s % 60); return `${h ? `${h}:${String(m).padStart(2, '0')}` : m}:${String(r).padStart(2, '0')}` }

/** A picture: its size, and (a JPEG's EXIF) how it was taken */
async function ofImage(url: string, size: number): Promise<Fact[]> {
  const facts: Fact[] = []
  const pic = new Image(); pic.decoding = 'async'
  await new Promise<void>((done) => { pic.onload = () => done(); pic.onerror = () => done(); pic.src = url })
  if (pic.naturalWidth) facts.push(['dimensions', `${pic.naturalWidth} × ${pic.naturalHeight}`])
  try { facts.push(...exif(new DataView(await readerOf(url, size).read(0, Math.min(size, 256 * 1024))))) } catch { /* (no EXIF, or not a JPEG) */ }
  return facts
}

/** A JPEG's EXIF (TIFF, in its APP1), what a person would want of it */
function exif(v: DataView): Fact[] {
  if (v.getUint16(0) !== 0xffd8) return []
  let p = 2
  while (p + 4 < v.byteLength) {
    const marker = v.getUint16(p), len = v.getUint16(p + 2)
    if (marker === 0xffe1 && v.getUint32(p + 4) === 0x45786966) return tiff(new DataView(v.buffer, v.byteOffset + p + 10, len - 8))
    if (marker === 0xffda || (marker & 0xff00) !== 0xff00) return []
    p += 2 + len
  }
  return []
}
function tiff(v: DataView): Fact[] {
  const little = v.getUint16(0) === 0x4949, u16 = (p: number) => v.getUint16(p, little), u32 = (p: number) => v.getUint32(p, little)
  const tags = new Map<number, string | number[]>()
  const read = (at: number, base: 'ifd' | 'gps') => {
    if (!at || at + 2 > v.byteLength) return
    const n = u16(at)
    for (let k = 0; k < n; k++) {
      const p = at + 2 + k * 12
      if (p + 12 > v.byteLength) return
      const tag = u16(p), type = u16(p + 2), count = u32(p + 4), each = [0, 1, 1, 2, 4, 8, 1, 1, 2, 4, 8][type] ?? 1, bytes = each * count
      const from = bytes > 4 ? u32(p + 8) : p + 8
      if (from + bytes > v.byteLength) continue
      const id = base === 'gps' ? 0x10000 + tag : tag
      if (type === 2) { let s = ''; for (let i = 0; i < count; i++) { const c = v.getUint8(from + i); if (!c) break; s += String.fromCharCode(c) } tags.set(id, s.trim()) }
      else if (type === 3) tags.set(id, Array.from({ length: Math.min(count, 4) }, (_, i) => u16(from + i * 2)))
      else if (type === 4) tags.set(id, Array.from({ length: Math.min(count, 4) }, (_, i) => u32(from + i * 4)))
      else if (type === 5 || type === 10) tags.set(id, Array.from({ length: Math.min(count, 4) }, (_, i) => { const a = type === 10 ? v.getInt32(from + i * 8, little) : u32(from + i * 8), b = type === 10 ? v.getInt32(from + i * 8 + 4, little) : u32(from + i * 8 + 4); return b ? a / b : 0 }))
    }
  }
  read(u32(4), 'ifd')
  const sub = tags.get(0x8769), gps = tags.get(0x8825)
  if (Array.isArray(sub)) read(sub[0]!, 'ifd')
  if (Array.isArray(gps)) read(gps[0]!, 'gps')
  const str = (t: number) => { const x = tags.get(t); return typeof x === 'string' ? x : '' }, num = (t: number) => { const x = tags.get(t); return Array.isArray(x) ? x[0] : undefined }
  const facts: Fact[] = []
  const make = str(0x010f), model = str(0x0110)
  if (model) facts.push(['camera', model.startsWith(make) ? model : `${make} ${model}`.trim()])
  const lens = str(0xa434); if (lens) facts.push(['lens', lens])
  const when = str(0x9003) || str(0x0132)
  if (when) { const [d, h] = when.split(' '); facts.push(['taken', `${d?.replaceAll(':', '-')} ${h ?? ''}`.trim()]) }
  const t = num(0x829a), f = num(0x829d)
  if (t) facts.push(['exposure', `${t >= 1 ? `${t}` : `1/${Math.round(1 / t)}`} s${f ? ` · f/${Math.round(f * 10) / 10}` : ''}`])
  const iso = num(0x8827); if (iso) facts.push(['iso', String(iso)])
  const focal = num(0x920a); if (focal) facts.push(['focal', `${Math.round(focal)} mm`])
  const lat = tags.get(0x10002), lon = tags.get(0x10004)
  if (Array.isArray(lat) && Array.isArray(lon) && lat.length >= 3 && lon.length >= 3) {
    const deg = (x: number[], ref: string, minus: string) => (x[0]! + x[1]! / 60 + x[2]! / 3600) * (ref === minus ? -1 : 1)
    facts.push(['place', `${deg(lat, str(0x10001), 'S').toFixed(5)}, ${deg(lon, str(0x10003), 'W').toFixed(5)}`])
  }
  return facts
}

async function ofMedia(url: string, video: boolean): Promise<Fact[]> {
  const el = document.createElement(video ? 'video' : 'audio') as HTMLVideoElement
  el.preload = 'metadata'; el.muted = true
  const ok = await new Promise<boolean>((done) => { el.onloadedmetadata = () => done(true); el.onerror = () => done(false); setTimeout(() => done(false), 15_000); el.src = url })
  const facts: Fact[] = []
  if (ok && el.duration) facts.push(['length', clock(el.duration)])
  if (ok && video && el.videoWidth) facts.push(['dimensions', `${el.videoWidth} × ${el.videoHeight}`])
  el.removeAttribute('src'); el.load()
  return facts
}

async function ofPdf(url: string): Promise<Fact[]> {
  const { pagesOf } = await import('./pdf'), doc = await pagesOf(url)
  try {
    const facts: Fact[] = [['pages', String(doc.count)]], info = await doc.info()
    for (const [k, key] of [['Title', 'title'], ['Author', 'author'], ['Subject', 'subject'], ['Producer', 'producer']] as const) { const x = info[k]; if (typeof x === 'string' && x.trim()) facts.push([key, x.trim()]) }
    return facts
  } finally { doc.close() }
}

/** What a file says of itself, by how it's shown (nothing: none) */
export async function factsOf(as: 'image' | 'video' | 'audio' | 'pdf' | 'zip', url: string, size: number): Promise<Fact[]> {
  if (as === 'image') return ofImage(url, size)
  if (as === 'pdf') return ofPdf(url)
  if (as === 'zip') {
    const { listZip } = await import('./zip'), { bytes } = await import('./i18n'), { entries, total } = await listZip(readerOf(url, size))
    const files = entries.filter((e) => !e.folder)
    return [['entries', String(total)], ['unpacked', bytes(files.reduce((s, e) => s + e.size, 0))]]
  }
  return ofMedia(url, as === 'video')
}
