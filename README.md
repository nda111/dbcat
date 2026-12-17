<p align="center"><img src="apps/web/public/icons/logo.svg" width="96" alt=""></p>

<h1 align="center">dbcat</h1>

<p align="center">
Your files, on your own server.<br>
Keep files of any size, find them fast, and share them with a link. Your papers from bibcat and PDFs from pdfcat are there too.
</p>

<p align="center">
<a href="https://github.com/nda111/dbcat/releases/latest"><img src="https://img.shields.io/github/v/release/nda111/dbcat?label=release&logo=github&color=1d5fbf" alt="Latest release"></a>
<a href="https://dbcat.ghyeok.com/"><img src="https://img.shields.io/website?url=https%3A%2F%2Fdbcat.ghyeok.com%2F&label=dbcat.ghyeok.com&color=1d5fbf" alt="The site"></a>
<a href="LICENSE"><img src="https://img.shields.io/github/license/nda111/dbcat?color=1d5fbf" alt="Licence: AGPL-3.0"></a>
</p>

<p align="center">
<a href="https://dbcat.ghyeok.com/"><b>Open dbcat</b></a> ·
<a href="https://hubcat.ghyeok.com/"><b>Your own server</b></a> ·
<a href="https://github.com/nda111/dbcat/issues">Report a problem</a>
</p>

<p align="center"><picture>
<source media="(prefers-color-scheme: dark)" srcset="docs/demo-dark.webp">
<img src="docs/demo-light.webp" width="860" alt="dbcat in use: a quick look at a picture, four pictures dragged into a folder, a search over all files, and the folder shown as a grid">
</picture></p>

---

dbcat is the files app for your own CSW Studio server: your files in folders, and those your other apps keep there, such as bibcat's
PDFs. Upload files of any size, look at them without downloading, share them with others on your server, or make a link anyone can
open. It's free, and your files stay on your own server: dbcat keeps none of them in the browser.

It's one of the CSW Studio family: [tabcat](https://github.com/nda111/tabcat) keeps your tabs, [pdfcat](https://github.com/nda111/pdfcat)
reads and edits PDFs, [bibcat](https://github.com/nda111/bibcat) keeps your papers, and [hubcat](https://hubcat.ghyeok.com) is the
server they share.

## Getting started

dbcat needs a CSW Studio server: [hubcat](https://github.com/nda111/hubcat) 1.5 or later, yours or one you have an account on. Open
[dbcat.ghyeok.com](https://dbcat.ghyeok.com/), press **Connect**, and give your server's address. If the server is older, dbcat says
so; once it's updated, press **Try again**.

Your browser can install dbcat as an app, from its side menu.

## What you can do

- **Files and folders.** Upload by picking files or dropping them on the list, at any size. One cut off goes on where it stopped when
  you upload it again. Rename, move, copy, undo.
- **Quick look.** Press <kbd>Space</kbd> for pictures, videos, songs, PDFs, texts, and what's in a folder or a zip. The arrow keys go on
  to the next file.
- **Opening.** Pictures, videos, songs, PDFs and texts open in a tab of their own. Anything else is downloaded.
- **Search.** <kbd>Ctrl</kbd>+<kbd>F</kbd> finds files and folders by name: your own, your apps', and those shared with you.
- **Your apps' files.** What bibcat or pdfcat keeps is under Apps. Move or rename a file, and the app still finds it. dbcat says which
  app uses a file before it goes to the trash.
- **Sharing.** Let other accounts on your server view or edit a file or folder. What others share with you is under Shared with me.
- **Links.** Anyone can open one, without an account. Give it a password or an end date if you like.
- **Locked files.** Lock files and folders with your vault, their names too. They're locked in your browser, so the server can't read
  them.
- **Versions and the trash.** Download an earlier version, or make it the file again. Restore what you deleted: the
  trash says how long each thing is kept. The server's admin sets how long, at first 30 days.

dbcat works on a phone too: tap to look, hold to pick.

## Your files

Your files are kept on your server only, and in its backup folder if its admin set one. The browser keeps your settings, such as the
language and the list's columns, and none of your files. A file you open or download comes straight from your server, by an address
that works for ten minutes.

Whoever runs the server can see what's on it, except what you lock with your vault. If you forget the vault password, nobody can open
what it locked.

What you delete permanently still counts towards your storage for a while, 15 days at first: the server keeps the bytes as long as its
database backups go back.

## Your own server

dbcat comes with [hubcat](https://hubcat.ghyeok.com/) 1.5 and later. The server's admin sets how much each account may keep (5 GB at
first), how long the trash and versions last, and the backup folder, all on the admin page. To change server or account, press
**Account** in dbcat's side menu.

## Questions and problems

Ask, or report a problem, in the [issues](https://github.com/nda111/dbcat/issues).

## Working on it

```sh
uv sync                                  # Node.js, Playwright, corecat's server and dbcat's plugin, in .venv
export PATH=$PWD/.venv/bin:$PATH
npm install && npm run dev               # http://localhost:5176
npm run build
python tests/test_plugin.py              # the plugin, in a server
python tests/test_app.py                 # dbcat in a browser, with a server and a hub of its own
```


One version for all of it, in the root `package.json`. Releases: set it, write its section of `CHANGELOG.md`, run the tests,
commit, and push the tag `v<version>`. GitHub builds the plugin's wheel and puts it on the release
(`.github/workflows/release.yml`).

`apps/web` is the app, and `apps/plugin` dbcat's plugin for the CSW Studio server (`dbcat-server`). The shared parts (the UI, the
hub, the storage, the server) are [corecat](https://github.com/nda111/corecat)'s.

## Licence

© 2026 Yu Geunhyeok. [AGPL-3.0-only](LICENSE).

Anyone may use, change and distribute it. Who distributes a changed version, or offers it as a service over a network, has to
publish its source under the same licence. What you keep in dbcat comes with no conditions at all.

The name dbcat and its logo are not given by this licence: a changed version that's distributed has another name and logo.

The licences of the libraries and fonts dbcat is made with are in [THIRD_PARTY_NOTICES.txt](THIRD_PARTY_NOTICES.txt).
