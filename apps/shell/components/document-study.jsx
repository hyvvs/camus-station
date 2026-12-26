"use client";
import {useCallback, useEffect, useRef, useState} from "react";
import {Personalization} from "./learner-settings.jsx";
import {gatewayPost} from "../lib/gateway.mjs";
import {printCitations} from "../lib/print-citations.mjs";
import PassageTurn, {PassageBinding} from "./passage-turn.jsx";
import {ChevronRight, FileSearch, Upload, ArrowLeft, Search} from "lucide-react";
import {connectedSession, knowledgeBases, knowledgeFiles, collectionRequest, sourceCollections, sourceMatches, documentSession, evidenceOptions, listDocuments, supportedDocuments, uploadDocument, readingDocuments, books, notebooks, lessons, evidenceHref, cueTime, cueDescription, unitName, searchTogether, verifyPair} from "../lib/document-study.mjs";

export default function DocumentStudy({study,citationKey}) {
  if (citationKey) return <div className="document-study"><SavedCitation key={citationKey}
    workspace={study.workspace} recipient={study.recipient} citationKey={citationKey}/></div>;
  // A workspace switch must also drop in-flight pickers and titles.
  return <WorkspaceStudy study={study} key={study.workspace}/>;
}

function locationText(page, unit=unitName(page)) {
  const cue=cueDescription(page.location);
  const fields=[titleCase(unit)+" "+page.page];
  if (!cue && page.label && page.label!==String(page.page)) fields.push(page.label);
  if (page.heading && page.heading!==page.label && (!cue || page.heading!==cueTime(page.location))) fields.push(page.heading);
  return fields.join(" · ");
}

function Cue({page}) {
  const label=cueDescription(page.location);
  return label ? <small>{label}</small> : null;
}

const interpretation={supports:"The passages appear to agree",contrasts:"The passages may disagree",
  qualifies:"One passage may qualify the other",uncertain:"The relationship is unclear"};

const citationPath="/study-context/materials/citation";

function SourceReference({workspace}) {
  const [value,setValue]=useState("");
  const [key,setKey]=useState("");
  const [invalid,warn]=useState(false);
  return <details className="pdf-work" onToggle={event=>{if (!event.currentTarget.open) {setKey("");setValue("");warn(false);}}}>
    <summary>Open a Camus reference</summary>
    <form className="pdf-line" onSubmit={event=>{
      event.preventDefault();
      // A pasted export line can contain both the reference and the
      // edition fingerprint. The latter is never a Chat reference.
      const codes=value.replace(/\bEdition\s+[a-f0-9]{64}\b/ig,"");
      const matches=[...codes.matchAll(/\b(?:[a-f0-9]{24}|[a-f0-9]{64})\b/ig)];
      warn(matches.length!==1);
      if (matches.length===1) setKey(matches[0][0].toLowerCase());
    }}>
      <label className="study-search"><FileSearch size={16}/><input aria-label="Camus reference" required
        placeholder="Reference code or exported Chat link" maxLength={512} value={value}
        onChange={event=>{setKey("");warn(false);setValue(event.target.value);}}/></label>
      <button>Check source</button>
    </form>
    {invalid && <small role="alert">Paste one Camus reference or View source link.</small>}
    {key && <SavedCitation key={key} reference={key} workspace={workspace}/>}
  </details>;
}

function PrintSources({target,lesson=false,onExpired}) {
  const [busy,wait]=useState(false);
  const [error,warn]=useState("");
  const request=useRef(null);
  useEffect(()=>()=>request.current?.abort(),[]);
  async function print() {
    if(request.current) return;
    const controller=request.current=new AbortController();
    wait(true);warn("");
    try {
      const data=await gatewayPost(citationPath+"/print",{target},false,controller.signal);
      if(controller.signal.aborted || document.hidden) return;
      try { printCitations(data); }
      catch { warn("Printing is unavailable here. Try Export citation."); }
    } catch {
      if(!controller.signal.aborted) onExpired();
    } finally {
      if(!controller.signal.aborted) {request.current=null;wait(false);}
    }
  }
  return <>
    <button type="button" disabled={busy} onClick={print} title="Print or save as PDF">
      {busy?"Checking sources…":lesson?"Print lesson sources":"Print / PDF"}
    </button>
    {error && <small role="alert">{error}</small>}
  </>;
}

function CitationCopies({target,workspace,original,expired}) {
  const [list,setList]=useState(null);
  const [note,choose]=useState("");
  const [saved,record]=useState(null);
  const [busy,wait]=useState(false);
  const pending=useRef(null);
  useEffect(()=>()=>pending.current?.abort(),[]);
  async function deliver(action) {
    if (busy) return;
    const controller=new AbortController();
    pending.current=controller;
    wait(true);
    try {
      const body=action==="export"?{target}:action==="note"?{workspace,notebook:note,target}:{workspace};
      const response=await gatewayPost(citationPath+"/"+action,body,false,controller.signal);
      if (controller.signal.aborted) return;
      if (action==="notebooks") setList(response.notebooks.filter(row=>
        !(original.reference.kind==="notebook" && original.workspace.id===workspace && original.reference.id===row.id)));
      else if (action==="note") record(response);
      else {
        const url=URL.createObjectURL(new Blob([response.text],{type:"text/plain;charset=utf-8"}));
        const anchor=document.createElement("a");
        anchor.href=url;
        anchor.download="camus-"+response.reference+".txt";
        anchor.click();
        setTimeout(()=>URL.revokeObjectURL(url),30000);
      }
    } catch {
      if (!controller.signal.aborted) expired(action==="note");
    } finally {if (!controller.signal.aborted) wait(false);}
  }
  return <div className="pdf-work">
    <div className="pdf-line">
      <button type="button" disabled={busy} onClick={()=>deliver("export")}>Export citation</button>
      <PrintSources target={target} onExpired={()=>expired(false)}/>
      {list===null && <button type="button" disabled={busy} onClick={()=>deliver("notebooks")}>Save to notebook</button>}
      {list && !saved && (list.length?<><select disabled={busy} aria-label="Destination notebook" value={note}
        onChange={event=>choose(event.target.value)}>
        <option value="">Choose notebook</option>
        {list.map(row=><option value={row.id} key={row.id}>{row.name}</option>)}
      </select>
      <button type="button" disabled={busy || !note} onClick={()=>deliver("note")}>Save passage</button></>:
        <small>Save to a different notebook to keep the original edition. Create one in this workspace first.</small>)}
      {saved && <a className="study-toggle" href={"/notebooks/"+encodeURIComponent(note)+"?dt_workspace="+
        encodeURIComponent(workspace)+"&record="+encodeURIComponent(saved.record)}>Open saved note</a>}
    </div>
    <small>Copies keep the quoted text if access ends. The reference checks the original each time.</small>
  </div>;
}

function NearbyText({item,nearby}) {
  const {page,text,clippedStart,clippedEnd,kind}=nearby;
  const href=evidenceHref(item,page);
  return <section aria-label="Surrounding text" style={{display:"grid",gap:6,minWidth:0}}>
    <div className="pdf-line">
      <strong>{locationText(page)}</strong>
      <small>{kind==="heading"?"Referenced section":kind==="previous"?"Before this passage":"After this passage"}</small>
      {href && <a className="study-toggle" href={href} target="_blank" rel="noopener noreferrer"
        download={item.base && item.type!=="PDF" ? true : undefined}>Open in original</a>}
    </div>
    <div className="pdf-page" tabIndex={0} ref={node=>{if(node && clippedStart)node.scrollTop=node.scrollHeight;}}>
      {clippedStart?"… ":""}{text}{clippedEnd?" …":""}
    </div>
  </section>;
}

