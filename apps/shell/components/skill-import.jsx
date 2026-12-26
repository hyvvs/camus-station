"use client";

import {useLayoutEffect,useRef,useState} from "react";
import {downloadFile} from "./saved-skills.jsx";
import LocalSkillTrial from "./local-skill-trial.jsx";
import {keepImport,savedImport,previousSelection,keepPack,savedPack,packageKey} from "../lib/skill-recovery.mjs";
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

function IncomingChanges({item,compare,busy}){
  const diff=item.comparison;
  if(!diff)return null;
  const labels={added:"Added",removed:"Removed",changed:"Changed"};
  const saved=item.compareVersions && item.compareVersions[0]!==diff.current;
  const conflicts=new Set(diff.divergent);
  return <details>
    <summary>{saved?"Compare with saved version":"Compare with installed version"}</summary>
    <section aria-label="Incoming changes">
      {item.compareVersions && <label className={css.reference}>Compare incoming with
        <select value={diff.current} disabled={busy} onChange={event=>compare(event.target.value)}>
          {item.compareVersions.map((ref,index)=><option key={ref} value={ref}>
            {index?"Saved":"Installed"} · {ref.slice(7,19)}
          </option>)}
        </select>
      </label>}
      {conflicts.size>0 && <div>
        <strong>Edited differently in both copies</strong>
        {Object.entries(labels).map(([change,label])=>diff.files[change].filter(path=>conflicts.has(path))
          .map(path=><code key={path}>{label} · <bdi>{path}</bdi></code>))}
      </div>}
      {!!diff.scriptChanges?.length && <div>
        <strong>Script classification changed</strong>
        {diff.scriptChanges.map(path=><code key={path}><bdi>{path}</bdi></code>)}
      </div>}
      {diff.repacked && <p>{item.publisherVerified?"The files and notices match this version.":"Same files and notices in a different package folder."}</p>}
      {["files","notices"].map(key=>
        Object.entries(labels).map(([change,label])=>{
          const paths=diff[key][change].filter(path=>key!=="files" || !conflicts.has(path));
          return paths.length>0 && <div key={key+change}>
            <strong>{label} {key} ({paths.length})</strong>
            {paths.map(path=><code key={path}><bdi>{path}</bdi></code>)}
          </div>;
        }))}
      <div className={css.compare}>
        {[[saved?"Saved":"Installed",diff.current,diff.instructions,diff.previousActions,diff.incomingActions],
          ["Incoming",diff.incoming,item.instructions,diff.incomingActions,diff.previousActions]]
          .map(([label,version,text,actions,other])=><div key={label}>
            <details className={css.version}>
              <summary><strong>{label}</strong> · <bdi>{version.slice(7,19)}</bdi></summary>
              <code dir="ltr">{version}</code>
            </details>
            {diff.instructions!==undefined && <pre dir="auto">{text}</pre>}
            {diff.actionsChanged && <ChangedActions form={actions} other={other}/>}
          </div>)}
      </div>
    </section>
  </details>;
}

const packageStatus={
  installed:"Installed", staged:"Staged update", saved:"Saved version",
  "same-files":"Matches installed files", "saved-files":"Matches saved files",
  "matches-installed":"Matches installed files", "matches-staged":"Matches staged files",
  "matches-saved":"Matches saved files"
};

export function FolderChange({move}){
  return move?<p>Folder changed · <bdi dir="ltr">{move.previous}</bdi> → <bdi dir="ltr">{move.incoming}</bdi></p>:null;
}

