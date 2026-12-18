/**
 * Vite configuration.
 *
 * - Dev server is pinned to port 5173 because the back end's CORS rule allows
 *   exactly that origin. strictPort makes it fail loudly instead
 *   of silently moving to another port.
 * - Plotly (about 3.5 MB) is loaded with a dynamic import() in PlotlyChart.jsx, so
 *   Vite puts it in its own chunk. The size warning limit is raised only so the
 *   build output stays quiet about that one expected chunk.
 */
import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

export default defineConfig({
  plugins: [react()],
  server: { port: 5173, strictPort: true },
  preview: { port: 4173 },
  build: { chunkSizeWarningLimit: 5000 },
})
