import { readFile, writeFile } from 'node:fs/promises';
import { dirname, extname, isAbsolute, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

const toolDir = dirname(fileURLToPath(import.meta.url));
const projectDir = dirname(toolDir);
const sourcePath = join(projectDir, 'index.html');
const requestedOutput = process.argv[2] || '建筑方案汇报-独立查看版.html';
const outputPath = isAbsolute(requestedOutput)
  ? requestedOutput
  : resolve(projectDir, requestedOutput);

const mimeByExtension = {
  '.jpg': 'image/jpeg',
  '.jpeg': 'image/jpeg',
  '.png': 'image/png',
  '.webp': 'image/webp',
  '.gif': 'image/gif',
  '.svg': 'image/svg+xml',
};

let html = await readFile(sourcePath, 'utf8');
const localSources = [...html.matchAll(/(?:src|data-full-src)=(['"])((?:images|assets)\/[^'"<>\s]+)\1/g)];
const encodedSources = new Map();

for (const match of localSources) {
  const relativePath = match[2];
  if (encodedSources.has(relativePath)) continue;
  const mime = mimeByExtension[extname(relativePath).toLowerCase()];
  if (!mime) continue;
  const file = await readFile(join(projectDir, ...relativePath.split('/')));
  encodedSources.set(relativePath, `data:${mime};base64,${file.toString('base64')}`);
}

for (const [relativePath, dataUri] of encodedSources) {
  html = html.replaceAll(`"${relativePath}"`, `"${dataUri}"`);
  html = html.replaceAll(`'${relativePath}'`, `'${dataUri}'`);
}

const motionPath = join(projectDir, 'assets', 'motion.min.js');
const motionSource = await readFile(motionPath);
const motionDataUri = `data:text/javascript;base64,${motionSource.toString('base64')}`;
html = html.replace(
  "motion = await import('./assets/motion.min.js');",
  `motion = await import('${motionDataUri}');`,
);
html = html.replace(/<link rel="modulepreload" href="assets\/motion\.min\.js">\s*/,'');

await writeFile(outputPath, html, 'utf8');
console.log(`Standalone HTML rebuilt: ${outputPath}`);
console.log(`Embedded ${encodedSources.size} local image asset(s) and Motion One.`);
