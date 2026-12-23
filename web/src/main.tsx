import { createRoot } from 'react-dom/client'
// Only the font weights the design uses, and only the Latin letters. The files ship with the site.
import '@fontsource/archivo/latin-300.css'
import '@fontsource/archivo/latin-400.css'
import '@fontsource/archivo/latin-600.css'
import '@fontsource/geist-mono/latin-400.css'
import './styles.css'
import { App } from './App.tsx'

createRoot(document.getElementById('root')!).render(<App />)
