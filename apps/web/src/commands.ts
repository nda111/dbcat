// What can be done, each with its key: the same in every menu, and pressed without one (as bibcat's and pdfcat's: Enter opens, F2
// renames, D or Delete to the trash, Shift+N a new folder, Ctrl+A all of them)
import type { MenuItem } from '@corecat/ui/components/action-menu'
import { isKey, type Key } from '@corecat/ui/lib/keys'
import { CheckCheck, Eye, Info, FileLock, KeyRound, Lock, LockOpen, Copy, Download, ExternalLink, FolderInput, FolderOpen, FolderPlus, FolderSearch, History, LayoutGrid, Link2, List, Pencil, RefreshCw, Redo2, RotateCcw, Search, Share2, Star, StarOff, Trash2, Undo2, Upload, Users } from 'lucide-react'
import type { ComponentType } from 'react'
import { t, type TextKey } from './i18n'
import { AskIcon } from './icons'

type Command = { label: TextKey; icon: ComponentType<{ className?: string }>; shortcut?: string; key?: Key; also?: Key[]; destructive?: boolean; /** it opens a dialog */ focuses?: boolean }
export const COMMANDS = {
  open: { label: 'preview', icon: Eye, shortcut: 'Space', key: { key: ' ' }, also: [{ key: 'enter' }] },
  openFolder: { label: 'open', icon: FolderOpen, shortcut: 'Enter', key: { key: 'enter' } },
  showIn: { label: 'showIn', icon: FolderSearch, shortcut: 'Shift+Enter', key: { key: 'enter', shift: true } },
  download: { label: 'download', icon: Download, shortcut: 'Ctrl+S', key: { key: 's', ctrl: true } },
  openTab: { label: 'open', icon: ExternalLink },
  info: { label: 'info', icon: Info, shortcut: 'I', key: { key: 'i' } },
  ask: { label: 'ask', icon: AskIcon },
  rename: { label: 'rename', icon: Pencil, shortcut: 'F2', key: { key: 'f2' }, focuses: true },
  moveTo: { label: 'moveTo', icon: FolderInput, shortcut: 'M', key: { key: 'm' }, focuses: true },
  copy: { label: 'copy', icon: Copy, shortcut: 'C', key: { key: 'c' } },
  versions: { label: 'versions', icon: History, shortcut: 'V', key: { key: 'v' }, focuses: true },
  star: { label: 'star', icon: Star, shortcut: 'F', key: { key: 'f' } },
  unstar: { label: 'unstar', icon: StarOff, shortcut: 'F', key: { key: 'f' } },
  // (Share ▸: the two, in a submenu)
  shareMenu: { label: 'share', icon: Share2 },
  share: { label: 'shareWith', icon: Users, shortcut: 'S', key: { key: 's' }, focuses: true },
  link: { label: 'shareLink', icon: Link2, shortcut: 'L', key: { key: 'l' }, focuses: true },
  remove: { label: 'remove', icon: Trash2, shortcut: 'D', key: { key: 'd' }, also: [{ key: 'delete' }], destructive: true },
  restore: { label: 'restore', icon: RotateCcw, shortcut: 'R', key: { key: 'r' } },
  purge: { label: 'purge', icon: Trash2, shortcut: 'D', key: { key: 'd' }, also: [{ key: 'delete' }], destructive: true },
  newFolder: { label: 'newFolder', icon: FolderPlus, shortcut: 'Shift+N', key: { key: 'n', shift: true }, focuses: true },
  upload: { label: 'upload', icon: Upload, shortcut: 'U', key: { key: 'u' } },
  selectAll: { label: 'selectAll', icon: CheckCheck, shortcut: 'Ctrl+A', key: { key: 'a', ctrl: true } },
  search: { label: 'search', icon: Search, shortcut: 'Ctrl+F', key: { key: 'f', ctrl: true } },
  refresh: { label: 'refresh', icon: RefreshCw, shortcut: 'Shift+R', key: { key: 'r', shift: true } },
  undo: { label: 'undo', icon: Undo2, shortcut: 'Ctrl+Z', key: { key: 'z', ctrl: true } },
  redo: { label: 'redo', icon: Redo2, shortcut: 'Ctrl+Shift+Z', key: { key: 'z', ctrl: true, shift: true }, also: [{ key: 'y', ctrl: true }] },
  lock: { label: 'lock', icon: Lock, shortcut: 'K', key: { key: 'k' } },
  unlock: { label: 'unlock', icon: LockOpen, shortcut: 'Shift+K', key: { key: 'k', shift: true } },
  uploadLocked: { label: 'uploadLocked', icon: FileLock, shortcut: 'Shift+U', key: { key: 'u', shift: true } },
  showLocked: { label: 'showLocked', icon: KeyRound },
  asList: { label: 'viewList', icon: List },
  asGrid: { label: 'viewGrid', icon: LayoutGrid },
} satisfies Record<string, Command>
export type CommandId = keyof typeof COMMANDS

/** A menu's item for it: its words, picture and key, and what it does (none: it's off) */
export const item = (id: CommandId, run?: () => void, label?: string): MenuItem => {
  const c: Command = COMMANDS[id]
  return { label: label ?? t(c.label), icon: c.icon, shortcut: c.shortcut, key: c.key, destructive: c.destructive, focuses: c.focuses, run }
}
/** Whether a key pressed is this one's */
export const pressed = (e: KeyboardEvent, id: CommandId) => { const c: Command = COMMANDS[id]; return [c.key, ...(c.also ?? [])].some((k) => k && isKey(e, k)) }
