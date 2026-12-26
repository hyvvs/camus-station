import { mkdir, writeFile, copyFile } from "node:fs/promises";
import sharp from "sharp";
import { BRAND, brandSvg } from "../lib/brand.mjs";
const exportsDir = new URL("../public/brand/", import.meta.url);
const runtimeDir = new URL("../public/desktop/brand/", import.meta.url);
await Promise.all([mkdir(exportsDir, { recursive: true }), mkdir(runtimeDir, { recursive: true })]);
const icon = Buffer.from(brandSvg({ icon: true }));
for (const [name, options] of [["logo.svg", {}], ["logo-light.svg", { light: true }], ["wordmark.svg", { wordmark: true }], ["wordmark-light.svg", { wordmark: true, light: true }], ["icon.svg", { icon: true }]]) {
  const svg = brandSvg(options);
  await Promise.all([writeFile(new URL(name, exportsDir), svg), writeFile(new URL(name, runtimeDir), svg)]);
}
for (const [name, size] of [["icon-192.png",192],["icon-512.png",512],["apple-touch-icon.png",180]]) {
  const png = await sharp(icon).resize(size,size).png().toBuffer();
  await writeFile(new URL(name, exportsDir),png); await writeFile(new URL(name,runtimeDir),png);
}
for (const kind of ["logo","wordmark"]) for (const [mode,light] of [["light",false],["dark",true]]) {
  const png=await sharp(Buffer.from(brandSvg({wordmark:kind==="wordmark",light}))).resize(kind==="wordmark"?738:192).png().toBuffer();
  for(const directory of [exportsDir,runtimeDir])await writeFile(new URL(`${kind}-${mode}.png`,directory),png);
}
const sizes=[16,32,48], pngs=await Promise.all(sizes.map(size=>sharp(icon).resize(size,size).png().toBuffer()));
const header=Buffer.alloc(6+sizes.length*16); header.writeUInt16LE(1,2); header.writeUInt16LE(sizes.length,4);
let offset=header.length;
for(let i=0;i<sizes.length;i++) { const at=6+i*16;header[at]=sizes[i];header[at+1]=sizes[i];header.writeUInt16LE(1,at+4);header.writeUInt16LE(32,at+6);header.writeUInt32LE(pngs[i].length,at+8);header.writeUInt32LE(offset,at+12);offset+=pngs[i].length; }
const ico=Buffer.concat([header,...pngs]);
await writeFile(new URL("favicon.ico",exportsDir),ico);await writeFile(new URL("favicon.ico",runtimeDir),ico);
console.log(`Built ${BRAND.name} vector and application icons`);
