import { defineConfig } from 'vite';

// Relative base so the built site works at any path (GitHub Pages serves it under /golden-hour/).
export default defineConfig({
  base: './',
});
