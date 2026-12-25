import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// Браузер обращается к Vite, а Vite — к Python. CORS на бэкенде менять не нужно.
export default defineConfig({
  plugins: [react()],
  server: {
    host: '127.0.0.1',
    port: 5173,
    proxy: {
      '/graphql': 'http://127.0.0.1:8000',
    },
  },
})
