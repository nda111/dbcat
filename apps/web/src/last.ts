import { useRef } from 'react'

/** The last of a value that wasn't null: what a dialog shows while it fades out, after what opened it is gone (its title doesn't
 *  vanish or change as it closes) */
export function useLast<T>(value: T | null | undefined): T | null {
  const kept = useRef<T | null>(null)
  if (value != null) kept.current = value
  return kept.current
}
