import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { defineConfig, type Plugin } from 'vite';
import react from '@vitejs/plugin-react';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const repoRoot = path.resolve(__dirname, '..');
const configDir = path.resolve(repoRoot, 'config');
const scenesDir = path.resolve(repoRoot, 'scenes');
const dracoSrcDir = path.resolve(__dirname, 'node_modules/three/examples/jsm/libs/draco/gltf');

const DATA_FILES = ['story_script.json', 'tile_metrics.json', 'toolpath_3dcp.json'] as const;

/**
 * Serves ../config/*.json under /data/*.json in dev and emits them into dist/data/
 * on build, and also serves/emits Three.js Draco WASM decoders under /draco/ so the
 * built dist/ bundle is 100% static and offline-capable with zero CDN fetches.
 */
function hexcellStaticAssetsPlugin(): Plugin {
  const mimeFor = (filePath: string): string => {
    if (filePath.endsWith('.json')) return 'application/json; charset=utf-8';
    if (filePath.endsWith('.md')) return 'text/markdown; charset=utf-8';
    if (filePath.endsWith('.wasm')) return 'application/wasm';
    if (filePath.endsWith('.js')) return 'application/javascript; charset=utf-8';
    return 'application/octet-stream';
  };

  const collectFilesRecursive = (baseDir: string, currentDir = baseDir): string[] => {
    if (!fs.existsSync(currentDir)) return [];
    const results: string[] = [];
    for (const entry of fs.readdirSync(currentDir, { withFileTypes: true })) {
      const fullPath = path.join(currentDir, entry.name);
      if (entry.isDirectory()) {
        results.push(...collectFilesRecursive(baseDir, fullPath));
      } else if (entry.isFile() && (entry.name.endsWith('.md') || entry.name.endsWith('.json'))) {
        results.push(path.relative(baseDir, fullPath).split(path.sep).join('/'));
      }
    }
    return results.sort();
  };

  return {
    name: 'hexcell-static-assets',
    configureServer(server) {
      server.middlewares.use((req, res, next) => {
        const urlPath = (req.url || '').split('?')[0];

        if (urlPath.startsWith('/data/')) {
          const filename = path.basename(urlPath);
          if ((DATA_FILES as readonly string[]).includes(filename)) {
            const fullPath = path.join(configDir, filename);
            if (fs.existsSync(fullPath)) {
              res.setHeader('Content-Type', mimeFor(fullPath));
              res.setHeader('Cache-Control', 'no-cache');
              fs.createReadStream(fullPath).pipe(res);
              return;
            }
          }
        }

        if (urlPath.startsWith('/scenes/')) {
          const relPath = decodeURIComponent(urlPath.slice('/scenes/'.length)).replace(/^\/+/, '');
          const resolved = path.resolve(scenesDir, relPath);
          if (
            relPath &&
            resolved.startsWith(scenesDir + path.sep) &&
            (resolved.endsWith('.md') || resolved.endsWith('.json')) &&
            fs.existsSync(resolved) &&
            fs.statSync(resolved).isFile()
          ) {
            res.setHeader('Content-Type', mimeFor(resolved));
            res.setHeader('Cache-Control', 'no-cache');
            fs.createReadStream(resolved).pipe(res);
            return;
          }
        }

        if (urlPath.startsWith('/draco/')) {
          const filename = path.basename(urlPath);
          const fullPath = path.join(dracoSrcDir, filename);
          if (fs.existsSync(fullPath) && fs.statSync(fullPath).isFile()) {
            res.setHeader('Content-Type', mimeFor(fullPath));
            fs.createReadStream(fullPath).pipe(res);
            return;
          }
        }

        next();
      });
    },
    generateBundle() {
      for (const filename of DATA_FILES) {
        const fullPath = path.join(configDir, filename);
        if (fs.existsSync(fullPath)) {
          this.emitFile({
            type: 'asset',
            fileName: `data/${filename}`,
            source: fs.readFileSync(fullPath, 'utf-8'),
          });
        }
      }

      for (const relPath of collectFilesRecursive(scenesDir)) {
        const fullPath = path.join(scenesDir, relPath);
        if (fs.existsSync(fullPath)) {
          this.emitFile({
            type: 'asset',
            fileName: `scenes/${relPath}`,
            source: fs.readFileSync(fullPath, 'utf-8'),
          });
        }
      }

      if (fs.existsSync(dracoSrcDir)) {
        for (const entry of fs.readdirSync(dracoSrcDir)) {
          if (entry.includes('encoder')) continue;
          const fullPath = path.join(dracoSrcDir, entry);
          if (fs.statSync(fullPath).isFile()) {
            this.emitFile({
              type: 'asset',
              fileName: `draco/${entry}`,
              source: fs.readFileSync(fullPath),
            });
          }
        }
      }
    },
  };
}

export default defineConfig({
  base: './',
  plugins: [react(), hexcellStaticAssetsPlugin()],
  build: {
    target: 'es2022',
    sourcemap: false,
    chunkSizeWarningLimit: 800,
    rollupOptions: {
      output: {
        manualChunks: {
          three: ['three'],
          r3f: ['@react-three/fiber', '@react-three/drei'],
        },
      },
    },
  },
  server: {
    fs: {
      allow: [__dirname, repoRoot],
    },
  },
});
