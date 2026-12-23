"use client";

import {useLayoutEffect,useRef,useState} from "react";
import {downloadFile} from "./saved-skills.jsx";
import LocalSkillTrial from "./local-skill-trial.jsx";
import {keepImport,savedImport,previousSelection} from "../lib/skill-recovery.mjs";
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
    if(!file)throw Error("Choose an archive or drop one skill folder.");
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
  if(!folder){
    const file=files[0];
    if(/\.(tar|tar\.gz|tgz)$/i.test(file.name))return {tar:await encode(file)};
    if(!/\.(zip|skill)$/i.test(file.name))throw Error("Choose a ZIP, .skill, TAR or compressed TAR file.");
    return {archive:await encode(file)};
  }
  const names=relative || files.map(file=>file.webkitRelativePath);
  if(names.some(name=>!name || /(^|\/)\.|\.(pem|key|p12|pfx)$|(^|\/)(id_rsa|id_ed25519|credentials)$/i.test(name)))
    throw Error("Choose a clean skill folder without hidden files, keys or credentials.");
  const entries=[];
  for(const [index,file] of files.entries())entries.push({name:names[index],content:await encode(file)});
  return {folder:entries};
}

export function PackageActions({form}){
  if(!form)return <p>{form===false?"Unsupported action definition. Actions stay inactive.":"No package actions."}</p>;
  return form.commands.map(command=><div key={command.name}>
    <p><strong><bdi>{command.label}</bdi></strong> <code dir="ltr">/{command.name}</code></p>
    {command.hint && <p dir="auto">{command.hint}</p>}
    {command.template && <p style={{whiteSpace:"pre-wrap"}} dir="auto">{command.originalTemplate || command.template}</p>}
    {command.fields.map(field=><p key={field.name}>
      <code dir="ltr">--{field.name}</code> <bdi>{field.label}</bdi> · {field.required?"Required":"Optional"} · {field.type==="choice"?
        field.options.map((v,i)=><bdi key={v}>{i?", ":""}{v}</bdi>):field.type==="number"?"1–9999":"Text"}
    </p>)}
  </div>);
}

export function ChangedActions({form,other}){
  if(!form)return <PackageActions form={form}/>;
  const commands=form.commands.filter(action=>!other?.commands?.some(entry=>
    entry.name===action.name && JSON.stringify(entry)===JSON.stringify(action)));
  return commands.length ? <PackageActions form={{commands}}/> : <p>No new or edited actions.</p>;
}

function IncomingChanges({item}){
  const diff=item.comparison;
  if(!diff)return null;
  const labels={added:"Added",removed:"Removed",changed:"Changed"};
  return <details>
    <summary>Compare with installed version</summary>
    <section aria-label="Incoming changes">
      {diff.repacked && <p>Same files and notices in a different package folder.</p>}
      {["files","notices"].map(key=>
        Object.entries(labels).map(([change,label])=>{
          const paths=diff[key][change];
          return paths.length>0 && <div key={key+change}>
            <strong>{label} {key} ({paths.length})</strong>
            {paths.map(path=><code key={path}><bdi>{path}</bdi></code>)}
          </div>;
        }))}
      <div className={css.compare}>
        {[["Installed",diff.current,diff.instructions,diff.previousActions,diff.incomingActions],
          ["Incoming",diff.incoming,item.instructions,diff.incomingActions,diff.previousActions]]
          .map(([label,version,text,actions,other])=><div key={label}>
            <strong>{label}</strong>
            <code dir="ltr">{version}</code>
            {diff.instructions!==undefined && <pre dir="auto">{text}</pre>}
            {diff.actionsChanged && <ChangedActions form={actions} other={other}/>}
          </div>)}
      </div>
    </section>
  </details>;
}

