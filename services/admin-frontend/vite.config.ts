import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react-swc';

// https://vite.dev/config/
export default defineConfig({
  plugins: [react()],
  server: {
    host: '0.0.0.0', // accept connections from outside the container in dev mode
    port: 5174, // admin-frontend lives on 5174; user-frontend lives on 5173
    strictPort: true,
    proxy: {
      '/api': { target: 'http://backend:8000', changeOrigin: false, ws: false },
    },
  },
  preview: {
    host: '0.0.0.0',
    port: 5174,
    strictPort: true, // mirror server semantics; fail loudly on port conflict (IN-01)
  },
});
