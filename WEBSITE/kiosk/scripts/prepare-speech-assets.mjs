import {copyFile,mkdir} from 'node:fs/promises';
import {fileURLToPath} from 'node:url';
import path from 'node:path';
const root=path.resolve(path.dirname(fileURLToPath(import.meta.url)),'..');
const source=path.join(root,'node_modules/@echogarden/espeak-ng-emscripten');
const target=path.join(root,'public/speech/espeak-0.3.5');
await mkdir(target,{recursive:true});
for(const file of ['espeak-ng.js','espeak-ng.data','COPYING','README.md'])await copyFile(path.join(source,file),path.join(target,file));
console.log('Prepared bundled English, Tamil, Hindi and Telugu speech assets.');
