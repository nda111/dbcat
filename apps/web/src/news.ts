// "What's new" (corecat 1.7.0's bulb in the sidebar's foot): the newest release's news as pages, a picture and a sentence or two each,
// and the earlier ones a line a feature ("Earlier"). The pictures are of invented files only (public/news, made by
// tests/news_pictures.py), never of anyone's own.
import type { News } from '@corecat/ui/components/whats-new'
import { Blocks, Eye, FolderOpen, Search, Users } from 'lucide-react'

export const RELEASES = 'https://github.com/nda111/dbcat/releases'
export const NEWS: News[] = [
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
