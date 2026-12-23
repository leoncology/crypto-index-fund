import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// The React plugin turns JSX into JavaScript; the dev port matches the one the plan uses.
export default defineConfig({
  plugins: [react()],
  server: { port: 5173 },
})
