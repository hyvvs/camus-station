"use client";
import {useEffect, useRef, useState} from "react";
import {ChevronRight, FileSearch, Upload, ArrowLeft, Search} from "lucide-react";
import {documentSession, evidenceOptions, listPdfs, uploadPdf, readingPdfs, originalHref} from "../lib/document-study.mjs";

export default function DocumentStudy({study}) {
  const [open,setOpen] = useState(false);
  const [item,choose] = useState(null);
  return <details className="document-study" onToggle={event=>setOpen(event.currentTarget.open)}>
    <summary><FileSearch size={16}/>Search PDFs<ChevronRight size={14}/></summary>
    {open && (item ?
      <PageSearch study={study} item={item} back={()=>choose(null)}/> :
      <Sources scope={study.workspace} choose={choose}/>)}
  </details>;
}

function Sources({scope,choose}) {
  const [rows,setRows] = useState([]);
  const [message,setMessage] = useState("Loading PDFs…");
  const [more,setMore] = useState(null);
  const [busy,setBusy] = useState(false);
  const picker = useRef(null);
  const active = useRef(0);

  useEffect(()=>{
    const id = ++active.current;
    Promise.allSettled([listPdfs(scope,false),listPdfs(scope,true),readingPdfs(scope)]).then(([files,lessons,reading])=>{
      if (id!==active.current) return;
      const items = [...(files.value?.rows||[]),...(lessons.value?.rows||[]),...(reading.value?.rows||[])];
      setRows(items);
      setMore(files.value?.next);
      setMessage(files.status==="rejected" || lessons.status==="rejected" || reading.status==="rejected" ?
        "Some sources couldn’t load. Close and reopen to retry." :
        items.length ? "" : "Add a PDF to search its pages.");
    });
    return ()=>{++active.current;};
  },[scope]);

  async function load(file) {
    const id = ++active.current;
    setBusy(true);
    setMessage(file ? "Saving in your library…" : "Loading PDFs…");
    try {
      if (file) {
        const created = await uploadPdf(file,scope);
        if (id===active.current) choose(created);
      } else {
        const result = await listPdfs(scope,false,more);
        if (id!==active.current) return;
        setRows(old=>[...old,...result.rows]);
        setMore(result.next);
        setMessage("");
      }
    } catch (e) {
      setMessage(e.message);
    } finally {setBusy(false);}
  }

  return <div className="pdf-work">
    <div className="pdf-line"><span>Search one PDF locally. Your chat sources stay unchanged.</span>
      <input hidden ref={picker} type="file" accept=".pdf,application/pdf" aria-label="Choose a PDF"
        onChange={event=>{const file=event.target.files?.[0];event.target.value="";if(file)void load(file);}}/>
      <button disabled={busy} onClick={()=>picker.current.click()}><Upload size={15}/>Add PDF</button>
    </div>
    {message && <small role="status">{message}</small>}
    <div className="pdf-list">{rows.map(row=>
      <button key={row.key} disabled={busy} onClick={()=>choose(row)}>
        <span>{row.name}</span><small>{row.pointer.reference.kind==="reading-material"?"Reading":row.pointer.workspace?"Library":"Classroom"}</small>
      </button>)}</div>
    {more!=null && <button disabled={busy} onClick={()=>load(null)}>Load more</button>}
  </div>;
}

