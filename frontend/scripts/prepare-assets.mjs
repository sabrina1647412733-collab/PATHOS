import {readFileSync,writeFileSync} from 'node:fs';
import {gzipSync} from 'node:zlib';
// HTTP compression only: decoded GLBs retain every original byte and vertex.
let original=0,compressed=0;
for(const file of ['body.glb','lungs.glb']){
 const url=new URL('../public/anatomy/'+file,import.meta.url),raw=readFileSync(url),packed=gzipSync(raw,{level:9});
 writeFileSync(new URL(url.href+'.gz'),packed);original+=raw.length;compressed+=packed.length;
}
console.log(`Anatomy transport: ${original} → ${compressed} bytes (lossless gzip)`);
