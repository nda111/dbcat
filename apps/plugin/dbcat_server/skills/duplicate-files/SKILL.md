---
name: duplicate-files
description: "Find files that are the same, wherever they are."
metadata:
  title: "Duplicate files"
  title-ko: "중복파일"
  description-ko: "내용이 똑같은 파일을 어디에 있든 찾아요"
---
Find files of mine that have exactly the same content.

1. Where: the folder I name below; else all my files (My files and each app's files). If I picked some files or folders, look only in those: {items}
2. Go through the folders with dbcat_tree and dbcat_list. Only files of the same size can be the same: for those, ask dbcat_info. Files whose "version" is the same have exactly the same content. The same name with another version is not a duplicate.
3. Show each group of duplicates: the paths, the size, when each was changed. Say that dbcat keeps the same content only once, so the copies take no extra space: they are only clutter.
4. Change nothing unless I ask below. If I ask to tidy them, keep one of each group (the one in the most fitting folder, else the oldest) and move the others to the trash with dbcat_trash, in one call (its card asks me). Never delete for good, and never touch AppData or what others shared with me.

My wishes, if any (follow them over the steps above): {input}