function Contents({item,selection}){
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
    {item.limitations?.map(reason=><p key={reason}>{reason}</p>)}
    <code dir="ltr">{item.source}</code>
    <code dir="ltr">Archive SHA-256 · {item.digest}</code>
    <IncomingChanges item={item}/>
    {!!item.inactiveFiles?.length && <details>
      <summary>{item.localTrial?"Script details":"Inactive files"} ({item.inactiveFiles.length})</summary>
      {!item.localTrial && <p>These files are stored for review. Camus does not run them. File types are based on names.</p>}
      {item.inactiveFiles.map(file=><div key={file.path}>
        <strong><bdi>{file.path}</bdi></strong>
        <p>{file.kind} · {file.size.toLocaleString()} bytes</p>
        <code dir="ltr">SHA-256 · {file.digest}</code>
      </div>)}
    </details>}
    <details><summary>Files ({item.files.length})</summary>
      {item.files.map(name=><code key={name}>{name}</code>)}</details>
    {item.launcher && <details><summary>Review launcher fields</summary>
      <PackageActions form={item.launcher}/>
    </details>}
    <details><summary>Read instructions</summary><pre dir="auto">{item.instructions}</pre></details>
    <button type="button" onClick={copy}>Copy skill text</button>
    <span role="status">{notice}</span>
    {item.notices.map(row=><details key={row.path}>
      <summary>Notice · <bdi>{row.path}</bdi></summary><pre dir="auto">{row.text}</pre></details>)}
    {item.warnings.map(value=><p key={value}>{value}</p>)}
    {selection && item.localTrial && <LocalSkillTrial {...item.localTrial} selection={selection}/>}
  </>;
}

export function PackExport({rows}){
  const packages=rows.filter(row=>row.package?.origin);
  if(packages.length<2)return null;
  return <PackReview packages={packages}/>;
}

function PackReview({packages}){
  const [picked,choose]=useState([]),[review,show]=useState(null);
  const [busy,working]=useState(false),[error,warn]=useState("");
  const request=useRef(null);
  function reset(){
    request.current?.abort();
    request.current=null;
    working(false);show(null);warn("");
  }
  useLayoutEffect(()=>()=>request.current?.abort(),[]);
  async function prepare(){
    if(request.current || picked.length<2 || picked.length>8)return;
    const controller=new AbortController();
    const {signal}=controller;
    request.current=controller;
    working(true);warn("");
    try{
      if(!review){
        const items=[];
        for(const entry of picked){
          const item=await gatewayPost("/skill-library/imports/installed",entry,false,signal);
          if(signal.aborted)return;
          items.push({item,entry});
        }
        show(items);
      }else{
        const selections=review.map(({item,entry})=>({package:entry,review:item.exportReview}));
        const response=await gatewayPost("/skill-library/imports/export-pack",{selections},true,signal);
        const file=await response.blob();
        if(signal.aborted)return;
        if(file.type!=="application/zip" || !file.size || file.size>limit)throw Error();
        downloadFile(file,"camus-skills.zip");
      }
    }catch(e){
      if(!signal.aborted){
        show(null);
        warn(e.status===400?"Check file sizes or choose fewer packages.":"Refresh Skills and review the current versions again.");
      }
    }finally{
      if(request.current===controller){request.current=null;working(false);}
    }
  }
  return <details className={css.box} onToggle={event=>{
    if(event.target===event.currentTarget && !event.currentTarget.open){reset();choose([]);}
  }}>
    <summary>Export a skill pack</summary>
    <p>Choose 2–8 installed packages. The ZIP includes their files, inactive scripts and notices. Check that you can share them. Permissions stay here.</p>
    <fieldset disabled={busy}>
      {packages.map(({package:{origin},name})=>{
        const checked=picked.includes(origin);
        return <label key={origin.skillId}>
          <input type="checkbox" checked={checked} disabled={!checked && picked.length===8}
            onChange={()=>{reset();choose(checked?picked.filter(value=>value!==origin):[...picked,origin]);}}/>
          <bdi>{name}</bdi> · {origin.versionRef.slice(7,19)}
        </label>;
      })}
    </fieldset>
    {review?.map(({entry,item})=><details key={entry.skillId}>
      <summary>Review <bdi>{entry.skillId}</bdi> · {item.files.length} files</summary>
      <Contents item={item}/>
    </details>)}
    <button type="button" disabled={busy || picked.length<2} onClick={prepare}>
      {busy?"Preparing…":review?"Download pack":"Review selected packages"}
    </button>
    {error && <p role="alert">{error}</p>}
  </details>;
}

function TrustedVersions({busy,perform,preview}){
  const [pins,setPins]=useState(null);
  const refresh=()=>perform(async()=>{
    setPins(null);
    setPins(await post("pins",{}));
  });
  return <details onToggle={event=>{if(event.target===event.currentTarget && event.currentTarget.open)refresh();}}>
    <summary>Trusted GitHub versions</summary>
    <p>Preview fetches only the selected commit. Review licenses and allow instructions separately.</p>
    {pins?.length===0 && <p>No trusted GitHub versions in General.</p>}
    {pins?.map(pin=><div key={pin.token}>
      <strong dir="ltr">{pin.repo}</strong>
      <code dir="ltr">{pin.commit}</code>
      <p>Publisher and repository IDs · {pin.identity}</p>
      <button type="button" disabled={busy} onClick={()=>preview(()=>({pin:pin.token}))}>
        Preview {pin.commit.slice(0,12)}
      </button>
    </div>)}
    <button type="button" disabled={busy} onClick={refresh}>Refresh trusted versions</button>
  </details>;
}

