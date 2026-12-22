import { readFile, readdir, writeFile } from 'node:fs/promises';
import { dirname, extname, isAbsolute, join, relative, resolve, sep } from 'node:path';
import { fileURLToPath } from 'node:url';

const toolDir = dirname(fileURLToPath(import.meta.url));
const projectDir = dirname(toolDir);
const sourcePath = join(projectDir, 'index.html');
const requestedStandalone = process.argv[2] || '建筑方案汇报-独立查看版.html';
const standalonePath = isAbsolute(requestedStandalone)
  ? requestedStandalone
  : resolve(projectDir, requestedStandalone);

const mimeByExtension = {
  '.jpg': 'image/jpeg',
  '.jpeg': 'image/jpeg',
  '.png': 'image/png',
  '.webp': 'image/webp',
  '.gif': 'image/gif',
  '.svg': 'image/svg+xml',
};

async function collectFiles(directory) {
  const entries = await readdir(directory, { withFileTypes: true });
  const nested = await Promise.all(entries.map(async (entry) => {
    const fullPath = join(directory, entry.name);
    return entry.isDirectory() ? collectFiles(fullPath) : [fullPath];
  }));
  return nested.flat();
}

let html = await readFile(standalonePath, 'utf8');
let restoredAssets = 0;

for (const folder of ['images', 'assets']) {
  const directory = join(projectDir, folder);
  for (const filePath of await collectFiles(directory)) {
    const mime = mimeByExtension[extname(filePath).toLowerCase()];
    if (!mime) continue;
    const dataUri = `data:${mime};base64,${(await readFile(filePath)).toString('base64')}`;
    if (!html.includes(dataUri)) continue;
    const relativePath = relative(projectDir, filePath).split(sep).join('/');
    html = html.replaceAll(`"${dataUri}"`, `"${relativePath}"`);
    html = html.replaceAll(`'${dataUri}'`, `'${relativePath}'`);
    restoredAssets += 1;
  }
}

const motionPath = join(projectDir, 'assets', 'motion.min.js');
const motionDataUri = `data:text/javascript;base64,${(await readFile(motionPath)).toString('base64')}`;
html = html.replace(
  `motion = await import('${motionDataUri}');`,
  "motion = await import('./assets/motion.min.js');",
);

if (!html.includes('<link rel="modulepreload" href="assets/motion.min.js">')) {
  html = html.replace('</title>', '</title>\n<link rel="modulepreload" href="assets/motion.min.js">');
}

await writeFile(sourcePath, html, 'utf8');
console.log(`Source HTML restored from standalone: ${sourcePath}`);
console.log(`Restored ${restoredAssets} embedded image asset(s) and Motion One.`);
