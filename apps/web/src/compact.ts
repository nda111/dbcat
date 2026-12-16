import { useSyncExternalStore } from 'react'

const media = (query: string) => (typeof matchMedia === 'function' ? matchMedia(query) : null)
const watched = (query: string) => {
  const m = media(query)
  const listen = (changed: () => void) => {
    m?.addEventListener('change', changed)
    return () => m?.removeEventListener('change', changed)
  }
  const now = () => m?.matches ?? false
  return { now, use: () => useSyncExternalStore(listen, now) }
}

// A phone's screen (either way round), or a window as small: some of what's for a bigger one isn't offered there
const PHONE = watched('(max-width: 599px), (max-height: 499px)')
export const isPhone = PHONE.now
export const usePhone = PHONE.use

// That, or a tablet held upright: the side bar lies over the page instead, when asked for
const COMPACT = watched('(max-width: 599px), (max-height: 499px), (orientation: portrait) and (max-width: 1023px)')
export const isCompact = COMPACT.now
export const useCompact = COMPACT.use

// Fingers rather than a mouse
export const isCoarse = () => media('(pointer: coarse)')?.matches ?? false