function FindPackage({busy,perform,preview}){
  const [query,write]=useState(""), [page,show]=useState(null);
  const search=()=>perform(async()=>{
    show(null);
    show(await post("search",{query:query.trim()}));
  });
  return <details>
    <summary>Find skills on GitHub</summary>
    <p>Search public repositories tagged agent-skill. Only the terms below go to GitHub when you search.</p>
    <div className={css.find}>
      <input type="search" aria-label="Public GitHub search" value={query} maxLength={96}
        autoComplete="off" disabled={busy} placeholder="Topic or keyword" onChange={e=>{write(e.target.value);show(null);}}
        onKeyDown={e=>{if(e.key==="Enter"&&!e.nativeEvent.isComposing){e.preventDefault();search();}}}/>
      <button type="button" disabled={busy} onClick={search}>{query.trim()?"Search GitHub":"Browse GitHub"}</button>
    </div>
    {page && <>
      <p role="status">{page.results.length?
        (page.partial?"Partial results. ":"")+"Choose a repository to check its current version and files.":
        "No matches. Try another term or paste a repository link."}</p>
      <div className={css.results}>
        {page.results.map(({repo,source,identity,description})=><button type="button" key={repo}
          disabled={busy} onClick={()=>preview(()=>({source,identity}))}>
          <strong dir="ltr">{repo}</strong>{description && <span dir="auto">{description}</span>}
        </button>)}
      </div>
    </>}
  </details>;
}

function LicenseChoices({busy,item,licenses,change}){
  const required=item.required || [];
  const [more,expand]=useState(false);
  const choices=names=>names.map(name=><label key={name}>
    <input type="checkbox" checked={licenses.includes(name)} onChange={event=>
      change(event.target.checked?[...licenses,name]:licenses.filter(id=>id!==name))}/>{name}
  </label>);
  const extra=item.choices.filter(name=>!required.includes(name));
  return <fieldset disabled={busy}><legend>Licenses covering these files</legend>
    <div className={css.row}>
      {choices(required.length?required:item.choices)}
      {!!required.length && !!extra.length && <button type="button" aria-expanded={more}
        onClick={()=>expand(!more)}>{more?"Show less":"Other licenses"}</button>}
    </div>
    {!!required.length && <div className={css.row}>{choices(extra.filter(name=>more || licenses.includes(name)))}</div>}
  </fieldset>;
}

function PackageChoices({bundle,item,busy,reset,choose}){
  const [query,filter]=useState(""), [limit,more]=useState(12);
  const terms=query.trim().toLowerCase().split(/\s+/);
  const all=bundle.labels?.length?bundle.labels:bundle.paths.map(path=>({path}));
  const [includeSaved,include]=useState(false);
  const completed=all.filter(row=>row.registered).length;
  const left=all.filter(row=>!row.collection && !row.registered);
  const visible=completed && left.length && !includeSaved ? left : all;
  const matches=visible.filter(row=>terms.every(t=>[row.name,row.description,row.path]
    .some(field=>field?.toLowerCase().includes(t))));
  return <>
    <code dir="ltr">{bundle.source}</code>
    {completed>0 && <div className={css.row}>
      <span role="status">{left.length ? left.length+" remaining" : "All entries saved"} · {completed} in Skills</span>
      {left.length>0 && <button type="button" disabled={busy} onClick={()=>{
        include(!includeSaved);filter("");more(12);reset();
      }}>{includeSaved?"Show remaining":"Show all entries"}</button>}
    </div>}
    <label>Filter by name, purpose or path
      <input type="search" autoComplete="off" value={query} disabled={busy}
        onChange={e=>{filter(e.target.value);more(12);reset();}}/>
    </label>
    {(!completed || query) && <p role="status">{matches.length?"Choose a skill to review · "+matches.length+" of "+visible.length:"No matching skills in this package."}</p>}
    <div className={css.results}>
      {matches.slice(0,limit).map(({path,name,description,collection,registered})=>
        <button type="button" disabled={busy || collection} key={path} aria-pressed={path===item?.selected} onClick={()=>choose(path)}>
          {name && <strong dir="auto">{name}</strong>}
          {description && <span dir="auto">{description}</span>}
          {registered && <span>{registered==="installed"?"Installed":"Saved version"}</span>}
          {collection && <span>Collection · Choose a skill inside this folder</span>}
          <code dir="ltr">{path}</code>
        </button>)}
      {matches.length>limit && <button type="button" onClick={()=>more(limit+12)}>Show more skills</button>}
    </div>
  </>;
}

