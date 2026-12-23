/** The full-width gradient block with the page title, its description and an optional notice. */
export function Header({ title, about, notice }: { title: string; about: string; notice?: string }) {
  return (
    <div className="aurora">
      <div className="aurora-in">
        <header>
          <h1>{title}</h1>
          <p className="about">{about}</p>
        </header>
        {notice && <p className="notice">{notice}</p>}
      </div>
    </div>
  )
}
