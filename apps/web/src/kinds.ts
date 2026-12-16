// What kind of file each is, by its ending (and, with none known, by what the server says it is): its picture and its colour, as a
// files app shows them (documents blue, sheets green, slides orange, PDFs red, pictures purple, and so on).
import {
  BookOpen, Disc, File, FileArchive, FileAxis3d, FileBox, FileChartColumn, FileClock, FileCode, FileCog, FileDatabase, FileDiff,
  FileImage, FileJson, FileKey, FileLock, FileMusic, FilePen, FileSpreadsheet, FileTerminal, FileText, FileType, FileUser, FileVideo,
  Package, Presentation, type LucideIcon,
} from 'lucide-react'

export type Kind = { icon: LucideIcon; tone: string; group: string }

// (the colours, light and dark: a little darker than the app's own, to be told apart from it)
const TONE = {
  red: 'text-[color:light-dark(#d23b30,#f07a70)]', blue: 'text-[color:light-dark(#2f6fd0,#7aa9ee)]', green: 'text-[color:light-dark(#1f8a4c,#6fcf97)]',
  orange: 'text-[color:light-dark(#d4721c,#f2a65a)]', purple: 'text-[color:light-dark(#8b4fd8,#b998f0)]', pink: 'text-[color:light-dark(#c2407e,#ee8fbd)]',
  teal: 'text-[color:light-dark(#13867f,#5fcfc6)]', amber: 'text-[color:light-dark(#b7791f,#e8b65a)]', slate: 'text-[color:light-dark(#55606e,#a7b0bc)]',
  indigo: 'text-[color:light-dark(#4c55c8,#9aa1f2)]', brown: 'text-[color:light-dark(#8a5a3a,#d2a27f)]', grey: 'text-muted-foreground',
}
const k = (icon: LucideIcon, tone: keyof typeof TONE, group: string): Kind => ({ icon, tone: TONE[tone], group })
const groups: [Kind, string[]][] = [
  [k(FileText, 'red', 'pdf'), ['pdf']],
  [k(FileText, 'blue', 'document'), ['doc', 'docx', 'docm', 'dot', 'dotx', 'odt', 'ott', 'rtf', 'pages', 'wpd', 'hwp', 'hwpx', 'gdoc']],
  [k(FileSpreadsheet, 'green', 'sheet'), ['xls', 'xlsx', 'xlsm', 'xlsb', 'xlt', 'xltx', 'ods', 'ots', 'numbers', 'csv', 'tsv', 'gsheet', 'cell']],
  [k(Presentation, 'orange', 'slides'), ['ppt', 'pptx', 'pptm', 'pps', 'ppsx', 'pot', 'potx', 'odp', 'otp', 'key', 'gslides', 'show']],
  [k(FileText, 'slate', 'text'), ['txt', 'text', 'log', 'nfo', 'readme', 'me', 'out']],
  [k(FilePen, 'indigo', 'markup'), ['md', 'markdown', 'mdx', 'rst', 'adoc', 'asciidoc', 'org', 'tex', 'latex', 'bib', 'typ', 'textile', 'wiki']],
  [k(FileImage, 'purple', 'image'), ['png', 'jpg', 'jpeg', 'jpe', 'jfif', 'gif', 'webp', 'avif', 'heic', 'heif', 'bmp', 'tif', 'tiff', 'ico', 'icns', 'svg', 'svgz',
    'raw', 'cr2', 'cr3', 'nef', 'arw', 'dng', 'orf', 'rw2', 'raf', 'psd', 'psb', 'ai', 'eps', 'xcf', 'kra', 'sketch', 'fig', 'xd', 'afdesign', 'afphoto', 'jxl', 'qoi', 'tga', 'dds', 'exr', 'hdr']],
  [k(FileVideo, 'pink', 'video'), ['mp4', 'm4v', 'mov', 'qt', 'mkv', 'webm', 'avi', 'wmv', 'flv', 'f4v', 'mpg', 'mpeg', 'm2ts', 'mts', 'ts', 'vob', '3gp', '3g2', 'ogv', 'rm', 'rmvb', 'divx', 'prproj', 'aep', 'veg', 'fcpxml']],
  [k(FileMusic, 'teal', 'audio'), ['mp3', 'm4a', 'aac', 'wav', 'wave', 'flac', 'alac', 'ogg', 'oga', 'opus', 'wma', 'aiff', 'aif', 'mid', 'midi', 'amr', 'ape', 'dsf', 'dff', 'caf', 'als', 'flp', 'logicx', 'ptx', 'sib', 'mscz', 'mxl', 'musicxml']],
  [k(FileArchive, 'amber', 'archive'), ['zip', 'zipx', 'rar', '7z', 'tar', 'gz', 'tgz', 'bz2', 'tbz', 'tbz2', 'xz', 'txz', 'zst', 'lz', 'lz4', 'lzma', 'cab', 'arj', 'z', 'sit', 'sitx', 'cpio', 'ace', 'egg', 'alz']],
  [k(Disc, 'slate', 'disk'), ['iso', 'img', 'dmg', 'vhd', 'vhdx', 'vmdk', 'qcow2', 'vdi', 'ova', 'ovf', 'toast', 'cue', 'bin', 'nrg', 'mdf']],
  [k(Package, 'brown', 'package'), ['apk', 'aab', 'ipa', 'deb', 'rpm', 'msi', 'msix', 'appx', 'pkg', 'snap', 'flatpak', 'appimage', 'whl', 'egg-info', 'gem', 'nupkg', 'jar', 'war', 'ear', 'crx', 'xpi', 'vsix', 'tgz-pkg']],
  [k(FileTerminal, 'slate', 'program'), ['exe', 'com', 'bat', 'cmd', 'ps1', 'psm1', 'sh', 'bash', 'zsh', 'fish', 'csh', 'command', 'run', 'out', 'elf', 'app', 'dll', 'so', 'dylib', 'sys', 'drv', 'ko', 'o', 'a', 'lib', 'obj', 'wasm']],
  [k(FileCode, 'indigo', 'code'), ['js', 'mjs', 'cjs', 'jsx', 'ts', 'mts', 'cts', 'tsx', 'py', 'pyw', 'pyi', 'ipynb', 'rb', 'php', 'java', 'kt', 'kts', 'scala', 'groovy', 'gradle', 'c', 'h', 'cc', 'cpp', 'cxx', 'hpp', 'hh', 'hxx',
    'cs', 'fs', 'vb', 'go', 'rs', 'swift', 'm', 'mm', 'dart', 'lua', 'pl', 'pm', 'r', 'jl', 'hs', 'elm', 'erl', 'ex', 'exs', 'clj', 'cljs', 'lisp', 'el', 'scm', 'ml', 'mli', 'nim', 'zig', 'v', 'sv', 'vhd', 'vhdl',
    'asm', 's', 'f', 'f90', 'for', 'pas', 'd', 'cob', 'cbl', 'ada', 'sol', 'vue', 'svelte', 'astro', 'html', 'htm', 'xhtml', 'css', 'scss', 'sass', 'less', 'styl', 'sql', 'graphql', 'gql', 'proto', 'thrift', 'cmake', 'mk', 'makefile', 'dockerfile', 'tf', 'hcl', 'nix', 'cu', 'glsl', 'hlsl', 'wgsl', 'shader', 'ino', 'mat', 'sas', 'do', 'stan']],
  [k(FileJson, 'amber', 'data'), ['json', 'jsonc', 'json5', 'jsonl', 'ndjson', 'geojson', 'topojson', 'har', 'xml', 'xsd', 'xsl', 'xslt', 'plist', 'rss', 'atom', 'kml', 'kmz', 'gpx', 'yaml', 'yml', 'toml', 'csl']],
  [k(FileCog, 'slate', 'config'), ['ini', 'cfg', 'conf', 'config', 'env', 'properties', 'prefs', 'reg', 'editorconfig', 'gitignore', 'gitattributes', 'npmrc', 'lock', 'service', 'desktop', 'mobileconfig', 'inf', 'manifest']],
  [k(FileDatabase, 'teal', 'database'), ['db', 'sqlite', 'sqlite3', 'db3', 'mdb', 'accdb', 'dbf', 'frm', 'ibd', 'myd', 'parquet', 'arrow', 'feather', 'avro', 'orc', 'h5', 'hdf5', 'hdf', 'nc', 'npy', 'npz', 'pkl', 'pickle', 'rds', 'rdata', 'sav', 'dta', 'mat-data', 'realm', 'odb', 'kdbx-db']],
  [k(FileChartColumn, 'green', 'chart'), ['pbix', 'twb', 'twbx', 'qvw', 'spv', 'jmp', 'mpp', 'vsdx', 'vsd', 'drawio', 'dia', 'gv', 'dot-graph', 'mmd', 'puml', 'excalidraw']],
  [k(FileAxis3d, 'purple', '3d'), ['obj-3d', 'fbx', 'stl', 'step', 'stp', 'iges', 'igs', '3ds', 'max', 'blend', 'blend1', 'dae', 'gltf', 'glb', 'usd', 'usdz', 'usda', 'ply', '3mf', 'dwg', 'dxf', 'skp', 'f3d', 'sldprt', 'sldasm', 'ipt', 'iam', 'catpart', 'x3d', 'c4d', 'ma', 'mb', 'ztl', 'gcode']],
  [k(FileType, 'slate', 'font'), ['ttf', 'otf', 'woff', 'woff2', 'eot', 'fon', 'fnt', 'pfb', 'pfm', 'afm', 'ttc', 'otc']],
  [k(BookOpen, 'brown', 'book'), ['epub', 'mobi', 'azw', 'azw3', 'kfx', 'fb2', 'djvu', 'djv', 'cbz', 'cbr', 'cb7', 'lit', 'ibooks', 'chm']],
  [k(FileKey, 'amber', 'key'), ['pem', 'crt', 'cer', 'der', 'p12', 'pfx', 'p7b', 'p7c', 'csr', 'pub', 'ppk', 'gpg', 'pgp', 'asc', 'sig', 'jks', 'keystore', 'kdbx', 'ovpn', 'mobileprovision']],
  [k(FileLock, 'slate', 'locked'), ['enc', 'aes', 'axx', 'tc', 'hc', 'vault', 'age', 'locked']],
  [k(FileUser, 'blue', 'contact'), ['vcf', 'vcard', 'ldif']],
  [k(FileClock, 'red', 'calendar'), ['ics', 'ical', 'ifb', 'vcs']],
  [k(FileText, 'teal', 'mail'), ['eml', 'emlx', 'msg', 'mbox', 'oft', 'pst', 'ost']],
  [k(FileDiff, 'green', 'patch'), ['diff', 'patch', 'rej', 'orig']],
  [k(FileText, 'grey', 'subtitle'), ['srt', 'vtt', 'ass', 'ssa', 'sub', 'sbv', 'lrc']],
  [k(FileBox, 'brown', 'misc'), ['torrent', 'url', 'webloc', 'lnk', 'desktop-link', 'swf', 'fla', 'unity', 'unitypackage', 'uasset', 'pak', 'sav-game', 'nds', 'gba', 'rom']],
]
const BY_ENDING = new Map<string, Kind>()
for (const [kind, endings] of groups) for (const e of endings) if (!BY_ENDING.has(e)) BY_ENDING.set(e, kind)
const PLAIN = k(File, 'grey', 'file')

/** A file's kind: by its ending; with none known, by its type */
export function kindOf(name: string, type = ''): Kind {
  const low = name.toLowerCase(), dot = low.lastIndexOf('.')
  const ending = dot > 0 ? low.slice(dot + 1) : ['dockerfile', 'makefile', 'readme', 'license'].includes(low) ? low : ''
  const known = BY_ENDING.get(ending)
  if (known) return known
  if (type === 'application/pdf') return BY_ENDING.get('pdf')!
  const top = type.split('/')[0]
  if (top === 'image') return BY_ENDING.get('png')!
  if (top === 'video') return BY_ENDING.get('mp4')!
  if (top === 'audio') return BY_ENDING.get('mp3')!
  if (top === 'text') return BY_ENDING.get('txt')!
  if (/zip|compressed|tar|gzip/.test(type)) return BY_ENDING.get('zip')!
  if (/json|xml|yaml/.test(type)) return BY_ENDING.get('json')!
  return PLAIN
}
/** The ending, as a short label for a card ("PDF"); none: nothing */
export const endingOf = (name: string) => { const dot = name.lastIndexOf('.'); return dot > 0 && name.length - dot <= 8 ? name.slice(dot + 1).toUpperCase() : '' }
