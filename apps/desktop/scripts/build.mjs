import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import {fileURLToPath} from "node:url";
import {spawnSync} from "node:child_process";
const desktop=path.resolve(path.dirname(fileURLToPath(import.meta.url)),"..");
const root=path.resolve(desktop,"../..");
if(os.platform()==="win32"){
 const disk=fs.statfsSync("C:\\");const available=Number(disk.bavail)*Number(disk.bsize);
 if(available<10*1024**3)throw new Error(`C: has ${(available/1024**3).toFixed(1)} GiB free; retain at least 10 GiB before building. Reclaim disposable build cache while preserving data and rollback images.`);
 console.log(`C: storage reserve: ${(available/1024**3).toFixed(1)} GiB free`);
}
const python=process.env.CAMUS_BUILD_PYTHON||(os.platform()==="win32"?"python":"python3");
const notices=spawnSync(python,[path.join(desktop,"scripts","collect-notices.py")],{cwd:root,stdio:"inherit"});
if(notices.error)throw notices.error;
if(notices.status!==0)process.exit(notices.status??1);
const target=process.env.CARGO_TARGET_DIR||path.join(root,".phase0-artifacts","desktop-target");
const result=spawnSync(process.execPath,[path.join(desktop,"node_modules","@tauri-apps","cli","tauri.js"),"build",...process.argv.slice(2)],{cwd:desktop,stdio:"inherit",env:{...process.env,CARGO_TARGET_DIR:target,NEXT_TELEMETRY_DISABLED:"1"}});
if(result.error)throw result.error;process.exitCode=result.status??1;
