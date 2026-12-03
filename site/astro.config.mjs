import { defineConfig } from 'astro/config';

export default defineConfig({
  output: 'static',
  trailingSlash: 'always',
  outDir: process.env.WEBAPIS_OUT_DIR,
  publicDir: process.env.WEBAPIS_PUBLIC_DIR,
  build: { format: 'directory', inlineStylesheets: 'always' },
});
