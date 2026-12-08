// Python ↔ JS tutarlılık kontrolünün JS tarafı (Aşama 12).
// Uygulamanın kendi modüllerini (src/core) değiştirmeden çağırır; aynı yüz noktalarından JS'in
// hesapladığı oranları, sınıflandırmayı, kafa pozunu ve ten oranını JSON olarak yazar.
//
// Kullanım: node ml/js_parity.mjs <girdi.json> <çıktı.json>   (genellikle parity_check.py çağırır)

import { readFileSync, writeFileSync } from 'node:fs';
import { classifyFaceShape, measureFace } from '../src/core/faceShape.js';
import { eulerAngles, matrixFromMediaPipe, rotationFromMatrix } from '../src/core/headPose.js';
import { skinCoverage } from '../src/core/skinCheck.js';
import { computeMlFeatures } from '../src/core/faceShapeFeatures.js';

const [input, output] = process.argv.slice(2);
const samples = JSON.parse(readFileSync(input, 'utf8'));

const results = samples.map((s) => {
  const face = s.face.map(([x, y, z]) => ({ x, y, z }));
  const m = measureFace(face, s.width, s.height);
  const c = classifyFaceShape(m.ratios);
  return {
    key: s.key,
    ratios: m.ratios,
    px: m.px,
    mouthOpen: m.mouthOpen,
    angleAsymmetry: m.angleAsymmetry,
    shape: c.shape,
    probability: c.probability,
    margin: c.margin,
    angles: eulerAngles(rotationFromMatrix(matrixFromMediaPipe(s.matrix_colmajor))),
    forehead: skinCoverage(s.forehead_rgb, s.cheek_rgb),
    ml: computeMlFeatures(face, s.width, s.height),
  };
});

writeFileSync(output, JSON.stringify(results));
console.log(`JS: ${results.length} örnek hesaplandı`);