function SavedCitation({recipient, citationKey, reference, workspace}) {
  const [reading,setReading]=useState(null);
  const readingFocus=useRef(null);
  const [index,select]=useState(null);
  const code=reference || (typeof index==="string"?index:null);
  const target=JSON.stringify(code?{reference:code}:{recipient,...(citationKey?{key:citationKey}:index===null?{}:{index})});
  const [attempt,retry]=useState(0);
  const [lesson,setLesson]=useState(null);
  const [preview,setPreview]=useState(null);
  const quote=useRef(null);
  useEffect(()=>{
    // A reference can open below an existing lesson preview. Show the
    // requested passage without moving focus or following a late response
    // once the learner has moved to another control.
    const details=quote.current?.closest("details");
    if (reference && preview && details?.open &&
        (document.activeElement===document.body || details.contains(document.activeElement))) {
      quote.current.scrollIntoView({block:"center",behavior:"instant"});
    }
  },[reference,preview]);
  const [error,warn]=useState("");
  useEffect(()=>{
    const controller=new AbortController();
    const {signal}=controller;
    function hide() {
      if (!document.hidden) return;
      controller.abort();
      setPreview(null);setLesson(null);
      warn("Recheck this citation to see the original again.");
    }
    document.addEventListener("visibilitychange",hide);
    if (document.hidden) hide();
    else gatewayPost(citationPath+(reading?"/context":""),
      reading?{target:JSON.parse(target),...reading}:JSON.parse(target),false,signal)
      .then(result=>{
        if (signal.aborted) return;
        if (result.passages) setLesson(result);
        else {
          if (result.lesson && !reference) setLesson(result.lesson);
          setPreview(result);
        }
      })
      .catch(()=>{
        if (!signal.aborted) {
          setLesson(null);
          warn("This citation couldn’t be verified. Check access to the saved work and its original edition.");
        }
      });
    return ()=>{controller.abort();document.removeEventListener("visibilitychange",hide);};
  },[target,reference,attempt,reading]);
  useEffect(()=>{
    if (preview && reading) readingFocus.current?.focus();
  },[preview,reading]);

  function check(next,context=null) {
    setPreview(null);warn("");setReading(context);select(next);retry(n=>n+1);
  }
  function follow(page) {
    check(index,{page,edition:preview.edition});
  }
  const link=preview && evidenceHref(preview.item,preview.page);
  const page=preview?.page;
  const edited=lesson && (lesson.changed || lesson.passages.some(state=>state!=="unchanged") || lesson.quiz!=="unchanged");
  return <section className="pdf-work" aria-label="Saved evidence">
    {lesson && <>
      <strong>Lesson sources</strong>
      {edited && <small role="status">This lesson has changed. These sources document the original passages and quiz only.</small>}
      {lesson.relation && <small>{interpretation[lesson.relation]} · Model interpretation of the original excerpts</small>}
      <div className="pdf-line">{lesson.passages.map((state,i)=>
        <button key={i} type="button" aria-pressed={i===index} onClick={()=>check(i)}>
          {i===index && <span aria-hidden="true" style={{color:"var(--desktop-accent)"}}>●</span>}
          Passage {i+1}{state==="unchanged"?"":" · "+state}<ChevronRight size={14}/>
        </button>)}
        <small>Quiz · {lesson.quiz}</small>
        {index===null && !reference && lesson.passages.includes("unchanged") &&
          <PrintSources lesson target={{recipient}} onExpired={()=>{
            setLesson(null);warn("Couldn’t verify these passages. Check access to the lesson and its sources.");
          }}/>}
      </div>
      {lesson.discussions?.length>0 && <div className="pdf-line">
        <small>Discussion sources</small>
        {lesson.discussions.map(row=><button type="button" key={row.code}
          aria-pressed={row.code===index} title={"Camus ref "+row.code} onClick={()=>check(row.code)}>
          Unit {row.unit} · {row.code.slice(-6)}<ChevronRight size={14}/>
        </button>)}
      </div>}
    </>}
    {error ? <div className="pdf-line"><span role="alert">{error}</span>
      {index!==null && <button onClick={()=>check(null)} type="button"><ArrowLeft size={14}/>Lesson sources</button>}
      <button onClick={()=>check(index)} type="button">Recheck citation</button></div> :
      preview ? <div aria-live="polite" style={{display:"grid",gap:6,minWidth:0}}>
        {preview.discussion && <strong>Discussion source{preview.changed?" · Lesson changed":""}</strong>}
        {reference && preview.lesson && <small>Original lesson evidence · Later edits are separate.</small>}
        {preview.item.name && <strong>{preview.item.name}</strong>}
        {(preview.reading?.length || preview.expandable || reading) ? <div className="pdf-line">
          {reading && <button type="button" ref={readingFocus} onClick={()=>check(index)}>
            <ArrowLeft size={14}/>Return to citation</button>}
          {!reading && preview.expandable && <button type="button" onClick={()=>follow(page.page)}>Read more context</button>}
          {preview.reading?.map(route=><button type="button" key={route.page}
            aria-pressed={reading?.page===route.page} onClick={()=>follow(route.page)}>
            {route.kind==="heading"?"See "+route.label:
              (route.kind==="previous"?"Previous ":"Next ")+unitName(page)}
          </button>)}
        </div> : null}
        {preview.nearby?.kind==="previous" && <NearbyText item={preview.item} nearby={preview.nearby}/>}
        {preview.nearby && <small>Cited passage</small>}
        <div className="pdf-line">
          <strong>{locationText(page)}</strong>
          <Cue page={page}/>
          <small>Character {preview.start+1} · Edition {preview.edition.slice(0,12)}{page.method==="ocr"?" · OCR text, check the scan":""}</small>
        </div>
        <div className="pdf-page" tabIndex={0} ref={quote}>
          {preview.before}<mark ref={node=>{if(node)node.parentNode.scrollTop=Math.max(0,node.offsetTop-56);}}>{preview.excerpt}</mark>{preview.after}
        </div>
        {typeof index==="number" && <small>Original passage {index+1} · Recall question {index+1}</small>}
        {link && <a className="study-toggle" href={link} target="_blank" rel="noopener noreferrer"
          download={preview.item.base && preview.item.type!=="PDF" ? true : undefined}>
          {page.location?.pageId?"Open in Books":page.location?.recordId?"Open saved note":
            page.location?.sceneId?"Open lesson":link.includes("#t=")?"Play from "+cueTime(page.location):
            preview.item.base && preview.item.type!=="PDF"?"Download original":"Open original"}
        </a>}
        {preview.nearby && preview.nearby.kind!=="previous" &&
          <NearbyText item={preview.item} nearby={preview.nearby}/>}
        {preview.nearby && <small>Only the highlighted passage is included in the citation.</small>}
        <CitationCopies key={target} target={JSON.parse(target)} original={preview.item.pointer} workspace={workspace} expired={saving=>{
          setPreview(null);setLesson(null);
          warn(saving?"Couldn’t confirm the save. Check the notebook before trying again.":"Check the original and your workspace access.");
        }}/>
      </div> : (!lesson || index!==null) && <small role="status">Checking the original…</small>}
  </section>;
}

