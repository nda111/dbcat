<p align="center"><img src="apps/web/public/icons/logo.svg" width="96" alt=""></p>

<h1 align="center">dbcat</h1>

<p align="center">
Your files on your own server, and every app's, in one place.<br>
Files of any size, kept once, with versions, sharing and links.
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

---

dbcat shows the files on your CSW Studio server: your own, in folders, and those of every app, as bibcat's PDFs. Upload files of any
size, open them, share them with others on your server, or make a link anyone can open. It's free, and everything stays on your own
server: dbcat keeps nothing in the browser.

It's one of the CSW Studio family: [tabcat](https://github.com/nda111/tabcat) keeps your tabs, [pdfcat](https://github.com/nda111/pdfcat)
reads and edits PDFs, [bibcat](https://github.com/nda111/bibcat) keeps your papers, and [hubcat](https://hubcat.ghyeok.com) is the
server they share.

## Getting started

Open [dbcat.ghyeok.com](https://dbcat.ghyeok.com/) and connect to your CSW Studio server (made with corecat 1.6 or later, with dbcat on it).
dbcat needs a server: it has no files without one.

## What you can do

- **Your files**: folders; upload by picking files or dropping them on the list, any size, resumed where they stopped; open in a new
  tab or download; rename, move, copy.
- **Every app's files**, under Apps: what bibcat or pdfcat keeps. Move them into your own folders: the app still finds them.
- **Versions**: earlier ones of a file, downloaded or made the file again.
- **Sharing**: with other accounts on your server, who may view or edit. What's shared with you is under Shared with me.
- **Links** anyone may open, with a password or an end date if you like.
- **The trash**: kept for a while (30 days, as the server says), restored, or deleted for good.

## Your files

Your files are kept on your own server only, each part once for your account, and copied to a backup folder if your server's admin
set one. The browser holds nothing of them. A file opened or downloaded comes straight from your server, by an address that works for
ten minutes. Files that another app locked in your browser stay locked: dbcat shows them, and can't read them.

## Your own server

dbcat is a plugin of the CSW Studio server ([hubcat](https://github.com/nda111/hubcat)). How much each account may keep, the trash,
versions, and the backup folder are set on the server's admin page. Connect from dbcat's Account → Connect, through the hub.

## Questions and problems

Ask, or report a problem, in the [issues](https://github.com/nda111/dbcat/issues).

## Working on it

- `apps/web`: the page (React, with [corecat](https://github.com/nda111/corecat)'s UI and client). `apps/plugin`: `dbcat-server`,
  the plugin for the server (`App(name='dbcat', drive=True)`). `tests/`: the browser tests.
- `uv sync && export PATH=$PWD/.venv/bin:$PATH && npm install`, then `npm run build` and `uv run python tests/test_app.py`.
- While corecat 1.6.0 is made, dbcat takes it from the folder beside it (`../corecat`).

## Licence

© 2026 Yu Geunhyeok. [AGPL-3.0-only](LICENSE).

Anyone may use, change and distribute it. Who distributes a changed version, or offers it as a service over a network, has to
publish its source under the same licence. What you keep in dbcat comes with no conditions at all.

The name dbcat and its logo are not given by this licence: a changed version that's distributed has another name and logo.

The licences of the libraries and fonts dbcat is made with are those of [corecat](https://github.com/nda111/corecat) and of the
packages in `apps/web/package.json`.