export default function PackageImport({onDone,installed,draftContext,onOpen,panel}){
  const [saved,bookmark]=useState(null),[storageError,failed]=useState(false);
  const scope=useRef(null);
  useLayoutEffect(()=>{
    if(!draftContext || scope.current===draftContext)return;
    scope.current=draftContext;
    try{bookmark(savedImport(draftContext));}catch{failed(true);}
  },[draftContext]);
  function remember(ticket,selected){
    if(!scope.current)return;
    try{
      keepImport(scope.current,ticket,selected);
      bookmark(savedImport(scope.current));failed(false);
    }catch{failed(true);}
  }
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
    remember(ticket,selected);
    if(!selected)return;
    try{select(await post("details",{token:ticket.token,selected}));}
    catch(error){
      if(error.status===409)show(null);
      throw error;
    }
  }
  async function inspect(ticket){
    const previous=previousSelection(saved,ticket);
    show(ticket);
    const finished=ticket.labels?.some(row=>row.path===previous && row.registered);
    const selected=finished ? null : previous || (!ticket.continued && ticket.paths.length===1 ? ticket.paths[0] : null);
    await choose(ticket,selected);
  }
  const preview=body=>perform(async()=>{
    clear();show(null);
    try{await inspect(await post("preview",await body()));}
    catch(error){
      if(installed && (!error.status || error.status===502)){
        warn("Update source unavailable. You can still review the installed files.");
        return;
      }
      throw error;
    }
  });
  const resume=()=>perform(async()=>{
    clear();
    await inspect(await post("resume",{previewRef:saved.previewRef}));
  });
  const load=(event,folder)=>{
    const files=Array.from(event.currentTarget.files);
    event.currentTarget.value="";
    if(files.length)preview(()=>upload(files,folder));
  };
  const save=again=>perform(async()=>{
    let result;
    try{
      result=await post("install",{token:bundle.token,selected:item.selected,review:item.review,licenses,confirmed,
        ...(again?{continueCollection:true}:{})});
    }catch(error){
      // A lost response can mean a committed install. Never retry a write or
      // carry the old consent into a second attempt.
      clear();show(null);
      window.dispatchEvent(new Event("camus:skills-refresh"));
      const reason=error.status===409 ? "This review is out of date." :
        error.status ? error.message : "Couldn’t confirm the installation.";
      warn(reason+(saved?" Resume the import or choose the source again.":" Check Skills before reviewing again."));
      return;
    }
    clear();change("");
    const next=result.remaining;
    remember(next);
    show(next || null);
    onDone(result.name,result.staged,!!next);
  });
  const exportPackage=()=>perform(async()=>{
    const response=await gatewayPost("/skill-library/imports/export",{package:installed,review:item.exportReview},true);
    const file=await response.blob();
    if(file.type!=="application/zip" || !file.size || file.size>limit)throw Error("Check this package and try again.");
    downloadFile(file,installed.skillId+".skill");
  });
  const reopen=()=>perform(async()=>{
    clear();show(null);
    select(await post("installed",installed));
  });
  return <details ref={panel} className={css.box} onToggle={event=>{
    if(event.currentTarget===event.target)onOpen?.(event.currentTarget.open);
  }}>
    <summary>{installed?"Package contents and origin":"Install a skill package"}</summary>
    {error && !bundle && !item && <p role="alert">{error}</p>}
    {saved && !bundle && <div className={css.row}>
      <button disabled={busy} onClick={resume}>Resume import</button>
      <button disabled={busy} onClick={()=>{remember(null);warn("");}}>Forget import</button>
    </div>}
    {storageError && <p role="status">Can’t update import recovery in this tab.</p>}
    {installed ? <div className={css.row}>
      <button disabled={busy} onClick={reopen}>Review installed files</button>
      {installed.remote && <button disabled={busy} onClick={()=>preview(()=>({update:installed}))}>Check GitHub for updates</button>}
    </div> : <>
      {!bundle && <>
        <TrustedVersions busy={busy} perform={perform} preview={preview}/>
        <FindPackage busy={busy} perform={perform} preview={preview}/>
      </>}
      <div hidden={!!bundle}>
      <p className={css.drop} onDragOver={e=>e.preventDefault()} onDrop={e=>{
        e.preventDefault();
        const files=Array.from(e.dataTransfer.files);
        const entry=e.dataTransfer.items[0]?.webkitGetAsEntry?.();
        if(files.length!==1 && !entry?.isDirectory){warn("Drop one archive or folder at a time.");return;}
        preview(()=>dropped(entry,files[0]));
      }}>Drop one ZIP, .skill, TAR, .tar.gz, .tgz or skill folder here. Up to 16 MiB. No code runs.</p>
      <div className={css.row}>
        <label>Skill archive<input type="file" accept=".zip,.skill,.tar,.tar.gz,.tgz,application/zip" disabled={busy} onChange={e=>load(e,false)}/></label>
        <label>Skill folder<input type="file" multiple ref={node=>node?.setAttribute("webkitdirectory","")}
          disabled={busy} onChange={e=>load(e,true)}/></label>
      </div>
      <label>GitHub or skills.sh link, or npx skills add command
        <input type="text" maxLength={4096} disabled={busy} autoComplete="off" spellCheck={false} value={url}
          onChange={e=>{clear();show(null);change(e.target.value);}} placeholder="https://github.com/owner/repository"/></label>
      <p>Public repositories only. Commands are read as text.</p>
      <button disabled={busy || !url.trim()} onClick={()=>preview(()=>({source:url}))}>Preview from GitHub</button>
      </div>
    </>}
    {bundle && <>
      {bundle.converted && <p>Converted from TAR to a local ZIP for review and installation. The original archive stays unchanged.</p>}
      <p>{bundle.continued?"Choose the next skill. The original 10-minute review still applies.":"Review expires after 10 minutes."} {bundle.paths.length} {bundle.paths.length===1?"entry":"entries"} found.</p>
      {(bundle.paths.length>1 || bundle.continued) && <PackageChoices key={bundle.token} bundle={bundle} item={item}
        busy={busy} reset={()=>{clear();remember(bundle);}} choose={path=>perform(()=>choose(bundle,path))}/>}
      {bundle.paths.length===1 && !bundle.continued && !item && !busy &&
        <button type="button" onClick={()=>perform(()=>choose(bundle,bundle.paths[0]))}>Retry file review</button>}
    </>}
    {item && <Contents key={item.digest+item.name} item={item} selection={installed}/>}
    {item && installed && !bundle && <>
      <p>Take this version and its notices to another installation. The copy needs a new review. Access and settings stay here.</p>
      {item.inactiveFiles?.length>0 && <p>The archive includes the script files listed above. Review them before sharing.</p>}
      <button type="button" disabled={busy} onClick={exportPackage}>Download .skill</button>
    </>}
    {item && bundle && (item.blocked?<p role="status">{item.blocked}</p>:<>
      {item.required?.length>0 && <p>Declared in files · {item.required.join(", ")}</p>}
      <LicenseChoices key={item.review} {...{busy,item,licenses}} change={next=>{set(next);check(false);}}/>
      <p>Leave this package uninstalled if any terms are unclear or missing from this list.</p>
      <label><input type="checkbox" disabled={busy || !licenses.length} checked={confirmed} onChange={e=>check(e.target.checked)}/>
        I verified the origin, files and all applicable licenses and notices for personal use.</label>
      <p>{item.staged?"Your current version stays active until you switch.":"Starts disabled in General."} Installation grants no permissions and creates no native copy.</p>
      <div className={css.row}>
        <button disabled={busy || !confirmed || !licenses.length || item.required.some(name=>!licenses.includes(name))} onClick={()=>save(false)}>{item.staged?"Stage update":"Install package"}</button>
        {bundle.labels?.some(row=>!row.collection && !row.registered && row.path!==item.selected) &&
          <button disabled={busy || !confirmed || !licenses.length || item.required.some(name=>!licenses.includes(name))}
            onClick={()=>save(true)}>{item.staged?"Stage and review another":"Install and review another"}</button>}
      </div>
    </>)}
    {busy && <p role="status">Checking package…</p>}
    {error && (bundle || item) && <p role="alert">{error}</p>}
    {(bundle || item) && <button disabled={busy} onClick={()=>{clear();show(null);remember(null);}}>Close review</button>}
  </details>;
}
