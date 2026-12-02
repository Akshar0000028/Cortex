import {defineConfig, loadEnv} from 'vite';
import react from '@vitejs/plugin-react';
import {fileURLToPath} from 'node:url';

export default defineConfig(({mode}) => {
  const env = loadEnv(mode, process.cwd(), '');
  return {
    plugins: [react()],
    resolve: {alias: {'@': fileURLToPath(new URL('./src', import.meta.url))}},
    server: {
      host: '127.0.0.1', port: 3000, strictPort: true,
      proxy: {'/api': {target: env.API_INTERNAL_URL || process.env.API_INTERNAL_URL || 'http://127.0.0.1:8000', changeOrigin: true, rewrite: path => path.replace(/^\/api/, '')}},
    },
    build: {outDir: 'dist'},
  };
});
