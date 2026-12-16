import { setApp } from '@corecat/ui/lib/app'
import { setMotion, transitions } from '@corecat/ui/motion'
import { MotionConfig } from 'motion/react'
import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import icon from '../../assets/icons/cat-32.svg'
import { App } from './App'
import './app.css'

// (put in a frame by another site, which a page can't forbid by its own meta tag: nothing is drawn. Its own site's server says so by
// its headers; this is for dbcat.ghyeok.com)
const framed = (() => { try { return window.top !== window.self && window.top!.location.origin !== location.origin } catch { return true } })()
if (framed) throw new Error('dbcat is not shown in a frame of another site')

setApp('dbcat')
setMotion('system')
document.querySelector<HTMLLinkElement>('link[rel=icon]')!.href = icon

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <MotionConfig reducedMotion="user" transition={transitions.base}>
      <App />
    </MotionConfig>
  </StrictMode>,
)
