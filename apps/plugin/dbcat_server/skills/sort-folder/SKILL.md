---
name: sort-folder
description: "Sort a folder's files into subfolders by kind and date."
metadata:
  title: "Sort a folder"
  title-ko: "폴더정리"
  description-ko: "폴더의 파일을 종류와 날짜별 하위 폴더로 정리해요"
---
Sort the files of one folder of mine into subfolders by kind and date.

1. Which folder: the one I name below; else the folder I have open in dbcat (the window's context says which). If there is neither, ask me which in one line. If I picked some files, sort only those: {items}
2. Read it with dbcat_list. Sort only its own files: leave the folders already in it as they are. If it has fewer than five files, or they are sorted already, say so in one line and stop.
3. Plan a few subfolders by kind (documents, pictures, audio, video, spreadsheets, slides, archives, code, other), and inside a kind with many files over several years, by year ("Pictures/2026"). Use a folder that is already there when it fits. Name new folders in my language.
4. Make the new folders with dbcat_make_folder, then move the files with dbcat_move, several at once (paths), one call for each folder they go into. Don't rename, open, or trash any file. Never touch AppData or what is in it, nor what others shared with me.
5. Don't ask me first: the card shows the whole plan, and I choose there. Afterwards say in a short list how many files went into each folder, and that it is undone in one step.

My wishes, if any (follow them over the steps above): {input}