function ChatCollection({study,entries,update,close}) {
  const [outside,allow]=useState(study.binding?.mode==="allow-outside");
  const [remember,save]=useState(!!study.binding?.remembered);
  const [busy,wait]=useState(false);
  const [review,confirm]=useState(null);
  const [error,warn]=useState("");
  const request=useRef(null);
  const heading=useRef(null);
  useEffect(()=>{
    heading.current?.focus({preventScroll:true});
    heading.current?.scrollIntoView({block:"nearest"});
    return ()=>request.current?.abort();
  },[]);
  async function submit() {
    if(request.current) return;
    const controller=request.current=new AbortController();
    wait(true);warn("");
    try {
      const result=await collectionRequest(study,entries,remember,outside,review?.scope,controller.signal);
      if(controller.signal.aborted) return;
      if(!review) confirm(result);
      else {
        window.dispatchEvent(new Event("camus:passage-changed"));
        close();
      }
    } catch(e) {
      if(!controller.signal.aborted){confirm(null);warn(e.message||"Check each source and review again.");}
    } finally {request.current=null;wait(false);}
  }
  return <section className="passage-turn" aria-label="Chat collection">
    <strong ref={heading} tabIndex={-1}>Sources for this chat · {entries.length} of 8</strong>
    {entries.map((item,i)=><div className="pdf-line" key={item.sourceId}>
      <span>{i+1}. {item.name} <small>Units {item.first}–{item.last} · {item.sha256.slice(0,12)}</small></span>
      {!review && <>
        {i>0 && <button type="button" disabled={busy} aria-label={"Move up "+item.name}
          onClick={()=>{const next=entries.slice();next.splice(i-1,0,...next.splice(i,1));update(next);}}>Move up</button>}
        <button type="button" disabled={busy} aria-label={"Remove "+item.name}
          onClick={()=>entries.length===1?close():update(entries.filter((_,n)=>n!==i))}>Remove</button>
      </>}
    </div>)}
    {!review && <small>Open a source below to add it or update its range. Your current chat stays unchanged until you confirm.</small>}
    <label><input type="checkbox" checked={outside} disabled={busy||!!review}
      onChange={event=>allow(event.target.checked)}/>Allow separate outside explanations</label>
    <label><input type="checkbox" checked={remember} disabled={busy||!!review}
      onChange={event=>save(event.target.checked)}/>Remember this collection after restart</label>
    {review && <small>{review.provider} · {review.model} · {review.replacing?"Replaces the current selection. ":""}
      Each question searches the selected ranges here. Only your question and up to 8 matching excerpts per source (16 total) go to the model.
      Charges may apply. History, tools and Memory stay out.</small>}
    {error && <span role="alert">{error}</span>}
    <div className="pdf-line">
      <button type="button" disabled={busy} onClick={submit}>
        {busy?"Checking…":review?"Use collection":"Review collection"}</button>
      <button type="button" disabled={busy} onClick={()=>review?confirm(null):close()}>{review?"Edit":"Cancel"}</button>
    </div>
  </section>;
}

function WorkspaceStudy({study}) {
  const [pending,setPending]=useState(null);
  const collection=study.binding?.collection;
  const chat=study.recipient?.reference.engine==="tutor";
  const entries=pending||collection||[];
  function add(scope) {
    const row={...scope.run.identity,name:scope.item.name,pointer:scope.item.pointer,...scope.range,sha256:scope.sha256};
    setPending(entries.some(entry=>entry.sourceId===row.sourceId)?
      entries.map(entry=>entry.sourceId===row.sourceId?row:entry):[...entries,row]);
    choose(null);
  }
  const [open,setOpen] = useState(false);
  const [item,choose] = useState(null);
  const contents = item ?
    <StudySearch key={study.workspace} study={study} item={item} back={()=>choose(null)} add={chat?add:null} entries={entries}/> :
    <Sources study={study} scope={study.workspace} choose={choose}/>;
  if (study.recipient) return <div className="document-study">
    {!item && !pending && <Personalization key={JSON.stringify(study.recipient)} recipient={study.recipient}/>}
    {!item && study.binding?.hasSources && <SavedCitation workspace={study.workspace} recipient={study.recipient}/>}
    {!pending && (study.binding?.drafts?.length || study.binding?.bound || study.binding?.unknown) ?
      <div className="pdf-work"><PassageBinding recipient={study.recipient} binding={study.binding}
        edit={()=>{choose(null);setPending(collection);}}/></div> : null}
    {pending && !item && <div className="pdf-work"><ChatCollection study={study} entries={pending}
      update={setPending} close={()=>setPending(null)}/></div>}
    {pending && item && <small>Editing {pending.length} sources · Return to Sources to review or cancel.</small>}
    {!item && !pending && !study.binding?.hasSources && !study.binding?.drafts?.length && !study.binding?.bound && <p>Find a passage to {study.recipient.reference.engine==="tutor" ?
      "answer a question, or collect sources for this chat" : "create a recall exercise or new lesson"}. Review it before sending.</p>}
    {contents}
  </div>;
  return <details className="document-study" onToggle={event=>setOpen(event.currentTarget.open)}>
    <summary><FileSearch size={16}/>Search & compare<ChevronRight size={14}/></summary>
    {open && contents}
  </details>;
}

function ConnectedSource({study, row, close}) {
  const request = useRef(null);
  const [info, setInfo] = useState(null);
  const [busy, setBusy] = useState(false);
  const [query, find] = useState("");
  const [results, show] = useState(null);
  const [hit, select] = useState(null);
  const [question, ask] = useState("");
  const [engine,setEngine] = useState("tutor");
  const [review, confirm] = useState(null);
  const [answer, respond] = useState(null);
  const [error, warn] = useState("");
  const {client,workspace} = study;

  useEffect(()=>{
    const controller = new AbortController();
    const {signal} = controller;
    let run, timer;
    function stop() {
      clearTimeout(timer);
      controller.abort();
      request.current=null;
      if (run) {void run("close").catch(()=>{});run=null;}
    }
    function failed() {
      if (signal.aborted) return;
      stop();
      setBusy(false);show(null);select(null);confirm(null);respond(null);find("");ask("");setInfo(null);
      warn("This lookup ended. Reopen the source to check its connection and permissions.");
    }
    async function check() {
      try {
        await run("check",{},signal);
        if (!signal.aborted) timer=setTimeout(check,10000);
      } catch { failed(); }
    }
    async function start() {
      const session=await connectedSession(client,workspace,row.pointer,signal);
      if (signal.aborted) return;
      setInfo(session.info);
      if (!session.info.available) return;
      run=session.run;
      request.current=async(action,options,done)=>{
        setBusy(true);
        try {
          const data=await run(action,options,signal);
          if (!signal.aborted) {setBusy(false);done(data);}
        } catch { failed(); }
      };
      timer=setTimeout(check,10000);
    }
    start().catch(failed);
    return stop;
  },[workspace,client,row]);

  function reset() {confirm(null);respond(null);}
  function clear() {reset();show(null);select(null);ask("");}
  if (error) return <small role="alert">{error}</small>;
  if (!info) return <small role="status">Checking connection…</small>;
  if (!info.available) return <small>{info.agent?"Use this agent in Chat. Agent tools require separate permission.":"No supported local originals here. Check this source in Knowledge."}</small>;
  const options={query,question,engine,hit:hit?.id};
  return <section className="pdf-work" aria-label="Connected source" aria-busy={busy}>
    <small>Look up passages in place · Five minutes of access. {info.local?"No local index is created.":"Search can use this connection’s remote services and models."}</small>
    <form className="pdf-line" onSubmit={event=>{
      event.preventDefault();
      if (!busy && query.trim()) {clear();request.current("search",{query},show);}
    }}>
      <label className="study-search"><Search size={16}/><input aria-label="Search connected source"
        placeholder="Search this source" maxLength={500} disabled={busy} value={query} onChange={event=>{clear();find(event.target.value);}}/></label>
      <button disabled={busy || !query.trim()}>Search</button>
      <button type="button" onClick={close}>End access</button>
    </form>
    {busy && <small role="status">Checking the source…</small>}
    {results && !results.hits.length && <small role="status">{results.referencesOnly?"Only references were returned. No passage could be verified.":"No matching passages."}</small>}
    {results && <div className="pdf-list">{results.hits.map((row,i)=>
      <button key={row.id} disabled={busy} aria-pressed={hit?.id===row.id} onClick={()=>{reset();select(row);}}>
        <span>{row.title || "Passage "+(i+1)}<small>{row.text.slice(0,120)}</small></span><ChevronRight size={14}/>
      </button>)}</div>}
    {hit && <>
      <div className="pdf-page" tabIndex={0}>{hit.text}</div>
      <div className="pdf-line">
        <select disabled={busy} aria-label="Study method" value={engine} onChange={event=>{reset();setEngine(event.target.value);}}>
          <option value="tutor">Chat · Find evidence</option>
          <option value="classroom">Classroom · Practice</option>
        </select>
        <label className="study-search"><input aria-label="Question for this passage" placeholder="Ask about this passage" maxLength={1000}
          value={question} disabled={busy} onChange={event=>{reset();ask(event.target.value);}}/></label>
        {!review && <button disabled={busy || !question.trim()} onClick={()=>{reset();request.current("review",options,confirm);}}>Review</button>}
      </div>
      {review && <div className="pdf-line">
        <small>Send this passage and question once to {review.provider} · {review.model}. Search runs again before and after to verify the passage. No saved lesson or chat.</small>
        <button disabled={busy} onClick={()=>request.current("generate",{...options,ticket:review.ticket},data=>{confirm(null);respond(data);})}>Send once</button>
      </div>}
      {answer && <div aria-live="polite">{answer.unsupported?"No supporting passage found.":answer.gap?
        <>{answer.excerpt.replace(answer.gap,"▢")}<details><summary>Reveal answer</summary>{answer.gap}</details></>:answer.excerpt}</div>}
    </>}
  </section>;
}

