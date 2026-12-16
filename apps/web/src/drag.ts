// Dragging in dbcat: corecat's (@corecat/ui/lib/drag, as bibcat's): the rows themselves are carried, see-through, with the pointer;
// dropped on a folder (in the list, at the side, a space's top, a favourite) they're moved into it, and glide there; on the trash, they
// go to the trash. Let go where nothing takes them (or Escape), they glide back. What takes them is lit ([data-drop-into]).
import { createDrag } from '@corecat/ui/lib/drag'

/** What takes what's carried, dropped on it: an element's data-drop ("folder <id>", "trash") */
export type Drop = { kind: 'folder'; id: string } | { kind: 'trash' }
export const dropOf = (value: string | undefined): Drop | null => {
  if (!value) return null
  const [kind, id] = value.split(' ')
  return kind === 'folder' && id ? { kind, id } : kind === 'trash' ? { kind } : null
}

/** What's carried: files and folders, by id */
export type Carried = { kind: 'nodes'; ids: string[] }
export const drag = createDrag<Carried>({ kind: (p) => p.kind })
