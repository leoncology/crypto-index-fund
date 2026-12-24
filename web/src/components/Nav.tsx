import { useEffect, useRef, type MouseEvent } from 'react'
import type { Page } from '../logic/routes.ts'
import { TABS } from '../tabs.ts'

/** The fixed white menu bar and the blurred full-screen menu. */
export function Nav({ page, go }: { page: Page; go: (page: Page) => void }) {
  // A native <dialog>: the browser closes it on Escape and keeps the keyboard inside it while open
  const menu = useRef<HTMLDialogElement>(null)
  const open = () => {
    if (menu.current && !menu.current.open) menu.current.showModal()
  }

  useEffect(() => {
    const onRightClick = (e: globalThis.MouseEvent) => {
      // Links and fields keep the browser's own menu (copy address, paste); so does a long press on a phone
      if ((e.target as Element).closest?.('a, input, select') || (e as PointerEvent).pointerType === 'touch') return
      e.preventDefault()
      open()
    }
    document.addEventListener('contextmenu', onRightClick)
    return () => document.removeEventListener('contextmenu', onRightClick)
  }, [])

  const links = (style: string) => TABS.map((t) => (
    <a key={t.page} href={`/${t.page}`} className={`${style} ${t.page === page ? 'on' : ''}`}
      aria-current={t.page === page ? 'page' : undefined}
      onClick={(e: MouseEvent) => {
        // Ctrl, Shift or Cmd click opens a new tab or window: leave that to the browser
        if (e.ctrlKey || e.metaKey || e.shiftKey || e.altKey) return
        e.preventDefault() // no full page load; App swaps the page
        menu.current?.close()
        go(t.page)
      }}>{t.title}</a>
  ))

  return (
    <>
      <div className="navbar">
        <nav className="pill" aria-label="Main">
          <button type="button" className="nl name" aria-haspopup="dialog" onClick={open}>Crypto Trading Strategy</button>
          {links('nl tab')}
          <button type="button" className="nl small" aria-haspopup="dialog" onClick={open}>Menu</button>
        </nav>
      </div>
      <dialog ref={menu} className="menu" aria-label="Menu"
        // a click on the empty area (the dialog itself, not a link in it) closes the menu
        onClick={(e) => { if (e.target === e.currentTarget) menu.current?.close() }}>
        {links('chip')}
        <button type="button" className="chip" onClick={() => menu.current?.close()}>Close</button>
      </dialog>
    </>
  )
}
