/** Check image bytes; Windows file associations can omit or mislabel the MIME type. */
export function backgroundMime(bytes) {
  const b = new Uint8Array(bytes);
  if ([137,80,78,71,13,10,26,10].every((v,i)=>b[i]===v)) return "image/png";
  if (b[0]===255 && b[1]===216 && b[2]===255) return "image/jpeg";
  if ([82,73,70,70].every((v,i)=>b[i]===v) && [87,69,66,80].every((v,i)=>b[i+8]===v)) return "image/webp";
  return null;
}

export function backgroundLimits(server = {}, memory = 4) {
  const gib=Number.isFinite(memory)&&memory>0 ? memory : 4;
  return {maxBytes:Math.min(server.maxBytes ?? 128*1024*1024,Math.max(16,gib*16)*1024*1024),maxPixels:Math.min(server.maxPixels ?? 256_000_000,Math.max(32,gib*32)*1_000_000),maxSide:server.maxSide ?? 32768};
}

/** Validate and preview the original raster; never resample or re-encode it. */
export async function openBackground(input, policy) {
  const limits=backgroundLimits(policy ?? {},navigator.deviceMemory);
  if(!limits.maxBytes)throw new Error("Free some workspace storage before adding a background.");
  if(input.size>limits.maxBytes)throw new Error(`This image exceeds the current allowance of ${Math.floor(limits.maxBytes/1024/1024)} MB. Free space or try on a device with more memory.`);
  const type=backgroundMime(await input.slice(0,12).arrayBuffer());
  if(!type)throw new Error("Choose a PNG, JPEG or WebP image.");
  const file=input.type===type ? input : new File([input],input.name,{type,lastModified:input.lastModified});
  const url=URL.createObjectURL(file), image=new Image();
  try {
    await new Promise((resolve,reject)=>{image.onload=resolve;image.onerror=()=>reject(new Error("This image could not be opened."));image.src=url;});
    const width=image.naturalWidth,height=image.naturalHeight;
    if(Math.max(width,height)>limits.maxSide)throw new Error(`Choose an image at most ${limits.maxSide.toLocaleString()} pixels per side.`);
    if(width*height>limits.maxPixels)throw new Error(`This image exceeds this device's current allowance of ${Math.floor(limits.maxPixels/1_000_000)} megapixels.`);
    return {file,url,width,height};
  } catch(error) {URL.revokeObjectURL(url);throw error;}
}
