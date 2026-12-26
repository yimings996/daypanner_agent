import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

export default defineConfig(({ mode }) => ({
  plugins: [react(), ['demo', 'showcase'].includes(mode) && {
    name: 'standalone-demo',
    transformIndexHtml: {
      order: 'pre',
      handler: html => html.replace('/src/main.jsx', mode === 'demo' ? '/src/public.jsx' : '/src/showcase.jsx'),
    },
  }],
  server: {
    port: 3000,
    proxy: {
      '/api': {
        target: 'http://localhost:8000',
        rewrite: (path) => path.replace(/^\/api/, ''),
      },
    },
  },
}))
