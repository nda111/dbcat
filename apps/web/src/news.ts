// "What's new" (corecat 1.7.0's bulb in the sidebar's foot): the newest release's news as pages, a picture and a sentence or two each,
// and the earlier ones a line a feature ("Earlier"). The pictures are of invented files only (public/news, made by
// tests/news_pictures.py), never of anyone's own.
import type { News } from '@corecat/ui/components/whats-new'
import { Blocks, Eye, FolderOpen, History, MessageCircleQuestion, Search, Users, Wand2 } from 'lucide-react'

export const RELEASES = 'https://github.com/nda111/dbcat/releases'
export const NEWS: News[] = [
  {
    version: '1.2.0', date: '2027-01-01', // (the release's day, set as it's released)
    items: [
      { picture: '/news/1.2.0-ask.webp', icon: MessageCircleQuestion,
        en: { title: 'askcat, a press away', text: 'With askcat on your server, its cat sits at the bottom right. Press it, or Ctrl+K, and ask about the files picked, the folder open or all of dbcat, with a few ideas to start. Ask askcat in a file’s menu, or in Quick look, does the same.' },
        ko: { title: '누르면 바로 askcat', text: '서버에 askcat이 있으면 오른쪽 아래에 고양이가 앉아 있어요. 고양이나 Ctrl+K를 누르고, 고른 파일, 열린 폴더, dbcat 전체 중 무엇에 대해 물을지 골라 물어보세요. 해 볼 만한 것도 몇 가지 알려 줘요. 파일 메뉴나 훑어보기의 ‘askcat에게 묻기’도 같은 창을 열어요.' } },
      { picture: '/news/1.2.0-tools.webp', icon: Wand2,
        en: { title: 'askcat can use your files', text: 'Asked, askcat finds and reads your files, and does what you could: write, move, copy, trash, favourite, share or stop sharing, save a file from the web, many at once. Each change is a card first, its files marked in the list; untick some, and undo it all in one press.' },
        ko: { title: 'askcat이 파일을 다뤄요', text: '부탁하면 askcat이 파일을 찾아 읽고, 내가 할 수 있는 일을 해요. 쓰기, 이동, 복사, 휴지통으로 이동, 즐겨찾기, 공유와 공유 중지, 웹에서 파일 저장까지, 여러 개도 한 번에요. 바꾸기 전에 카드로 먼저 보여 주고 목록에도 표시해요. 일부만 고를 수 있고, 한 번에 되돌릴 수 있어요.' } },
      { picture: '/news/1.2.0-versions.webp', icon: History,
        en: { title: 'Delete earlier versions', text: 'In a file’s versions (V), delete one you no longer need, or all the earlier ones at once, to free up room. It asks first: a deleted version can’t be brought back.' },
        ko: { title: '이전 버전 삭제', text: '파일의 버전(V)에서 필요 없는 버전 하나나 이전 버전 전부를 한 번에 지워 공간을 비워요. 지운 버전은 되살릴 수 없어서 먼저 물어봐요.' } },
    ],
  },
  {
    version: '1.0.0', date: '2026-12-17',
    items: [
      { picture: '/news/1.0.0-files.webp', icon: FolderOpen,
        en: { title: 'Your files, on your own server', text: 'Upload, sort into folders and download, as on any drive, but the files stay on your server. Undo and redo, Favourites, Recent, and a trash that says how long it keeps each thing.' },
        ko: { title: '내 서버의 내 파일', text: '여느 드라이브처럼 올리고, 폴더로 정리하고, 내려받아요. 다만 파일은 내 서버에 있어요. 되돌리기와 다시 하기, 즐겨찾기, 최근 항목이 있고, 휴지통은 각 항목을 언제까지 보관하는지 알려 줘요.' } },
      { picture: '/news/1.0.0-look.webp', icon: Eye,
        en: { title: 'A quick look', text: 'Press Space to see a picture, a PDF, a video, a song, text or what’s in a zip without opening it, and the arrows to go on to the next. Open puts it in a tab of its own.' },
        ko: { title: '훑어보기', text: 'Space를 누르면 사진, PDF, 동영상, 음악, 텍스트, zip 안의 파일을 열지 않고 바로 봐요. 화살표로 다음 파일로 넘어가고, ‘열기’를 누르면 새 탭에서 열려요.' } },
      { picture: '/news/1.0.0-apps.webp', icon: Blocks,
        en: { title: 'Every app’s files', text: 'What pdfcat, bibcat and the other CSW Studio apps keep on your server is here too, each app’s under Apps. Move a PDF into your own folders and the app still finds it.' },
        ko: { title: '모든 앱의 파일', text: 'pdfcat, bibcat 같은 CSW Studio 앱이 서버에 둔 파일도 여기 있어요. 앱마다 ‘앱’ 아래에 보여요. PDF를 내 폴더로 옮겨도 앱은 계속 찾아요.' } },
      { picture: '/news/1.0.0-share.webp', icon: Users,
        en: { title: 'Share with an account, or a link', text: 'Share a file or folder with other accounts on your server, to view or to edit; they find it under Shared with me. Or make a link for someone with no account.' },
        ko: { title: '계정이나 링크로 공유', text: '파일이나 폴더를 서버의 다른 계정과 보기나 편집 권한으로 공유하면, 상대는 ‘공유받은 항목’에서 찾아요. 계정이 없는 사람에게는 링크를 만들어 줘요.' } },
      { picture: '/news/1.0.0-search.webp', icon: Search,
        en: { title: 'Search all of it', text: 'One search goes through your files, every app’s and what’s shared with you, each found with where it is.' },
        ko: { title: '한 번에 검색', text: '검색 한 번으로 내 파일, 앱의 파일, 공유받은 항목을 모두 찾아요. 찾은 파일마다 어디 있는지도 보여요.' } },
    ],
  },
]
