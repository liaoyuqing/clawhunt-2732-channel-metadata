import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// The app is served behind the same origin as the API in every environment,
// so no proxy target is baked in. Point VITE_API_BASE at a gateway prefix when
// the workbench is hosted elsewhere.
export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
  },
})
