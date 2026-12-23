import { useEffect, useRef, useState, type ReactNode } from 'react'

/** A block that rises in the first time it scrolls into view. */
export function Reveal({ className = '', children }: { className?: string; children: ReactNode }) {
  const ref = useRef<HTMLElement>(null)
  const [seen, setSeen] = useState(false)
  useEffect(() => {
    // Tells us when the block enters the window; we only need the first time, so stop watching then
    const watcher = new IntersectionObserver((entries) => {
      if (entries.some((e) => e.isIntersecting)) {
        setSeen(true)
        watcher.disconnect()
      }
    })
    if (ref.current) watcher.observe(ref.current)
    return () => watcher.disconnect() // the page was left before the block was seen
  }, [])
  return <section ref={ref} className={`rv ${seen ? 'in' : ''} ${className}`}>{children}</section>
}
