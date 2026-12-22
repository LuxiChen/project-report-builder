import { readFile } from 'node:fs/promises';
import vm from 'node:vm';

const htmlPath = new URL('../index.html', import.meta.url);
const html = await readFile(htmlPath, 'utf8');
const scripts = [...html.matchAll(/<script([^>]*)>([\s\S]*?)<\/script>/gi)];

scripts.forEach((match, index) => {
  const attributes = match[1] || '';
  const source = match[2] || '';
  if (/\btype\s*=\s*["']module["']/i.test(attributes)) {
    new vm.SourceTextModule(source, {identifier:`inline-module-${index + 1}.mjs`});
  } else {
    new vm.Script(source, {filename:`inline-script-${index + 1}.js`});
  }
});

console.log(`Inline script syntax passed: ${scripts.length} script block(s).`);