function Sources({scope,choose,exclude,study}) {
  const [rows,setRows] = useState([]);
  const [filter,filterBy] = useState("");
  const [group,groupBy] = useState("");
  const [base,openBase] = useState(null);
  const [members,setMembers] = useState([]);
  const groups = new Map();
  for (const row of rows) {
    if (row.key!==exclude) for (const entry of row.collections||[]) groups.set(entry.key,entry);
  }
  const matches = sourceMatches(base?members:rows,filter,base?"":group,exclude);
  const [message,setMessage] = useState("Loading sources…");
  const [more,setMore] = useState(null);
  const [busy,setBusy] = useState(false);
  const picker = useRef(null);
  const active = useRef(0), uploading = useRef(false);

  useEffect(()=>{
    function refresh() {
      if (uploading.current) return;
      openBase(null);setMembers([]);setRows([]);setMore(null);setBusy(false);setMessage("Loading sources…");
      if (document.hidden) {++active.current; return;}
      const id = ++active.current;
      const formats=supportedDocuments(scope).catch(()=>[]);
      Promise.allSettled([listDocuments(scope,false,formats),listDocuments(scope,true,formats),readingDocuments(scope),
        books(scope),notebooks(scope),lessons(),knowledgeBases(scope)]).then(async results=>{
        if (id!==active.current) return;
        const items = results.flatMap(result=>result.value?.rows||[]);
        const failed=results.some(result=>result.status==="rejected");
        setRows(items);
        setMessage(failed ? "Some sources couldn’t load. Close and reopen to retry." :
          items.length ? "" : "Add a book or document to start.");
        try {
          const organized=await sourceCollections(items,scope);
          if (id!==active.current) return;
          setRows(organized.rows);
          groupBy(key=>organized.rows.some(row=>row.key!==exclude &&
            row.collections?.some(entry=>entry.key===key)) ? key : "");
          if (!failed && organized.partial) setMessage("Some collection names couldn’t load. Reopen to retry.");
        } catch {
          if (id===active.current) {groupBy("");setMessage("Collection names unavailable. Reopen to retry.");}
        }
        if (id===active.current) setMore(results[0].value?.next);
      });
    }
    refresh();
    document.addEventListener("visibilitychange",refresh);
    return ()=>{++active.current;document.removeEventListener("visibilitychange",refresh);};
  },[scope,exclude]);

  async function browse(row) {
    const id=++active.current;
    filterBy("");groupBy("");setMembers([]);openBase(row);setMessage("");setBusy(!!row);
    if (!row) return;
    try {
      const files=await knowledgeFiles(scope,row,supportedDocuments(scope).catch(()=>[]));
      if (id!==active.current) return;
      setMembers(files);
      if (!files.length && !study) setMessage("Choose an indexed original to compare passages.");
    } catch {
      if (id===active.current) setMessage("Couldn’t open this collection. Check access in Knowledge.");
    } finally {if (id===active.current) setBusy(false);}
  }

  async function load(file) {
    const id = ++active.current;
    uploading.current=!!file;
    setBusy(true);
    setMessage(file ? "Saving in your library…" : "Loading sources…");
    try {
      if (file) {
        const created = await uploadDocument(file,scope);
        if (created.key===exclude) throw new Error("Choose a different source to compare.");
        if (id===active.current) choose(created);
      } else {
        const result = await listDocuments(scope,false,supportedDocuments(scope).catch(()=>[]),more);
        if (id!==active.current) return;
        setRows(old=>[...old,...result.rows]);
        setMore(result.next);
        setMessage("");
      }
    } catch (e) {
      if (id===active.current) setMessage(e.message);
    } finally {uploading.current=false;if (id===active.current) setBusy(false);}
  }

  return <div className="pdf-work">
    {base ? <div className="pdf-line">
      <button onClick={()=>browse(null)}><ArrowLeft size={15}/>All sources</button>
      <strong>{base.name}</strong><small>{busy?"Loading…":"Knowledge"}</small>
    </div> : <div className="pdf-line"><span>Choose a source. Your chat selections stay unchanged.</span>
      <input hidden ref={picker} type="file" aria-label="Choose a document"
        onChange={event=>{const file=event.target.files?.[0];event.target.value="";if(file)void load(file);}}/>
      <button disabled={busy} onClick={()=>picker.current.click()}><Upload size={15}/>Add document</button>
    </div>}
    {message && <small role="status">{message}</small>}
    {!base && study && <SourceReference workspace={scope}/>}
    {base && study && !busy && !message && !members.length &&
      <ConnectedSource study={study} row={base} close={()=>browse(null)}/>}
    {((base?members:rows).length>0 || (!base && more!=null)) && <div className="pdf-line source-filters">
      <label className="study-search"><Search size={16}/><input aria-label="Filter sources" type="search"
        placeholder="Title or collection" value={filter} onChange={event=>filterBy(event.target.value)}/></label>
      {!base && groups.size>0 && <select aria-label="Collection" value={group} onChange={event=>groupBy(event.target.value)}>
        <option value="">All collections</option>
        {[...groups.values()].sort((a,b)=>a.name.localeCompare(b.name)).map(entry=>
          <option value={entry.key} key={entry.key}>{entry.label||entry.name} · {entry.kind}</option>)}
      </select>}
    </div>}
    {!busy && rows.length>0 && !matches.length && (filter || group) && <small role="status">
      {!base && more!=null?"No matches in loaded sources. Load more or change the filter.":"No matching sources."}
    </small>}
    <div className="pdf-list">{matches.map(row=>
      <button key={row.key} disabled={busy || !!row.unavailable} onClick={()=>row.baseId?browse(row):choose(row)}>
        <span>{row.name}{row.unavailable && <small>{row.unavailable}</small>}{row.collections?.length>0 && <small>{row.collections.map(entry=>entry.label||entry.name).join(" · ")}</small>}</span><small>{row.baseId?<>Knowledge <ChevronRight size={14}/></>:row.base?"Document":row.recording?"Transcript":row.captions?"Captions":row.markers?"Chapter markers":["book","notebook","lesson"].includes(row.type)?titleCase(row.type):row.pointer.reference.kind==="reading-material"?"Reading":row.pointer.workspace?"Library":"Classroom"}</small>
      </button>)}</div>
    {!base && more!=null && <button disabled={busy} onClick={()=>load(null)}>Load more</button>}
  </div>;
}

