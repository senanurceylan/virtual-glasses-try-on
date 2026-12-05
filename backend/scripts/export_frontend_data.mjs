// Frontend'deki gözlük kataloğunu backend seed dosyasına aktarır.
// Kaynak: src/render/glassesCatalog.js (o da src/core/frameStyles.js'ten üretilir).
// Frontend koduna dokunmaz; yalnızca okur.
//
// Kullanım (proje kökünden):  node backend/scripts/export_frontend_data.mjs
//   --print : dosyaya yazmak yerine JSON'u ekrana basar (eşlik testi bunu kullanır)

import { writeFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { GLASSES } from '../../src/render/glassesCatalog.js';

const here = dirname(fileURLToPath(import.meta.url));
const json = `${JSON.stringify(GLASSES, null, 2)}\n`;

if (process.argv.includes('--print')) {
  process.stdout.write(json);
} else {
  const out = join(here, '..', 'app', 'seed', 'data', 'glasses.json');
  writeFileSync(out, json);
  console.log(`${GLASSES.length} gözlük yazıldı → ${out}`);
}
