// How a picture, a video or a PDF's first page is shaped, for the quick look's panel to take its proportions: from the server's small
// picture where there's one (it keeps them, the way a photo was turned too), else read from the file itself. Kept while the page is open
import { openLockedUrl, previewUrl, shownAs, thumbOf, type Item } from './store'

/** Wide and high. `own`: that's its own size, past which it isn't blown up (a PDF has none, nor one known only by its small picture) */
export type Shape = { w: number; h: number; own: boolean }
const SMALL = 512 // (the longest side of the server's small pictures: one shorter than that is as big as the picture itself)

const kept = new Map<string, Shape>()
const keyOf = (n: Item) => `${n.id} ${n.object ?? n.changed}`
export const shapeKept = (n: Item) => kept.get(keyOf(n))
export const hasShape = (n: Item) => ['image', 'video', 'pdf'].includes(shownAs(n) ?? '')

/** A picture's size, known as soon as its first bytes are here */
function ofPicture(url: string): Promise<{ w: number; h: number } | null> {
  return new Promise((done) => {
    const pic = new Image()
    const end = (ok: boolean) => { clearInterval(look); done(ok && pic.naturalWidth ? { w: pic.naturalWidth, h: pic.naturalHeight } : null) }
    const look = setInterval(() => { if (pic.naturalWidth) end(true) }, 30)
    pic.onload = () => end(true); pic.onerror = () => end(false)
    pic.src = url
  })
}
function ofVideo(url: string): Promise<{ w: number; h: number } | null> {
  return new Promise((done) => {
    const el = document.createElement('video')
    const end = () => { clearTimeout(late); const at = el.videoWidth ? { w: el.videoWidth, h: el.videoHeight } : null; el.onloadedmetadata = el.onerror = null; el.removeAttribute('src'); el.load(); done(at) }
    const late = setTimeout(end, 15_000)
    el.preload = 'metadata'; el.muted = true; el.onloadedmetadata = end; el.onerror = end
    el.src = url
  })
}

/** Its shape told as it's found: at once from the small picture, then (a picture) its own size. Null: none to be had */
export async function learnShape(n: Item, tell: (s: Shape | null) => void) {
  const as = shownAs(n), key = keyOf(n)
  const found = (s: Shape) => { kept.set(key, s); tell(s) }
  const had = kept.get(key)
  if (had && (had.own || as === 'pdf')) return tell(had)
  let some = false
  try {
    const small = as === 'video' ? null : await thumbOf(n), at = small ? await ofPicture(small) : null
    if (at) {
      const whole = as === 'image' && Math.max(at.w, at.h) < SMALL
      found({ ...at, own: whole }); some = true
      if (whole || as === 'pdf') return
    }
    const url = await (n.locked ? openLockedUrl(n) : previewUrl(n))
    const real = as === 'pdf' ? await (await import('./pdf')).sizeOf(url) : as === 'video' ? await ofVideo(url) : await ofPicture(url)
    if (real) return found({ ...real, own: as !== 'pdf' })
  } catch { /* (not to be read: shown as one with no shape) */ }
  if (!some) tell(null)
}