const titleCase = word => word[0].toUpperCase()+word.slice(1);

function StudySearch({study,item,back,entries,add}) {
  const [partner,pair] = useState(null);
  const [picking,pick] = useState(false);
  const [scopes,update] = useState([]);
  const [query,change] = useState("");
  const [results,show] = useState(null);
  const [chosen,select] = useState([]);
  const [proofs,compare] = useState(null);
  const [page,read] = useState(null);
  const [error,warn] = useState("");
  const [looking,searching] = useState(false);
  const [semantic,toggle] = useState(false);
  const sequence = useRef(0);
  const proofHeading=useRef(null);
  useEffect(()=>{
    if (proofs || page) {
      proofHeading.current?.focus({preventScroll:true});
      proofHeading.current?.scrollIntoView({block:"start",behavior:"instant"});
    }
  },[proofs,page]);
  const items = partner?[item,partner]:[item];
  const clear = useCallback(()=>{
    sequence.current++;
    read(null);show(null);compare(null);select([]);searching(false);warn("");
  },[]);
  const report = useCallback((index,value)=>{
    update(prev=>{const next=prev.slice();next[index]=value;return next;});
    if (!value) clear();
  },[clear]);
  useEffect(()=>{
    function hidden() {if (document.hidden) clear();}
    document.addEventListener("visibilitychange",hidden);
    return ()=>{sequence.current++;document.removeEventListener("visibilitychange",hidden);};
  },[clear]);
  const ready = items.every((row,i)=>scopes[i]?.item===row &&
    (!semantic || scopes[i].semantic?.embedded>0));

  async function find(index, hit, verifyBoth=false) {
    const id=++sequence.current;
    const active=()=>id===sequence.current;
    searching(true);warn("");read(null);
    compare(null);
    if (!hit && !verifyBoth) show(null);
    try {
      if (verifyBoth) {
        const pair=await verifyPair(scopes.slice(0,2),results,chosen,active);
        if (active()) compare(pair);
      } else if (hit) {
        const scope=scopes[index];
        const proof=await scope.run("verify",{sha256:scope.sha256,...evidenceOptions(hit)});
        if (active()) read({...proof,index});
      } else {
        const rows=await searchTogether(scopes.slice(0,items.length),query,semantic,active);
        if (active()) {show(rows);select(rows.map(row=>row.hits[0]));}
      }
    } catch(e) {if (active()) {show(null);warn(e.message);}}
    finally {if (active()) searching(false);}
  }
  async function context(number,index=page.index) {
    const scope=scopes[index];
    const id=++sequence.current;
    searching(true);warn("");
    try {
      const next=await scope.run("page",{sha256:scope.sha256,...scope.range,page:number});
      if (id===sequence.current) read({...next,index,origin:page?.origin||page?.citation});
    } catch(e) {if (id===sequence.current) {read(null);show(null);warn(e.message);}}
    finally {if (id===sequence.current) searching(false);}
  }
  const link=page && evidenceHref(items[page.index],page);
  const mark=page?.citation;
  return <div className="pdf-work">
    <div className="pdf-line"><button onClick={back}><ArrowLeft size={14}/>Sources</button>
      <button onClick={()=>{
        clear();
        if (partner) {pair(null);report(1,null);}
        else pick(!picking);
      }}>{partner?"Remove comparison":picking?"Cancel":"Compare with…"}</button>
      <label><input type="checkbox" checked={semantic} disabled={looking}
        onChange={event=>{clear();toggle(event.target.checked);}}/>Semantic search</label>
    </div>
    {semantic && <small>Preparing semantic search sends indexed passages in each selected range to your embedding provider. Searching by meaning sends your query. Quoted phrases use local text search. Provider charges may apply.</small>}
    {items.map((row,i)=><SourceRange key={row.key} item={row} index={i} study={study}
      report={report} clear={clear} semantic={semantic}/>)}
    {add && !partner && !picking && scopes[0]?.item===item && <div className="pdf-line">
      {entries.length<8 || entries.some(r=>r.sourceId===scopes[0].run.identity.sourceId) ?
        <button type="button" disabled={looking} onClick={()=>add(scopes[0])}>
          {entries.some(r=>r.sourceId===scopes[0].run.identity.sourceId)?"Update collection range":"Add range to chat collection"}
        </button> : <small>Remove a source before adding another.</small>}
    </div>}
    {picking && <Sources scope={study.workspace} exclude={item.key}
      choose={row=>{clear();pair(row);pick(false);}}/>}
    {error && <span role="alert">{error}</span>}
    {!picking && ready && <form className="pdf-line" onSubmit={event=>{event.preventDefault();void find();}}>
      <label className="study-search"><Search size={16}/><input aria-label="Search indexed pages" type="search"
        placeholder={semantic?"Search by idea or keyword":'Search or use "quotes" for a phrase'} value={query} maxLength={512}
        onChange={e=>{clear();change(e.target.value);}}/></label>
      <button disabled={!query.trim()||looking} type="submit">{looking?"Checking…":partner?"Compare":"Search"}</button>
    </form>}
    {!picking && ready && study.recipient?.reference.engine==="classroom" &&
      <SectionLesson key={JSON.stringify([study.recipient,...scopes.slice(0,items.length).map(s=>
        [s.run.identity,s.sha256,s.range,s.job.searchable])])}
        recipient={study.recipient} scopes={scopes.slice(0,items.length)}/>}
    {results && !page && partner && <div className="pdf-line">
      {proofs ? <>
        <button onClick={()=>compare(null)}><ArrowLeft size={14}/>Back to matches</button>
        <strong className="proof-heading" ref={proofHeading} tabIndex={-1}>Verified passages</strong>
        <small>Checked against each selected edition. These excerpts are a sample of the indexed text.</small>
      </> : chosen.every(Boolean) ?
        <button disabled={looking} onClick={()=>find(null,null,true)}>Verify comparison</button> :
        <small>To compare passages, find a match in both sources. A missing match doesn’t rule out the idea.</small>}
    </div>}
    {proofs && <div className="study-evidence">{proofs.map((proof,i)=>
      <section key={items[i].key}>
        <strong>{items[i].name}</strong>
        <small>{locationText(proof)}</small>
        {!results[i].coverage.complete && <small>Partial index · Only available text was searched.</small>}
        <Cue page={proof}/>
        {proof.method==="ocr" && <small>OCR text · Check the scan</small>}
        <blockquote className="pdf-page" tabIndex={0}>{proof.citation.quote}</blockquote>
        <button disabled={looking} onClick={()=>find(i,chosen[i])}>Read in context<ChevronRight size={14}/></button>
      </section>
    )}</div>}
    {proofs && study.recipient && scopes[0] && scopes[1] &&
      <ComparePassages key={proofs.map(p=>p.citation.citationId).join("/")}
        recipient={study.recipient} scopes={scopes} proofs={proofs} items={items} query={query}/>}
    {results && !page && !proofs && <div className="study-evidence">{results.map((response,i)=>{
      const unit=unitName(scopes[i].job);
      const {coverage,hits}=response;
      return <section key={items[i].key}>
        {partner && <strong>{items[i].name}</strong>}
        {!coverage.complete && <small>At search time, {coverage.searchable} of {coverage.last-coverage.first+1} {unit}s in this range were searchable.</small>}
        {coverage.complete && coverage.last-coverage.first>=8 && <small>Searched all {coverage.last-coverage.first+1} {unit}s in range · Up to 8 excerpts</small>}
        {semantic && response.retrieval==="hybrid" && <small>{response.embedded} of {response.passages} passages searched by meaning. Keyword search covers all indexed text in range.</small>}
        {response.contents?.map(({page:n,label})=><button key={n} className="study-toggle"
          disabled={looking} onClick={()=>context(n,i)}>
          <span>Contents · {label} · {unit} {n}</span><ChevronRight size={14}/>
        </button>)}
        {!hits.length && <small>{response.contents?.length ? "No matching passages" : "No matches"} in the searchable {unit}s.</small>}
        {partner && hits.length>1 && <select aria-label={"Passage to compare from "+items[i].name}
          disabled={looking} value={chosen[i].citationId}
          onChange={event=>{const next=chosen.slice();next[i]=hits.find(h=>h.citationId===event.target.value);select(next);}}>
          {hits.map(hit=><option key={hit.citationId} value={hit.citationId}>
            Compare {unit} {hit.page}{hit.heading?" · "+hit.heading:""}
          </option>)}
        </select>}
        <div className="pdf-list">{hits.map(hit=>
          <button key={hit.citationId} disabled={looking} onClick={()=>find(i,hit)}>
            <span><strong>{locationText(hit,unit)}</strong>{hit.method==="ocr"?" · OCR":""}
              <Cue page={hit}/>
              <small>{hit.quote}</small></span><ChevronRight size={16}/>
          </button>)}</div>
      </section>;
    })}</div>}
    {page && <><div className="pdf-line">
      <button onClick={()=>read(null)}><ArrowLeft size={14}/>Results</button>
      <strong className="proof-heading" ref={proofHeading} tabIndex={-1}>{items[page.index].name} · {locationText(page)}</strong>
      <Cue page={page}/>
      <small>{page.method==="ocr"?"OCR text · Check the scan":mark?"Matched to this edition":"Surrounding text"}</small>
    </div>
    {(page.adjacent?.length>0 || page.mentions?.length>0 || page.origin) && <div className="pdf-line">
      {page.origin && <button disabled={looking} onClick={()=>find(page.index,page.origin)}>Return to passage</button>}
      {page.adjacent?.map(n=><button key={n} disabled={looking} onClick={()=>context(n)}>
        {n<page.page?"Previous":"Next"} {unitName(page)}
      </button>)}
      {page.mentions?.map(({page:n,label,kind})=><button key={n} disabled={looking} onClick={()=>context(n)}>
        {kind==="heading" ? "See "+label : "Page mention · "+label}
      </button>)}
    </div>}
    {link && <a className="study-toggle" href={link} download={items[page.index].base && items[page.index].type!=="PDF" ? true : undefined} target="_blank" rel="noopener noreferrer">
      {page.location?.recordId?"Open saved note":page.location?.sceneId?"Open lesson":
        page.location?.pageId?"Open in Books":items[page.index].recording?
          (link.includes("#t=")?"Play from "+cueTime(page.location):"Open recording"):items[page.index].type==="document"?(items[page.index].base?"Download original":"Open original"):"Open original PDF · page "+page.page}</a>}
    <div className="pdf-page" tabIndex={0} key={page.page}>{mark?<>{Array.from(page.text).slice(0,mark.start).join("")}
      <mark ref={node=>{if(node)node.parentNode.scrollTop=Math.max(0,node.offsetTop-56);}}>{mark.quote}</mark>
      {Array.from(page.text).slice(mark.end).join("")}</>:page.text}</div>
    {study.recipient && mark && !looking && scopes[page.index] &&
      <PassageTurn key={mark.citationId} recipient={study.recipient} source={scopes[page.index]} mark={mark}/>}
    </>}
  </div>;
}

