---
name: big-files
description: "Find the biggest files, to see what takes up the space."
metadata:
  title: "Big files"
  title-ko: "큰파일"
  description-ko: "공간을 많이 차지하는 큰 파일을 찾아요"
---
Find my biggest files, to see what takes up the space.

1. Where: the folder I name below; else all my files (My files and each app's files). If I picked some files or folders, look only in those: {items}
2. Get the sizes without reading any file: dbcat_list with no path gives the places and their sizes; then go down the folders with dbcat_tree and dbcat_list, which give each file's size.
3. Show the 15 biggest files, biggest first, as a short table: name, size, folder, last changed. Then say in a line or two which folders hold the most.
4. Say that a file's earlier versions take space too (dbcat_versions lists them), and that what is in the trash counts until it is deleted for good.
5. Change nothing unless I ask below. If I ask to clear some, move them to the trash with dbcat_trash, in one call (its card asks me); never delete for good unless I say so in my own words.

My wishes, if any (follow them over the steps above): {input}