function Contents({item,selection,compare,busy}){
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
    {item.publisherVerified && <p role="status">Original GitHub publisher verified
      {item.registered && <> · {packageStatus[item.registered]}</>}</p>}
    <FolderChange move={item.folderChange}/>
    <code dir="ltr">Archive SHA-256 · {item.digest}</code>
    <IncomingChanges item={item} compare={compare} busy={busy}/>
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

// Only hand a complete, verified archive to the browser. Do not retry
// automatically or persist the bytes, tickets or confirmation on failure.
async function downloadArchive(selections,signal){
  const single=selections.length===1;
  const response=await gatewayPost("/skill-library/imports/"+(single?"export":"export-pack"),
    single?selections[0]:{selections},true,signal);
  const expected=response.headers.get("X-Camus-Archive-SHA256");
  if(!/^[a-f0-9]{64}$/u.test(expected) || Number(response.headers.get("content-length"))>limit)throw Error();
  const file=await response.blob();
  if(signal.aborted || file.type!=="application/zip" || !file.size || file.size>limit)throw Error();
  const bytes=new Uint8Array(await crypto.subtle.digest("SHA-256",await file.arrayBuffer()));
  if(signal.aborted || Array.from(bytes,b=>b.toString(16).padStart(2,"0")).join("")!==expected)throw Error();
  const result=await gatewayPost("/skill-library/imports/confirm-export",{selections},false,signal);
  if(!result.current || signal.aborted)throw Error();
  downloadFile(file,single?selections[0].package.skillId+".skill":"camus-skills.zip");
}

function exportError(error){
  if(error.status===400)return "Check file sizes or choose fewer packages.";
  if(error.status===409)return "A package changed. Refresh Skills and review the current versions.";
  return "Export interrupted. Review the files again to retry.";
}

export function PackExport({rows,scope}){
  const packages=rows.filter(row=>row.package?.origin);
  if(packages.length<2)return null;
  return <PackReview packages={packages} scope={scope}/>;
}

function PackReview({packages,scope}){
  const [picked,choose]=useState([]),[review,show]=useState(null);
  const [busy,working]=useState(false),[error,warn]=useState("");
  const [storageError,failed]=useState(false);
  const request=useRef(null);
  const selected=packages.filter(row=>picked.includes(packageKey(row.package)));
  const keys=selected.map(row=>packageKey(row.package));
  const changed=selected.length!==picked.length;
  function reset(){
    request.current?.abort();
    request.current=null;
    working(false);show(null);warn("");
  }
  useLayoutEffect(()=>{
    try{choose(savedPack(scope));}catch{failed(true);}
    return ()=>request.current?.abort();
  },[scope]);
  useLayoutEffect(()=>{if(changed)reset();},[changed]);
  function update(keys){
    reset();choose(keys);
    try{keepPack(scope,keys);failed(false);}catch{failed(true);}
  }
  async function prepare(){
    if(request.current || changed || picked.length<2 || picked.length>8)return;
    const controller=new AbortController();
    const {signal}=controller;
    request.current=controller;
    const timeout=setTimeout(()=>controller.abort(),60000);
    working(true);warn("");
    try{
      if(!review){
        const items=[];
        for(const row of selected){
          const entry=row.package.origin;
          const item=await gatewayPost("/skill-library/imports/installed",entry,false,signal);
          signal.throwIfAborted();
          items.push({item,entry});
        }
        show(items);
      }else{
        await downloadArchive(review.map(({item,entry})=>({package:entry,review:item.exportReview})),signal);
        // Keep the live choices for another download. Only unfinished work
        // needs to reappear in the next visit to this tab.
        try{keepPack(scope,[]);failed(false);}catch{failed(true);}
      }
    }catch(e){
      if(request.current===controller){show(null);warn(exportError(e));}
    }finally{
      clearTimeout(timeout);
      if(request.current===controller){request.current=null;working(false);}
    }
  }
  return <details className={css.box} onToggle={event=>{
    if(event.target===event.currentTarget && !event.currentTarget.open)reset();
  }}>
    <summary>Export a skill pack</summary>
    <p>Choose 2–8 installed packages. The ZIP includes their files, inactive scripts and notices. Check that you can share them. Permissions stay here.</p>
    <fieldset className={css.pack} disabled={busy}>
      {packages.map(({package:pkg,name})=>{
        const key=packageKey(pkg),checked=picked.includes(key);
        return <label key={key}>
          <input type="checkbox" checked={checked} disabled={!checked && selected.length===8}
            onChange={()=>update(checked?keys.filter(k=>k!==key):[...keys,key])}/>
          <bdi>{name}</bdi> · {pkg.origin.versionRef.slice(7,19)}
        </label>;
      })}
    </fieldset>
    {changed && <p role="status">Some selections changed or are unavailable. Check your choices again.</p>}
    {storageError && <p role="status">Can’t save this selection in this tab.</p>}
    {!changed && review?.map(({entry,item})=><details key={entry.skillId}>
      <summary>Review <bdi>{entry.skillId}</bdi> · {item.files.length} files</summary>
      <Contents item={item}/>
    </details>)}
    <div className={css.row}>
      <button type="button" disabled={busy || changed || picked.length<2} onClick={prepare}>
        {busy?"Preparing…":review?"Download pack":"Review selected packages"}
      </button>
      {busy ? <button type="button" onClick={reset}>Cancel</button> :
        !!picked.length && <button type="button" onClick={()=>update([])}>Clear selection</button>}
    </div>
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

function FindPackage({busy,preview,clearError}){
  const [query,write]=useState(""), [page,show]=useState(null);
  const [directory,choose]=useState("github"), [loading,wait]=useState(false), [error,warn]=useState("");
  const request=useRef(null);
  const term=query.trim(), github=directory==="github";
  const provider=github?"GitHub":directory==="both"?"GitHub and skills.sh":"skills.sh";
  const valid=term.length>=2 || (github && !term);
  function cancel(){
    request.current?.abort();request.current=null;wait(false);
  }
  function reset(){
    cancel();show(null);warn("");clearError();
  }
  useLayoutEffect(()=>()=>request.current?.abort(),[]);
  useLayoutEffect(()=>{if(busy)cancel();},[busy]);
  async function search(){
    if(!valid || busy || request.current)return;
    reset();
    const controller=new AbortController();
    request.current=controller;wait(true);
    try{
      const data=await gatewayPost("/skill-library/imports/search",github?{query:term}:{query:term,directory},
        false,controller.signal);
      if(!controller.signal.aborted)show(data);
    }catch(e){
      if(!controller.signal.aborted)warn(e.status?e.message:"Search unavailable. Try again or open a local package.");
    }finally{
      if(request.current===controller){request.current=null;wait(false);}
    }
  }
  return <details onToggle={event=>{if(!event.currentTarget.open)cancel();}}>
    <summary>Find skills online</summary>
    <p>Search sends your terms to {provider}. Previews check the files on GitHub.</p>
    <div className={css.find}>
      <input type="search" aria-label="Skill search" value={query} maxLength={96}
        autoComplete="off" disabled={busy} placeholder={github?"Topic or keyword":"At least two characters"}
        onChange={e=>{reset();write(e.target.value);}}
        onKeyDown={e=>{if(e.key==="Enter"&&!e.nativeEvent.isComposing){e.preventDefault();search();}}}/>
      <select aria-label="Search source" value={directory} disabled={busy}
        onChange={e=>{reset();choose(e.target.value);}}>
        <option value="github">GitHub</option>
        <option value="skills.sh">skills.sh</option>
        <option value="both">Both</option>
      </select>
      {loading?<button type="button" onClick={cancel}>Cancel</button>:
        <button type="button" disabled={busy || !valid} onClick={search}>{github && !term?"Browse":"Search"}</button>}
    </div>
    {error && <p role="alert">{error}</p>}
    {page && <>
      <p role="status">{page.unavailable?.length?
        (page.unavailable[0]==="github"?"GitHub":"skills.sh")+" search unavailable. ":
        page.partial?"Some results were unavailable. ":""}
        {page.results.length?"Choose a result to review.":page.partial?"Try again or open a local package.":
          "No matches. Try another term or paste a link."}</p>
      <div className={css.results}>
        {page.results.map(({repo,source,identity,description,skills,installed,staged,publisherChanged})=>
          <div className={css.result} key={repo} role="group" aria-label={repo}>
            {source?<button type="button" disabled={busy} onClick={()=>preview(()=>({source,identity}))}>
              <strong dir="ltr">{repo}</strong>
              {publisherChanged?<span>Publisher or repository changed</span>:!!installed &&
                <span>{installed} installed{staged>0 && " · "+staged+" staged"}</span>}
              {description && <span dir="auto">{description}</span>}
            </button>:<strong dir="ltr">{repo}</strong>}
            {skills?.map(skill=><button type="button" key={skill.name}
              disabled={busy} aria-label={"Review "+skill.name+" from "+repo}
              onClick={()=>preview(()=>identity?{source:skill.source,identity}:{source:skill.source})}>
              <bdi>{skill.name}</bdi>
            </button>)}
          </div>)}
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
      <span role="status">{left.length ? left.length+" remaining" : "All entries match"} · {completed} in Skills</span>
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
          {registered && <span>{packageStatus[registered]}</span>}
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
  const compare=against=>perform(async()=>{
    set([]);check(false);
    try{
      select(await post("details",{token:bundle.token,selected:item.selected,review:item.review,against}));
    }catch(error){
      clear();show(null);
      throw error;
    }
  });
  async function inspect(ticket){
    const previous=previousSelection(saved,ticket);
    show(ticket);
    const finished=ticket.labels?.some(row=>row.path===previous && row.registered);
    const selected=finished ? null : previous || (!ticket.continued && ticket.paths.length===1 ? ticket.paths[0] : null);
    await choose(ticket,selected);
  }
  const [pending,track]=useState(null);
  useLayoutEffect(()=>()=>pending?.abort(),[pending]);
  const preview=body=>perform(async()=>{
    clear();show(null);
    const controller=new AbortController();
    try{
      const data=await body();
      if(data.source || data.pin || data.update)track(controller);
      const ticket=await gatewayPost("/skill-library/imports/preview",data,false,controller.signal);
      if(controller.signal.aborted)return;
      track(null);
      await inspect(ticket);
    }catch(error){
      if(error.name==="AbortError" && controller.signal.aborted)return;
      if(installed && (!error.status || error.status===502 || error.status===429)){
        warn("Update source unavailable. You can still review the installed files.");
        return;
      }
      throw error;
    }finally{track(null);}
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
      const reason=error.status===409 && !error.message.startsWith("Publisher or repository changed") ?
        "This review is out of date." :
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
  const transfer=useRef(null);
  useLayoutEffect(()=>()=>{transfer.current?.abort();transfer.current=null;},[]);
  const exportPackage=()=>perform(async()=>{
    const controller=new AbortController();
    transfer.current=controller;
    const timeout=setTimeout(()=>controller.abort(),60000);
    try{
      await downloadArchive([{package:installed,review:item.exportReview}],controller.signal);
    }catch(error){
      if(transfer.current===controller){clear();warn(exportError(error));}
    }finally{clearTimeout(timeout);transfer.current=null;}
  });
  const reopen=()=>perform(async()=>{
    clear();show(null);
    select(await post("installed",installed));
  });
  return <details ref={panel} className={css.box} onToggle={event=>{
    if(event.currentTarget!==event.target)return;
    if(!event.currentTarget.open && transfer.current){
      transfer.current.abort();transfer.current=null;clear();
    }
    onOpen?.(event.currentTarget.open);
  }}>
    <summary>{installed?"Package contents and origin":"Install a skill package"}</summary>
    {error && !bundle && !item && <p role="alert">{error}</p>}
    {pending && <button type="button" onClick={()=>pending.abort()}>Cancel preview</button>}
    {saved && !bundle && <div className={css.row}>
      <button disabled={busy} onClick={resume}>Resume import</button>
      <button disabled={busy} onClick={()=>{remember(null);warn("");}}>Forget import</button>
    </div>}
    {storageError && <p role="status">Can’t update import recovery in this tab.</p>}
    {installed ? <div className={css.row}>
      <button disabled={busy} onClick={reopen}>Review installed files</button>
      {installed.remote && <button disabled={busy} onClick={()=>preview(()=>({update:installed}))}>Check GitHub for updates</button>}
    </div> : <>
      <div hidden={!!bundle}>
      {!bundle && <TrustedVersions busy={busy} perform={perform} preview={preview}/>}
      <FindPackage busy={busy} preview={preview} clearError={()=>warn("")}/>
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
    {item && <Contents key={item.digest+item.name} item={item} selection={installed} compare={compare} busy={busy}/>}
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