function SectionLesson({recipient,scopes}) {
  const [topic,change]=useState("");
  const [review,preview]=useState(null);
  const [consent,accept]=useState(false);
  const [result,show]=useState(null);
  const [error,warn]=useState("");
  const [busy,wait]=useState(false);
  const request=useRef(null);
  const reset=useCallback(()=>{
    request.current?.abort();request.current=null;
    preview(null);accept(false);show(null);warn("");wait(false);
  },[]);
  useEffect(()=>{
    function hide(){if(document.hidden) reset();}
    document.addEventListener("visibilitychange",hide);
    return ()=>{request.current?.abort();document.removeEventListener("visibilitychange",hide);};
  },[reset]);
  const question=topic.trim()||"Summarize the sections";
  async function submit(){
    if (request.current || (review?.incomplete && !consent)) return;
    const controller=request.current=new AbortController();
    wait(true);warn("");
    try {
      const items=scopes.map(({run,range,sha256})=>({...run.identity,...range,sha256}));
      const payload={recipient,question,items,...(review?{scope:review.scope,allowPartial:consent}:{})};
      const value=await scopes[0].run.synthesis(review?"create":"review",
        scopes.map(s=>s.item.pointer),payload,controller.signal);
      if (!controller.signal.aborted) (review?show:preview)(value);
    } catch (e) {
      if (!controller.signal.aborted) {preview(null);accept(false);warn(e.message||"Check the selected editions again.");}
    } finally {
      if (!controller.signal.aborted) {request.current=null;wait(false);}
    }
  }
  return <details className="pdf-work" onToggle={e=>{if(!e.currentTarget.open)reset();}}>
    <summary><FileSearch size={16}/>Study across sections<ChevronRight size={14}/></summary>
    <div className="passage-turn">
      {result ? <>{result.lessonId ? <a href={"/classroom/"+encodeURIComponent(result.lessonId)}>Open section lesson</a>
        : <p>The excerpts didn’t support this topic. No lesson was saved.</p>}</>
        : !review ? <>
          <small>Compare up to five excerpts in a new lesson with a recall quiz. Leave the topic blank to sample the selected ranges.</small>
          <label>Lesson topic (optional)<textarea rows={1} maxLength={512} value={topic}
            disabled={busy} onChange={event=>change(event.target.value)}/></label>
        </> : <>
          <strong>{question}</strong>
          {review.coverage.map((row,i)=><div key={i} style={{display:"grid",gap:4}}>
            <strong>Source {i+1} · {scopes[i].item.name}</strong>
            <small title={scopes[i].sha256}>Edition {scopes[i].sha256.slice(0,12)} · Units {row.first}–{row.last} of {row.total}</small>
            <small>{row.searchable} of {row.last-row.first+1} indexed · {row.sampled} sampled · {row.selected}{row.candidates?" of "+row.candidates:""} passages selected</small>
            {row.partial && <small>Missing units {row.gaps.map(([a,b])=>a===b?a:a+"–"+b).join(", ")}{row.moreGaps?"…":""}.
              Check indexing before relying on this sample.</small>}
            {row.omittedReviews>0 && <small>Possible revisions left out of this sample · {row.omittedReviews}</small>}
            {(row.omittedNotes>0 || row.omittedBundles>0) &&
              <small>Some passages could not fit with their notes. Narrow the topic to review them.</small>}
            {row.unresolvedNotes>0 && <small>Some note references are unclear. Check the original before using these claims.</small>}
            {review.passages.map(({hit,section,source,footnote,notes,unresolvedNotes},n)=>{
              if(source!==i)return null;
              const refs=review.passages.flatMap((m,k)=>m.source===i && notes?.includes(m.hit.citationId)?[k+1]:[]);
              const parents=footnote?review.passages.flatMap((m,k)=>m.source===i &&
                m.notes?.includes(hit.citationId) && m.hit.page!==hit.page?[k+1]:[]):[];
              const label=parents.length?"Source note":footnote?"Footnote":"Passage";
              return <div key={hit.citationId}>
                <small>{label} {n+1} · Unit {hit.page} · Character {hit.start+1}
                  {section.review?" · Check for a revision":""}
                  {parents.length?" · For "+(parents.length>1?"passages ":"passage ")+parents.join(", "):""}
                  {refs.length?" · Read with "+(refs.length>1?"notes ":"note ")+refs.join(", "):""}
                  {unresolvedNotes?" · Check original note":""}</small>
                <blockquote>{hit.quote}</blockquote>
              </div>;
            })}
          </div>)}
          {review.connections?.map(({left,right,differentGroups})=>
            <small key={left+"-"+right}>Passages {left} and {right} · {differentGroups?
              "Check which groups each finding applies to.":"Look for a shared idea expressed in different words."}</small>)}
          <small>{review.provider} · {review.model} will receive the topic, excerpts and coverage details.
            Other sections may change the interpretation. Model limits apply.</small>
          {review.incomplete && <label><input type="checkbox" checked={consent} disabled={busy}
            onChange={event=>accept(event.target.checked)}/>Use this incomplete sample</label>}
        </>}
      {error && <span role="alert">{error}</span>}
      <div className="pdf-line">
        {!result && <button type="button" disabled={busy||(review?.incomplete&&!consent)} onClick={submit}>
          {busy?(review?"Creating lesson…":"Checking sections…"):review?"Create section lesson":"Review excerpts"}
        </button>}
        {(busy||review) && <button type="button" onClick={reset}>{busy?"Cancel":result?"Another lesson":"Edit topic"}</button>}
      </div>
    </div>
  </details>;
}

