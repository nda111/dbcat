import { AskcatMark } from '@corecat/ui/ask'
import { useId } from 'react'
// dbcat's logo (apps/assets/icons/logo.svg: a placeholder, a drawer with a cat's ears), in the colour of the text around it
export function Logo({ className }: { className?: string }) {
  return (
    <svg viewBox="0 0 24 24" className={className} aria-hidden="true">
      <path d="M4 9.2 L4 4 L8.2 7.2 L15.8 7.2 L20 4 L20 9.2 C21.2 9.9 22 11.2 22 12.7 L22 18 C22 19.7 20.7 21 19 21 L5 21 C3.3 21 2 19.7 2 18 L2 12.7 C2 11.2 2.8 9.9 4 9.2 Z M5.5 13 L5.5 18 L18.5 18 L18.5 13 Z M9.5 14.6 L14.5 14.6 L14.5 16.2 L9.5 16.2 Z" fillRule="evenodd" fill="currentColor" />
    </svg>
  )
}

/** A language: 가 and A (bibcat's) */
export function LanguageIcon({ className }: { className?: string }) {
  const id = useId()
  const GA = 'M2 3.5h7.2c0 4.6-2.3 7.8-7 9.6M13 1.8v13.4M13 7.6h3'
  return (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={2} strokeLinecap="round" strokeLinejoin="round" className={className} aria-hidden>
      <mask id={id} maskUnits="userSpaceOnUse" x="0" y="0" width="24" height="24">
        <rect width="24" height="24" fill="#fff" stroke="none" />
        <path d={GA} stroke="#000" strokeWidth={5.4} />
      </mask>
      <path mask={`url(#${id})`} d="M10.4 22.6 16.6 8.6 22.8 22.6M12.6 18h8" />
      <path d={GA} />
    </svg>
  )
}

/** askcat's mark in askcat's colour (its small text's, lighter in the dark), whatever is around it: the menus' "Ask askcat" */
export function AskIcon({ className }: { className?: string }) {
  return <AskcatMark className={`${className ?? ''} text-[#4a72d8]! dark:text-[#8eaaf2]!`} />
}
