"use client";

import {useState} from "react";
import {gatewayPost} from "../lib/gateway.mjs";
import css from "./skill-import.module.css";

const post=(action,body)=>gatewayPost("/skill-library/imports/"+action,body);
const limit=16*1024*1024;
async function encode(file){
  const bytes=new Uint8Array(await file.arrayBuffer());
  let raw="";
  for(let i=0;i<bytes.length;i+=32768)raw+=String.fromCharCode(...bytes.subarray(i,i+32768));
  return btoa(raw);
}
async function dropped(entry,file){
  if(!entry?.isDirectory){
    if(!file || !/\.zip$/i.test(file.name))throw Error("Choose a ZIP or drop one skill folder.");
    return upload([file],false);
  }
  const files=[],names=[];
  let count=0,size=0;
  async function visit(item,path,depth){
    if(++count>4096 || depth>48 || !item.name || item.name.startsWith("."))
      throw Error("Choose a smaller folder without hidden files.");
    const name=path+item.name;
    if(item.isFile){
      const value=await new Promise((ok,fail)=>item.file(ok,fail));
      size+=value.size;
      if(size>limit)throw Error("Choose a folder up to 16 MiB.");
      files.push(value);names.push(name);
    }else if(item.isDirectory){
      const reader=item.createReader();
      for(;;){
        const entries=await new Promise((ok,fail)=>reader.readEntries(ok,fail));
        if(!entries.length)break;
        for(const child of entries)await visit(child,name+"/",depth+1);
      }
    }else throw Error("Choose a folder of regular files.");
  }
  await visit(entry,"",0);
  return upload(files,true,names);
}

async function upload(files,folder,relative){
  if(files.length>4096 || files.reduce((total,file)=>total+file.size,0)>limit)
    throw Error("Choose up to 4,096 files totaling at most 16 MiB.");
  if(!folder)return {archive:await encode(files[0])};
  const names=relative || files.map(file=>file.webkitRelativePath);
  if(names.some(name=>!name || /(^|\/)\.|\.(pem|key|p12|pfx)$|(^|\/)(id_rsa|id_ed25519|credentials)$/i.test(name)))
    throw Error("Choose a clean skill folder without hidden files, keys or credentials.");
  const entries=[];
  for(const [index,file] of files.entries())entries.push({name:names[index],content:await encode(file)});
  return {folder:entries};
}

function Contents({item}){
  const [notice,announce]=useState("");
  async function copy(){
    try {
      await navigator.clipboard.writeText(item.instructions);
      announce("Copied SKILL.md. Keep its notices with any copy you share.");
    } catch {announce("Select the text in Read instructions and copy it manually.");}
  }
  return <>
    <p><strong dir="auto">{item.name}</strong> · {item.compatibility}</p>
    {item.description && <p dir="auto">{item.description}</p>}
    <code dir="ltr">{item.source}</code>
    <code dir="ltr">Archive SHA-256 · {item.digest}</code>
    <details><summary>Files ({item.files.length})</summary>
      {item.files.map(name=><code key={name}>{name}</code>)}</details>
    <details><summary>Read instructions</summary><pre dir="auto">{item.instructions}</pre></details>
    <button type="button" onClick={copy}>Copy skill text</button>
    <span role="status">{notice}</span>
    {item.notices.map(row=><details key={row.path}>
      <summary>Notice · <bdi>{row.path}</bdi></summary><pre dir="auto">{row.text}</pre></details>)}
    {item.warnings.map(value=><p key={value}>{value}</p>)}
  </>;
}