export function ComparePassages({recipient,scopes,proofs,items,query}) {
  const [question,change]=useState(query);
  const [lesson,saveLesson]=useState(false);
  const [guided,guide]=useState(false);
  const [review,confirm]=useState(null);
  const [result,show]=useState(null);
  const [busy,wait]=useState(false);
  const [error,warn]=useState("");
  const request=useRef(null);
  useEffect(()=>()=>request.current?.abort(),[]);
  function reset(){
    request.current?.abort();request.current=null;
    confirm(null);show(null);warn("");wait(false);
  }
  async function submit(){
    if (request.current || !question.trim()) return;
    const controller=request.current=new AbortController();
    wait(true);warn("");
    try {
      const pairs=proofs.map(({citation,sourceId,versionId,sha256},i)=>{
        const {page,start,quote,citationId}=citation;
        return {sourceId,versionId,sha256,...scopes[i].range,citation:{page,start,quote,citationId}};
      });
      const kind=guided?"course":"lesson";
      const action=lesson?(review?kind:kind+"-review"):(review?"compare":"review");
      const value=await scopes[0].run.comparison(action,items[1].pointer,
        {question:question.trim(),recipient,items:pairs,...(review?{scope:review.scope}:{})},controller.signal);
      if (!controller.signal.aborted) (review?show:confirm)(value);
    } catch (e) {
      if (!controller.signal.aborted) {confirm(null);warn(e.message || "Check both passages again.");}
    } finally {
      if (!controller.signal.aborted) {request.current=null;wait(false);}
    }
  }
  return <section className="passage-turn" aria-label="Compare evidence">
    {!review ? <label>{lesson?"What should the lesson focus on?":"What should we compare?"}
      <textarea value={question} maxLength={1000} rows={2} disabled={busy} onChange={e=>change(e.target.value)}/>
    </label> : <strong>{question}</strong>}
    {!review && recipient.reference.engine==="classroom" && <label>
      <input type="checkbox" checked={lesson} disabled={busy} onChange={event=>{saveLesson(event.target.checked);guide(false);}}/>
      Save a lesson from both passages
    </label>}
    {lesson && !review && <label>
      <input type="checkbox" checked={guided} disabled={busy} onChange={event=>guide(event.target.checked)}/>
      Include guided discussion
    </label>}
    {lesson && !result && <small>Creates a separate lesson with two cited slides and a recall quiz.
      {guided?" The Guide and Reader can use both passages for future questions. Revoke access in Study a passage.":" Your current lesson stays unchanged."}</small>}
    {review && !result && <small>{review.provider} · {review.model} · Only this question and the two passages above will be sent. This may count toward your model limits.</small>}
    {result && (result.lessonId ? <a href={"/classroom/"+encodeURIComponent(result.lessonId)}>Open paired lesson</a>
      : result.unsupported ? <p>{lesson?"One or both passages lack supporting material. No lesson was saved.":"These passages don’t give enough evidence to compare."}</p> : <>
      <strong>{interpretation[result.relation]}</strong>
      <small>Model interpretation of these excerpts only. Check both originals above.</small>
      {result.claims.map((claim,i)=><div key={claim.sourceId}>
        <small>{items[i].name} · Unit {claim.page} · Character {claim.start+1} · {claim.sha256.slice(0,12)}</small>
        <blockquote>{claim.excerpt}</blockquote>
        <small>Key wording · {claim.focus}</small>
      </div>)}
    </>)}
    {error && <span role="alert">{error}</span>}
    <div className="pdf-line">
      {!result && <button type="button" disabled={busy || !question.trim()} onClick={submit}>
        {busy?"Checking…":guided?(review?"Create paired course":"Review paired course"):
          lesson?(review?"Create paired lesson":"Review paired lesson"):review?"Compare passages":"Review comparison"}</button>}
      {(busy || review) && <button type="button" onClick={reset}>{busy?"Cancel":result?"Another question":"Edit"}</button>}
    </div>
  </section>;
}

