import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

// /api istekleri backend'e (FastAPI, 127.0.0.1:8000) yönlendirilir; tarayıcı aynı kökene istek attığı
// için CORS gerekmez. Adres BACKEND_URL ortam değişkeniyle değiştirilebilir.
const backend = process.env.BACKEND_URL ?? 'http://127.0.0.1:8000';
const proxy = { '/api': { target: backend, changeOrigin: false } };

export default defineConfig({
  plugins: [react()],
  server: { port: 5173, open: true, proxy },
  preview: { proxy },
  test: {
    environment: 'node',
    include: ['tests/**/*.test.js'],
  },
});
