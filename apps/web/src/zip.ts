// What's in a zip, without taking it down: only its list, at its end (the central directory), read by ranges; nothing in it is
// unpacked. For the quick look's tree and the info panel.

/** A file's bytes, from one place to another (a file's address on the server, by ranges; or a Blob) */
export type Reader = { size: number; read: (from: number, to: number) => Promise<ArrayBuffer> }
export const readerOf = (url: string, size: number): Reader => url.startsWith('blob:')
  ? { size, read: async (from, to) => { const b = await (await fetch(url)).blob(); return b.slice(from, to).arrayBuffer() } }
  : { size, read: async (from, to) => {
    const r = await fetch(url, { credentials: 'omit', referrerPolicy: 'no-referrer', headers: { Range: `bytes=${from}-${to - 1}` } })
    if (!r.ok) throw new Error(`read ${r.status}`)
    const b = await r.arrayBuffer()
    return r.status === 206 ? b : b.slice(from, to) // (the whole of it, if ranges aren't answered)
  } }

export type Entry = { path: string; folder: boolean; size: number; packed: number; at: number }
const EOCD = 0x06054b50, EOCD64 = 0x06064b50, LOC64 = 0x07064b50, CENTRAL = 0x02014b50

/** A name, as its zip has it: UTF-8 if it says so, else if it reads as it; else as old Korean zips have them (EUC-KR) */
function nameOf(bytes: Uint8Array, utf8: boolean): string {
  if (utf8) return new TextDecoder('utf-8').decode(bytes)
  try { return new TextDecoder('utf-8', { fatal: true }).decode(bytes) } catch { return new TextDecoder('euc-kr').decode(bytes) }
}
/** DOS date and time (no zone: taken as here) */
function dosTime(date: number, time: number): number {
  if (!date) return 0
  return new Date(1980 + (date >> 9), ((date >> 5) & 15) - 1, date & 31, time >> 11, (time >> 5) & 63, (time & 31) * 2).getTime() / 1000
}

/** Every file and folder in it (the list only); not a zip, or one too odd to read: an error. `most`: no more than this many */
export async function listZip(r: Reader, most = 20_000): Promise<{ entries: Entry[]; total: number }> {
  const tail = Math.min(r.size, 65557), end = new DataView(await r.read(r.size - tail, r.size))
  let at = -1
  for (let i = end.byteLength - 22; i >= 0; i--) if (end.getUint32(i, true) === EOCD) { at = i; break }
  if (at < 0) throw new Error('not a zip')
  let total = end.getUint16(at + 10, true), size = end.getUint32(at + 12, true), from = end.getUint32(at + 16, true)
  // (a big one: zip64's record, pointed to just before)
  if (total === 0xffff || size === 0xffffffff || from === 0xffffffff) {
    const loc = at - 20
    if (loc < 0 || end.getUint32(loc, true) !== LOC64) throw new Error('zip64 not found')
    const where = Number(end.getBigUint64(loc + 8, true)), rec = new DataView(await r.read(where, where + 56))
    if (rec.getUint32(0, true) !== EOCD64) throw new Error('zip64 record not found')
    total = Number(rec.getBigUint64(32, true)); size = Number(rec.getBigUint64(40, true)); from = Number(rec.getBigUint64(48, true))
  }
  if (size > 64 * 1024 * 1024) throw new Error('too long a list')
  const bytes = new Uint8Array(await r.read(from, from + size)), view = new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength), entries: Entry[] = []
  for (let p = 0; p + 46 <= bytes.length && entries.length < most;) {
    if (view.getUint32(p, true) !== CENTRAL) break
    const flags = view.getUint16(p + 8, true), time = view.getUint16(p + 12, true), date = view.getUint16(p + 14, true)
    let packed = view.getUint32(p + 20, true), real = view.getUint32(p + 24, true)
    const n = view.getUint16(p + 28, true), x = view.getUint16(p + 30, true), c = view.getUint16(p + 32, true)
    const path = nameOf(bytes.subarray(p + 46, p + 46 + n), !!(flags & 0x800))
    // (sizes past 4 GB are in the extra field, id 1)
    for (let q = p + 46 + n; q + 4 <= p + 46 + n + x;) {
      const id = view.getUint16(q, true), len = view.getUint16(q + 2, true)
      if (id === 1) { let k = q + 4; if (real === 0xffffffff) { real = Number(view.getBigUint64(k, true)); k += 8 } if (packed === 0xffffffff) packed = Number(view.getBigUint64(k, true)) }
      q += 4 + len
    }
    if (path) entries.push({ path, folder: path.endsWith('/') || path.endsWith('\\'), size: real, packed, at: dosTime(date, time) })
    p += 46 + n + x + c
  }
  return { entries, total }
}

/** As a tree: each folder with what's in it, folders first, by name (a folder not named in the list, but in a path, is there too) */
export type Branch = { name: string; path: string; folder: boolean; size: number; at: number; kids: Branch[] }
export function treeOf(entries: Entry[]): Branch[] {
  const root: Branch = { name: '', path: '', folder: true, size: 0, at: 0, kids: [] }, byPath = new Map<string, Branch>([['', root]])
  for (const e of entries) {
    const parts = e.path.replaceAll('\\', '/').split('/').filter(Boolean)
    let up = root, path = ''
    parts.forEach((name, k) => {
      path += (path ? '/' : '') + name
      let b = byPath.get(path)
      const last = k === parts.length - 1
      if (!b) { b = { name, path, folder: !last || e.folder, size: 0, at: 0, kids: [] }; byPath.set(path, b); up.kids.push(b) }
      if (last && !e.folder) { b.size = e.size; b.at = e.at }
      up = b
    })
  }
  const order = (bs: Branch[]): Branch[] => bs.sort((a, b) => (a.folder === b.folder ? a.name.localeCompare(b.name) : a.folder ? -1 : 1)).map((b) => { order(b.kids); return b })
  return order(root.kids)
}