function SourceRange({study,item,index,report,clear,semantic}) {
  const [job,update] = useState(null);
  const [review,setReview] = useState(null);
  const [busy,working] = useState("");
  const [error,warn] = useState("");
  const [info,model] = useState(null);
  const [first,from] = useState("");
  const [last,to] = useState("");
  const run = useRef(null), alive = useRef(false), pause = useRef(false);
  const range = {first:first===""?1:Number(first),last:last===""?job?.total:Number(last)};
  const valid = Number.isInteger(range.first)&&Number.isInteger(range.last)&&range.first>=1&&
    range.first<=range.last&&range.last<=job?.total;

  function clearEvidence() {
    pause.current=true; model(null); clear();
  }
  useEffect(()=>{
    report(index,!busy && job?.searchable && valid && run.current ?
      {item,job,range,run:run.current,sha256:job.sha256,semantic:info}:null);
  },[index,item,job,valid,range.first,range.last,info,report,busy]);
  useEffect(()=>{if (run.current) warn("");},[semantic]);
  useEffect(()=>{
    let current=true;
    if (!semantic) pause.current=busy==="Embedding…" || pause.current;
    if (busy) return;
    model(null);
    if (semantic && job?.searchable && valid && run.current && !busy) {
      run.current("semantic-info",{sha256:job.sha256,...range}).then(value=>{
        if(current)model(value);
      }).catch(e=>{if(current)failed(e);});
    }
    return ()=>{current=false;};
  },[semantic,job,valid,range.first,range.last,busy]);
  function failed(e) {
    if (!alive.current) return;
    if ([401,403,404,409].includes(e.status)) {
      clearEvidence();update(null);setReview(null);run.current=null;
    }
    warn(e.status===404 && item.type==="lesson" ? "Reopen Classroom to check this lesson’s access." :
      e.status===404 && item.pointer.reference.engine==="classroom" ?
      "Classroom can’t open the original here. Check access or add the original PDF to your library." : e.message);
  }
  useEffect(()=>{
    let current=true;
    alive.current=true;
    async function open() {
      const session = await documentSession(study.client,study.workspace,item.pointer,()=>current);
      if (!current) return;
      const invoke=async (operation,args)=>{
        try {
          const value=await operation(...args);
          if (!current || run.current!==guarded) throw new Error("Reopen the source.");
          return value;
        } catch(e) {
          if (current && run.current===guarded && [401,403,404,409].includes(e.status)) failed(e);
          throw e;
        }
      };
      const guarded=(...args)=>invoke(session,args);
      guarded.turn=(...args)=>invoke(session.turn,args);
      guarded.revalidate=session.revalidate;
      guarded.identity=session.identity;
      guarded.synthesis=(...args)=>invoke(session.synthesis,args);
      guarded.comparison=(...args)=>invoke(session.comparison,args);
      run.current=guarded;
      const status = await guarded("status");
      if (current) update(status);
    }
    open().catch(e=>{if(current)failed(e);});
    function hidden() {
      if (document.hidden) {
        pause.current=true;
        setReview(null);
      } else if (current && run.current) {
        // A grant can change while the native reader is open elsewhere.
        const session=run.current;
        session.revalidate().catch(e=>{if(current && session===run.current)failed(e);});
      }
    }
    document.addEventListener("visibilitychange",hidden);
    return ()=>{current=false;alive.current=false;pause.current=true;document.removeEventListener("visibilitychange",hidden);};
  },[item,study.client,study.workspace]);

  async function manage(token) {
    working(token?"Clearing index…":"Checking index…");
    setReview(null);
    try {
      if (!token) {
        const cache=await run.current("storage");
        if (alive.current) setReview(cache);
        return;
      }
      clearEvidence();report(index,null);
      await run.current("clear-cache",{cacheToken:token});
      if (!alive.current) return;
      update(null);from("");to("");warn("");
      const status=await run.current("status");
      if (alive.current) update(status);
    } catch(e) {failed(e);}
    finally {if (alive.current) working("");}
  }

  async function process(action,priority) {
    clear();setReview(null);
    pause.current=false;warn("");working("Preparing source…");
    try {
      let next=job;
      if (action!=="cancel" && (next.state==="unprepared"||next.needsOriginal)) {
        next=await run.current("prepare");
        if (!alive.current) return;
        update(next);
      }
      while (alive.current && !pause.current && run.current) {
        const op=action==="index" ? (next.state==="canceled"?"resume":"step") : action;
        working(op==="retry"?"Checking source…":op==="cancel"?"Canceling…":"Indexing…");
        const before=next.cursor;
        next=await run.current(op,{cursor:before,sha256:next.sha256,...priority});
        if (!alive.current || !run.current) return;
        update(next);
        if (action!=="index" || !next.pending || next.state==="canceled" || next.cursor===before) break;
      }
    } catch(e) {failed(e);}
    finally {if (alive.current) working("");}
  }

  async function vectors() {
    clear();setReview(null);
    pause.current=false;warn("");working("Embedding…");
    try {
      let next=info;
      while (alive.current && !pause.current && run.current && next.nextPassage!=null) {
        const before=next.nextPassage;
        next=await run.current("vectors",{sha256:job.sha256,...range,profile:next.profile,nextPassage:before});
        if (!alive.current) return;
        model(next);
        if (next.nextPassage===before) break;
      }
    } catch(e) {failed(e);}
    finally {if (alive.current) working("");}
  }
  const unit=unitName(job);
  const title=titleCase(unit);
  const ready=!!job?.total;
  const needsWork=!!job && (!ready||job.pending>0||job.state==="canceled");
  const ranged=!!(first||last);
  return <div className="pdf-work">
    <div className="pdf-line">
      <strong>{error && !run.current?"Source unavailable":item.name}</strong>
      {!busy && !review && run.current && (ready||error) &&
        <button onClick={()=>manage()}>Manage index</button>}
      <small role="status">{busy || (ready ?
        (job.state==="canceled"?"Canceled · ":"")+job.searchable+" of "+job.total+" "+unit+(job.total===1?"":"s")+" searchable" :
        job?"Ready to index":error?"":"Checking source…")}</small>
    </div>
    {review && <div className="pdf-line" role="group" aria-label={"Local search index for "+item.name}>
      {review.cacheBytes ? <>
        <small>{Math.ceil(review.cacheBytes/1024).toLocaleString()} KiB · Clear only this edition’s search index and embeddings. The original, notes and reading progress stay in place. Preparing embeddings again may cost money.</small>
        <button onClick={()=>manage(review.cacheToken)}>Clear local index</button>
        <button onClick={()=>setReview(null)}>Keep index</button>
      </> : <><small>No local index for this edition.</small><button onClick={()=>setReview(null)}>Close</button></>}
    </div>}
    {item.captions && <small>Saved captions · Check the video in Reading for exact wording.</small>}
    {item.markers && <small>Chapter titles only. This recording has no spoken transcript.</small>}
    {item.recording && <small>Transcribed audio · Check the recording for exact wording.</small>}
    {item.type==="notebook" && <small>Saved notes may include AI responses. They are separate from the original documents.</small>}
    {item.type==="lesson" && <small>Searchable lesson text includes slides, spoken lines and questions. Open the lesson for interactive content.</small>}
    {ready && job.total>1 && <div className="study-track"><span style={{width:100*job.searchable/job.total+"%"}}/></div>}
    {error && <span role="alert">{error}</span>}
    {job && <div className="pdf-line">
      {job.total>1 && job.chapters?.length>0 && <select aria-label="Section from contents" disabled={!!busy}
        value={job.chapters.find(section=>section.first===range.first && section.last===range.last)?.first||""}
        onChange={event=>{
          const section=job.chapters.find(value=>value.first===Number(event.target.value));
          clearEvidence();from(section?.first||"");to(section?.last||"");
        }}>
        <option value="">All sections</option>
        {job.chapters.map(section=><option key={section.first} value={section.first}>{section.heading}</option>)}
      </select>}
      {ready && job.total>1 && <div className="study-range"><label>{title}s <input aria-label={"First "+unit} type="number" min="1" max={job.total}
        value={first} placeholder="1" disabled={!!busy} onChange={e=>{clearEvidence();from(e.target.value);}}/></label>
        <label>to <input aria-label={"Last "+unit} type="number" min="1" max={job.total}
          value={last} placeholder={String(job.total)} disabled={!!busy} onChange={e=>{clearEvidence();to(e.target.value);}}/></label></div>}
      {["Indexing…","Embedding…"].includes(busy) && <button onClick={()=>{pause.current=true;working("Pausing…");}}>Pause</button>}
      {!busy && needsWork && <>
        {ranged && <button disabled={!valid} onClick={()=>process("index",range)}>Index these {unit}s</button>}
        <button onClick={()=>process("index")}>{!ready?"Index "+(item.type||"PDF"):job.cursor?"Resume indexing":"Index all"}</button>
      </>}
      {!busy && ready && job.state!=="ready" && job.state!=="canceled" &&
        <button onClick={()=>process("cancel")}>Cancel indexing</button>}
    </div>}
    {ready && !valid && <small>Enter a {unit} range from 1 to {job.total}.</small>}
    {job?.issues?.length>0 && <div className="pdf-line">
      <small>{job.needsOcr>0 && job.needsOcr+" pages without text · "}{job.failed} failed</small>
      <button disabled={!!busy || job.state==="canceled"} onClick={()=>{
        const number=job.issues[0].page;void process("retry",{first:number,last:number});
      }}>Retry {unit} {job.issues[0].page}{job.issues[0].state==="needs_ocr"?" with English OCR":""}</button>
    </div>}
    {semantic && info && <div className="pdf-line">
      <small>{info.model} · {info.embedded} of {info.passages} passages ready</small>
      {info.nextPassage!=null && !busy && job.state!=="canceled" &&
        <button onClick={vectors}>{info.embedded?"Resume semantic indexing":"Prepare semantic search"}</button>}
    </div>}
  </div>;
}
