# Changelog

What changed in each release of dbcat. Its web app and its plugin for the server (`dbcat-server`) have one version together.

## 1.2.0 (2027-01-01)

**New**
- askcat in dbcat, when your server has it: askcat's cat sits at the bottom right, holding a server in dbcat's blue (it moves up
  while uploads are shown). Press it, or Ctrl+K (⌘K), and the same window as in every CSW Studio app opens: about the files picked,
  else the folder open, else all of dbcat, as you choose at its top, with a few ideas to ask. Ask askcat in a file's menu, and the
  button in Quick look, open it about those. askcat is told which files they are and where, never what's in them: it reads what
  it needs. Files locked with your vault are never opened. On a phone the window is a sheet from the bottom. Signing out forgets
  what was asked in this browser.
- askcat can use your files as you would. It can look through them: a folder's list or its tree, Favourites and Recent, a search
  by name or by the text in a file, what a file is (its versions, who it's shared with, its links), and read files, a part of a
  long text or a few at once (a PDF or a picture is given to askcat to read). It can change them: write a text file or change a
  piece of it (a new version, the earlier one kept), make folders, move, rename and copy, move to the trash and bring back, add to
  Favourites or take off, make an earlier version the file again, stop sharing with an account, and save a file from a web address
  into a folder (only from the public internet, up to 100 MB). Moving, copying, trashing, bringing back and Favourites take up to
  50 things at once. A file can be named by its name alone, where only one has it.
- Before anything changes, askcat shows a card saying exactly what, and the files it would change are marked in the list. For
  several at once, each is ticked: untick those to leave as they are. What it changes in one go is undone in one press (Undo in
  askcat's window, or ask askcat to undo it), and done again; anything changed since is left as it is. Sharing with an account,
  making a link, ending a link, deleting earlier versions and deleting for good from the trash (some, or all of it) can't be
  undone: askcat asks each time, and the card says so.
- Delete earlier versions of a file: in its versions (V), each has a delete button, and "Delete all earlier versions" clears them
  at once. Asked first, since a deleted version can't be brought back. The version the file has now stays.
- All of this on a server with corecat 1.13 or later.

**Fixed**
- A button's menu gives the focus back to its button as it shuts, and never takes it from a field you're typing in.

## 1.1.1 (2026-12-18)

**Changed**
- On a touch screen, a menu's button (a file's ⋮, More) opens its menu as your finger lets go, as any other button does, not as it
  touches. Scrolling that starts on one no longer opens it.

**Fixed**
- A menu's button pressed again while its menu was fading out could open the menu and close it at once.
- A file carried by a finger is dropped where the finger was, and the list no longer pulls at its ends meanwhile.

## 1.1.0 (2026-12-17)

**New**
- What's new: a lightbulb at the foot of the side, lit while there's news you haven't opened. It opens pages on what dbcat does, to turn
  with the arrows, a swipe or the wheel. It never opens by itself; once opened, it goes out.

**Changed**
- Right-click menus are shorter, in the same order as in the other CSW Studio apps: open and look, change, share and arrange, then the
  trash. A phone's menu is the same, with its lines between groups.
- "Share ▸" holds "Share with accounts…" and "Share a link…" (S and L as before).
- A file's versions are in Info (I), where the Versions row has "Show"; V as before.
- "Select all" is in the menu of a folder's empty space, and Ctrl+A.
- The same words as the other apps: "Move to trash" and, in the trash, "Delete permanently".

## 1.0.0 (2026-12-17)

The first release: the files app of CSW Studio, for the files on your own server.

**Before you start**
- dbcat needs a server: hubcat 1.5 or later. On an older one it says so, and works once that server is updated.
- Each account has 5 GB, unless the server's admin changes it.

**Your files**
- Folders, and files of any size: picked or dropped to upload, opened, downloaded, renamed, moved and copied. An upload cut off goes on
  where it stopped when you upload the file again.
- The trash, which says how long each thing is kept before it's deleted for good.
- Earlier versions of a file, favourites and recent files. Undo and redo.
- A list or a grid, with small pictures of images and PDFs. Columns sorted, widened and chosen. Each folder with its size.
- A folder of thousands of files opens and scrolls as a small one does.
- Pictures, videos, songs, PDFs and texts open in a tab of their own. Anything else is downloaded, web pages and SVGs too, as a file
  from someone else could be made to act as dbcat.
- Files dragged onto a folder, a favourite, the path or the trash. A right click for all that can be done, each with its key.

**Finding and looking**
- Search by name (Ctrl+F) over your files, your apps' files and what's shared with you, each shown with where it is.
- A quick look (Space) at pictures, videos, songs, PDFs, texts, and what's in a folder or a zip; the arrows go on to the next.
- Info (I): size, dates, who sees a file, its links and versions, which app uses it, and what it says of itself, such as a picture's
  camera or a PDF's pages.

**With your other apps**
- bibcat's papers and pdfcat's files are in the same storage. Move or rename one here, and the app still finds it. dbcat says which app
  uses a file before it goes to the trash.

**Sharing and locking**
- Files and folders shared with other accounts on your server, to view or to edit, with a mailbox for what others share with you.
- Links anyone can open, with a password or an end date if you like.
- Files and folders locked with your vault, their names too: the server can't read them.

**Everywhere**
- On a phone: tap to look, hold to pick, and the system's Back takes one thing at a time.
- Installed as an app, light or dark, in English and Korean.

**Good to know**
- A forgotten vault password can't be found again, and what it locked can't be opened.
- Deleting from the trash is for good. The space it took isn't free at once: the server keeps the bytes as long as its database backups
  go back, 15 days at first, and they count towards your storage till then.
- The search looks at names, not inside files. It leaves out the trash, and locked names except those in the folder you're in with your
  vault open. It shows 500 at most.
- A folder can't be downloaded as a whole yet, only its files.