function PageSearch({study,item,back}) {
  const [job,update] = useState(null);
  const [busy,working] = useState("");
  const [error,warn] = useState("");
  const [query,change] = useState("");
  const [first,from] = useState("");
  const [last,to] = useState("");
  const [results,show] = useState(null);
  const [page,read] = useState(null);
  const [looking,searching] = useState(false);
  const run = useRef(null), alive = useRef(false), pause = useRef(false), sequence = useRef(0);
  const range = {first:first===""?1:Number(first),last:last===""?job?.total:Number(last)};
  const valid = Number.isInteger(range.first)&&Number.isInteger(range.last)&&range.first>=1&&
    range.first<=range.last&&range.last<=job?.total;

  function clearEvidence() {
    sequence.current++;
    read(null);show(null);searching(false);
  }
  function failed(e) {
    if (!alive.current) return;
    if ([401,403,404,409].includes(e.status)) {
      pause.current=true;clearEvidence();update(null);run.current=null;
    }
    warn(e.status===404 && item.pointer.reference.engine==="classroom" ?
      "Classroom can’t open the original here. Check access or add the original PDF to your library." : e.message);
  }
  useEffect(()=>{
    let current=true;
    alive.current=true;
    async function open() {
      const session = await documentSession(study.client,study.workspace,item.pointer,()=>current);
      if (!current) return;
      run.current=session;
      const status = await session("status");
      if (current) update(status);
    }
    open().catch(e=>{if(current)failed(e);});
    function hidden() {
      if (document.hidden) {pause.current=true;clearEvidence();}
    }
    document.addEventListener("visibilitychange",hidden);
    return ()=>{current=false;alive.current=false;pause.current=true;document.removeEventListener("visibilitychange",hidden);};
  },[item,study.client,study.workspace]);

  async function process(action,priority) {
    pause.current=false;warn("");working("Preparing PDF…");
    try {
      let next=job;
      if (action!=="cancel" && (next.state==="unprepared"||next.needsOriginal)) {
        next=await run.current("prepare");
        if (!alive.current) return;
        update(next);
      }
      while (alive.current && !pause.current && run.current) {
        const op=action==="index" ? (next.state==="canceled"?"resume":"step") : action;
        working(op==="retry"?"Checking page…":op==="cancel"?"Canceling…":"Indexing…");
        const before=next.cursor;
        next=await run.current(op,{cursor:before,sha256:next.sha256,...priority});
        if (!alive.current || !run.current) return;
        update(next);
        if (action!=="index" || !next.pending || next.state==="canceled" || next.cursor===before) break;
      }
    } catch(e) {failed(e);}
    finally {if (alive.current) working("");}
  }

  async function find(hit) {
    const id=++sequence.current;
    searching(true);warn("");read(null);
    if (!hit) show(null);
    try {
      const response=await run.current(hit?"verify":"search",
        {sha256:job.sha256,...(hit?evidenceOptions(hit):{query,...range})});
      if (alive.current && id===sequence.current) {
        if (hit) read(response);
        else show(response);
      }
    } catch(e) {if (id===sequence.current) failed(e);}
    finally {if (id===sequence.current) searching(false);}
  }
  const ready=!!job?.total;
  const needsWork=!!job && (!ready||job.pending>0||job.state==="canceled");
  const ranged=!!(first||last);
  const mark=page?.citation;
  return <div className="pdf-work">
    <div className="pdf-line"><button onClick={back}><ArrowLeft size={14}/>PDFs</button>
      <strong>{item.name}</strong>
      <small role="status">{busy || (ready ?
        (job.state==="canceled"?"Canceled · ":"")+job.searchable+" of "+job.total+" pages searchable" :
        job?"Ready to index":error?"":"Checking source…")}</small>
    </div>
    {ready && <div className="study-track"><span style={{width:100*job.searchable/job.total+"%"}}/></div>}
    {error && <span role="alert">{error}</span>}
    {job && <div className="pdf-line">
      {job.chapters?.length>0 && <select aria-label="Section from contents" disabled={!!busy}
        value={job.chapters.find(section=>section.first===range.first && section.last===range.last)?.first||""}
        onChange={event=>{
          const section=job.chapters.find(value=>value.first===Number(event.target.value));
          clearEvidence();from(section?.first||"");to(section?.last||"");
        }}>
        <option value="">All sections</option>
        {job.chapters.map(section=><option key={section.first} value={section.first}>{section.heading}</option>)}
      </select>}
      {ready && <><label>Pages <input aria-label="First page" type="number" min="1" max={job.total}
        value={first} placeholder="1" disabled={!!busy} onChange={e=>{clearEvidence();from(e.target.value);}}/></label>
        <label>to <input aria-label="Last page" type="number" min="1" max={job.total}
          value={last} placeholder={String(job.total)} disabled={!!busy} onChange={e=>{clearEvidence();to(e.target.value);}}/></label></>}
      {busy==="Indexing…" && <button onClick={()=>{pause.current=true;working("Pausing…");}}>Pause</button>}
      {!busy && needsWork && <>
        {ranged && <button disabled={!valid} onClick={()=>process("index",range)}>Index these pages</button>}
        <button onClick={()=>process("index")}>{!ready?"Index PDF":job.cursor?"Resume indexing":"Index all"}</button>
      </>}
      {!busy && ready && job.state!=="ready" && job.state!=="canceled" &&
        <button onClick={()=>process("cancel")}>Cancel indexing</button>}
    </div>}
    {ready && !valid && <small>Enter a page range from 1 to {job.total}.</small>}
    {job?.issues?.length>0 && <div className="pdf-line">
      <small>{job.needsOcr} pages without text · {job.failed} failed</small>
      <button disabled={!!busy || job.state==="canceled"} onClick={()=>{
        const number=job.issues[0].page;void process("retry",{first:number,last:number});
      }}>Retry page {job.issues[0].page}{job.issues[0].state==="needs_ocr"?" with English OCR":""}</button>
    </div>}
    {job?.searchable>0 && <form className="pdf-line" onSubmit={event=>{event.preventDefault();void find();}}>
      <label className="study-search"><Search size={16}/><input aria-label="Search indexed pages" type="search"
        placeholder='Search pages or use "quotes" for a phrase' value={query} maxLength={512}
        onChange={e=>{clearEvidence();change(e.target.value);}}/></label>
      <button disabled={!valid||!query.trim()||looking} type="submit">{looking?"Checking…":"Search"}</button>
    </form>}
    {results && !page && <>
      {!results.coverage.complete && <small>At search time, {results.coverage.searchable} of {results.coverage.last-results.coverage.first+1} pages in this range were searchable.</small>}
      {!results.hits.length && <small>No matches in the searchable pages.</small>}
      <div className="pdf-list">{results.hits.map(hit=>
        <button key={hit.citationId} disabled={looking} onClick={()=>find(hit)}>
          <span><strong>Page {hit.page}{hit.label && hit.label!==String(hit.page)?" · "+hit.label:""}</strong>
            {hit.heading?" · "+hit.heading:""}{hit.method==="ocr"?" · OCR":""}
            <small>{hit.quote}</small></span><ChevronRight size={16}/>
        </button>)}</div>
    </>}
    {page && <><div className="pdf-line">
      <button onClick={()=>read(null)}><ArrowLeft size={14}/>Results</button>
      <strong>Page {page.page} {page.heading}</strong>
      <small>{page.method==="ocr"?"OCR text · Check the scan":"Matched to this edition"}</small>
    </div>
    {originalHref(item.pointer,page.page) && <a className="study-toggle" href={originalHref(item.pointer,page.page)}
      target="_blank" rel="noopener noreferrer">Open original PDF · page {page.page}</a>}
    <div className="pdf-page" tabIndex={0}>{Array.from(page.text).slice(0,mark.start).join("")}
      <mark ref={node=>{if(node)node.parentNode.scrollTop=Math.max(0,node.offsetTop-56);}}>{mark.quote}</mark>
      {Array.from(page.text).slice(mark.end).join("")}</div></>}
  </div>;
}
