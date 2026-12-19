// Builds the Kolaa app shell into dist/ (used by GitHub Pages for iPhone/web and by the Android app).
import { build } from 'esbuild';
import { cpSync, mkdirSync, rmSync, readdirSync, copyFileSync, writeFileSync } from 'fs';

const BUILD = new Date().toISOString().replace(/[-:T.Z]/g, '').slice(0, 14);
const repo = process.env.GITHUB_REPOSITORY || '';
const [owner, name] = repo.split('/');
const SITE_URL = process.env.KOLAA_SITE_URL || (repo ? (name.toLowerCase() === owner.toLowerCase() + '.github.io' ? `https://${owner.toLowerCase()}.github.io/` : `https://${owner.toLowerCase()}.github.io/${name}/`) : '');
const APK_URL = process.env.KOLAA_APK_URL || (SITE_URL ? SITE_URL + 'Kolaa.apk' : '');
const APK_CODE = Number(process.env.KOLAA_VERSION_CODE || 0), APK_NAME = process.env.KOLAA_VERSION_NAME || '';
rmSync('dist', { recursive: true, force: true });
mkdirSync('dist', { recursive: true });

await build({ entryPoints: ['src/app.js'], bundle: true, splitting: true, format: 'esm', outdir: 'dist', minify: true, target: ['es2020', 'safari15'],
  chunkNames: 'chunks/[name]-[hash]', define: { __APK_URL__: JSON.stringify(APK_URL), __SITE_URL__: JSON.stringify(SITE_URL) }, legalComments: 'none' });
await build({ entryPoints: ['src/sw.js'], bundle: true, format: 'iife', outfile: 'dist/sw.js', minify: true, target: ['es2020', 'safari15'],
  define: { __BUILD__: JSON.stringify(BUILD), __APK_URL__: '""', __SITE_URL__: '""' }, legalComments: 'none' });

copyFileSync('src/index.html', 'dist/index.html');
copyFileSync('src/manifest.webmanifest', 'dist/manifest.webmanifest');
cpSync('art/out/web/icons', 'dist/icons', { recursive: true });
cpSync('art/out/web/kolaa', 'dist/kolaa', { recursive: true });
mkdirSync('dist/sounds', { recursive: true });
for (const f of readdirSync('art/out/sounds')) if (f.endsWith('.mp3')) copyFileSync('art/out/sounds/' + f, 'dist/sounds/' + f);
writeFileSync('dist/version.json', JSON.stringify({ build: BUILD, site: SITE_URL, apkCode: APK_CODE, apkName: APK_NAME }));
writeFileSync('dist/.nojekyll', '');
console.log('Kolaa shell built', BUILD, APK_URL || '(no APK link)');
