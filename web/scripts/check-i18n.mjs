import { readFileSync, readdirSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

const i18nDir = join(dirname(fileURLToPath(import.meta.url)), '..', 'src', 'i18n');
const locales = readdirSync(i18nDir)
  .filter((name) => name.endsWith('.json'))
  .map((name) => name.replace(/\.json$/, ''))
  .sort();

const load = (name) => JSON.parse(readFileSync(join(i18nDir, `${name}.json`), 'utf8'));

const flattenKeys = (value, prefix = '') => {
  return Object.entries(value).flatMap(([key, child]) => {
    const path = `${prefix}${key}`;
    if (typeof child === 'string') return [path];
    return flattenKeys(child, `${path}.`);
  });
};

const baseKeys = new Set(flattenKeys(load('en')));
let failed = false;

if (!locales.includes('en')) {
  failed = true;
  console.error('Missing base locale: en.json');
}

for (const locale of locales) {
  const keys = new Set(flattenKeys(load(locale)));
  const missing = [...baseKeys].filter((key) => !keys.has(key));
  const extra = [...keys].filter((key) => !baseKeys.has(key));
  if (missing.length || extra.length) {
    failed = true;
    console.error(
      `[${locale}] missing: ${missing.join(', ') || '-'} | extra: ${extra.join(', ') || '-'}`,
    );
  }
}

if (failed) {
  process.exit(1);
}

console.log(`i18n OK (${locales.length} locales: ${locales.join(', ')}, ${baseKeys.size} keys)`);