export default function PackageImport({onDone,installed}){
  const [url,change]=useState("");
  const [bundle,show]=useState(null), [item,select]=useState(null);
  const [busy,work]=useState(false), [error,warn]=useState("");
  const [licenses,set]=useState([]), [confirmed,check]=useState(false);
  const clear=()=>{set([]);check(false);select(null);warn("");};
  async function perform(task){
    if(busy)return;
    warn("");work(true);
    try {await task();}catch(e){warn(e.message || "Review this source again.");}
    finally{work(false);}
  }
  async function choose(ticket,selected){
    clear();
    if(selected)select(await post("details",{token:ticket.token,selected}));
  }
  const preview=body=>perform(async()=>{
    clear();show(null);
    const ticket=await post("preview",await body());
    show(ticket);
    if(ticket.paths.length===1)await choose(ticket,ticket.paths[0]);
  });
  const load=(event,folder)=>{
    const files=Array.from(event.currentTarget.files);
    event.currentTarget.value="";
    if(files.length)preview(()=>upload(files,folder));
  };
  const save=()=>perform(async()=>{
    const result=await post("install",{token:bundle.token,selected:item.selected,review:item.review,licenses,confirmed});
    clear();show(null);change("");onDone(result.name,result.staged);
  });
  const reopen=()=>perform(async()=>{
    clear();show(null);
    select(await post("installed",installed));
  });
  return <details className={css.box}>
    <summary>{installed?"Package contents and origin":"Install a skill package"}</summary>
    {installed ? <div className={css.row}>
      <button disabled={busy} onClick={reopen}>Review installed files</button>
      {installed.remote && <button disabled={busy} onClick={()=>preview(()=>({update:installed}))}>Check GitHub for updates</button>}
    </div> : <>
      <p className={css.drop} onDragOver={e=>e.preventDefault()} onDrop={e=>{
        e.preventDefault();
        const files=Array.from(e.dataTransfer.files);
        const entry=e.dataTransfer.items[0]?.webkitGetAsEntry?.();
        if(files.length!==1 && !entry?.isDirectory){warn("Drop one ZIP or folder at a time.");return;}
        preview(()=>dropped(entry,files[0]));
      }}>Drop one ZIP or skill folder here, or choose it below. Up to 16 MiB. No code runs.</p>
      <div className={css.row}>
        <label>ZIP file<input type="file" accept=".zip,application/zip" disabled={busy} onChange={e=>load(e,false)}/></label>
        <label>Skill folder<input type="file" multiple ref={node=>node?.setAttribute("webkitdirectory","")}
          disabled={busy} onChange={e=>load(e,true)}/></label>
      </div>
      <label>GitHub or skills.sh link, or npx skills add command
        <input type="text" maxLength={4096} disabled={busy} autoComplete="off" spellCheck={false} value={url}
          onChange={e=>{clear();show(null);change(e.target.value);}} placeholder="https://github.com/owner/repository"/></label>
      <p>Public repositories only. Commands are read as text.</p>
      <button disabled={busy || !url.trim()} onClick={()=>preview(()=>({source:url}))}>Preview from GitHub</button>
    </>}
    {bundle && <>
      <p>Review expires after 10 minutes. {bundle.paths.length} {bundle.paths.length===1?"skill":"skills"} found.</p>
      <label>Skill file<select disabled={busy} value={item?.selected||""}
        onChange={e=>{const path=e.target.value;perform(()=>choose(bundle,path));}}>
        <option value="">Choose a skill</option>
        {bundle.paths.map(path=><option key={path}>{path}</option>)}
      </select></label>
    </>}
    {item && <Contents key={item.digest+item.name} item={item}/>}
    {item && bundle && (item.blocked?<p role="status">{item.blocked}</p>:<>
      {item.required?.length>0 && <p>Declared in files · {item.required.join(", ")}</p>}
      <fieldset disabled={busy}><legend>Licenses covering these files</legend>
        <div className={css.row}>{item.choices.map(name=><label key={name}>
          <input type="checkbox" checked={licenses.includes(name)} onChange={e=>{
            set(e.target.checked?[...licenses,name]:licenses.filter(id=>id!==name));check(false);
          }}/>{name}</label>)}</div>
      </fieldset>
      <p>Leave this package uninstalled if any terms are unclear or missing from this list.</p>
      <label><input type="checkbox" disabled={busy || !licenses.length} checked={confirmed} onChange={e=>check(e.target.checked)}/>
        I verified the origin, files and all applicable licenses and notices for personal use.</label>
      <p>{item.staged?"Your current version stays active until you switch.":"Starts disabled in General."} Installation grants no permissions and creates no native copy.</p>
      <button disabled={busy || !confirmed || !licenses.length || item.required.some(name=>!licenses.includes(name))} onClick={save}>{item.staged?"Stage update":"Install package"}</button>
    </>)}
    {busy && <p role="status">Checking package…</p>}
    {error && <p role="alert">{error}</p>}
    {(bundle || item) && <button disabled={busy} onClick={()=>{clear();show(null);}}>Close review</button>}
  </details>;
}
