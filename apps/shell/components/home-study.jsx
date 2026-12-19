"use client";
import {useEffect, useState} from "react";
import DocumentStudy from "./document-study.jsx";
import {
  ArrowRight, BookOpen, BookMarked, Brain, ChevronRight, Files, LibraryBig,
  MessageCircle, NotebookPen, Presentation, Search, Shapes, SquareCheckBig, PenLine, Settings2,
} from "lucide-react";
import {catalogs, catalogUrl, projectCatalog, studyLists} from "../lib/home-study.mjs";

const icons = {books:BookMarked, reading:Files, notes:NotebookPen, knowledge:LibraryBig,
  chats:MessageCircle, lessons:Presentation, skills:Shapes};
const materialKeys = ["books","reading","notes","knowledge"];
const sessionKeys = ["chats","lessons","skills"];

// Only request authorized native lists after the frame has its tab scope.
// Keep the original cross-origin deployment's saved skill links working too.
export function useStudyHome(owner, context) {
  const hosted = context !== null;
  const scope = hosted ? context.workspace : "";
  const [attempt, refresh] = useState(0);
  const [state, set] = useState(null);
  useEffect(() => {
    if (!owner || typeof scope !== "string") return;
    let active = true;
    const controller = new AbortController();
    const timeout = setTimeout(() => controller.abort(),12000);
    const keys = hosted ? Object.keys(catalogs) : ["skills"];
    const data = {}, failures = [];
    async function read(key) {
      try {
        const response = await fetch(catalogUrl(key,scope), {
          signal:controller.signal, cache:"no-store", credentials:"same-origin",
        });
        if (!response.ok) throw new Error();
        data[key] = projectCatalog(key,await response.json(),scope);
      } catch {
        failures.push(key);
      }
      if (active) {
        const part = {owner,scope,data:{...data},failures:[...failures],pending:true};
        set(previous => previous?.owner===owner && previous.scope===scope && !previous.pending ? previous : part);
      }
    }
    void Promise.all(keys.map(read)).then(()=>{
      clearTimeout(timeout);
      if (active) set({owner,scope,data,failures});
    });
    function visible() {
      if (document.visibilityState === "visible") refresh(n=>n+1);
    }
    document.addEventListener("visibilitychange", visible);
    return () => {
      active=false;
      clearTimeout(timeout);
      controller.abort();
      document.removeEventListener("visibilitychange",visible);
    };
  },[owner,scope,hosted,attempt]);
  const current = state && state.owner === owner && state.scope === scope ? state : null;
  return {...studyLists(current?.data||{},context?.lastPath,hosted),
    client:owner && context?.client, workspace:scope, studyKey:JSON.stringify([owner,scope]),
    hosted, ready:!!current && !current.pending,
    libraryReady:!!current && materialKeys.every(key=>!hosted||current.data[key]||current.failures.includes(key)),
    sessionsReady:!!current && sessionKeys.every(key=>(!hosted && key!=="skills")||current.data[key]||current.failures.includes(key)),
    failures:current?.failures || [],
    retry:()=>{set(null);refresh(n=>n+1);}};
}

function Notice({study, groups}) {
  const missing = groups.filter(key=>study.failures.includes(key));
  return missing.length ? <div className="study-notice" role="status">
    <span>Couldn’t load {missing.map(key=>catalogs[key][0]).join(", ")}.</span>
    <button className="text-button" onClick={study.retry}>Try again</button>
  </div> : null;
}

function Row({item, showDate=false}) {
  const Icon=icons[item.group];
  return <a className={"study-row"+(item.group==="skills"?" recent-chat":"")} href={item.href}>
    <span className="study-symbol"><Icon size={18}/></span>
    <span className="study-label">
      <strong title={item.title}>{item.title}</strong>
      <small>{[item.kind,item.detail].filter(Boolean).join(" · ")}</small>
    </span>
    {showDate && item.updated>0 && <time dateTime={new Date(item.updated).toISOString()}
      title={new Date(item.updated).toLocaleString()}>
      {new Date(item.updated).toLocaleDateString(undefined,{month:"short",day:"numeric"})}
    </time>}
    <ChevronRight size={15}/>
  </a>;
}

function Lead({item}) {
  const Icon=icons[item.group];
  return <a className="study-lead" href={item.href} data-home-resume={item.group}>
    <span className="bookplate" aria-hidden="true"><Icon size={26} strokeWidth={1.4}/></span>
    <span className="study-label">
      <span className="eyebrow">{item.resume ? "Continue reading" : item.kind}</span>
      <strong title={item.title}>{item.title}</strong>
      {item.detail && <small>{item.detail}</small>}
      {item.progress > 0 && <span className="study-track" aria-hidden="true"><span style={{width:item.progress+"%"}}/></span>}
    </span>
    <span className="study-open"><span>{item.resume ? "Resume" : "Open"}</span><ArrowRight size={16}/></span>
  </a>;
}

export function StudyLibrary({study, libraryUrl, destinations}) {
  const [term,search]=useState("");
  const [expanded,expand]=useState(false);
  const q=term.trim().toLocaleLowerCase();
  const matches=study.materials.filter(item=>!q || (item.kind+" "+item.title).toLocaleLowerCase().includes(q));
  const lead=q?null:matches[0];
  const rest=lead?matches.slice(1):matches;
  const shortcuts=[
    ["Books",destinations.books,BookOpen,"Study by chapter"],
    ["Reading",destinations.reading,Files,"Start with a document"],
    ["Knowledge",destinations.knowledge,LibraryBig,"Explore sources"],
    ["Notebooks",study.hosted?"/notebooks":destinations.notebook,NotebookPen,"Review notes"],
  ];
  const shelf=!!(term || study.materials.length);
  return <section className="study-library learning-launcher glass" aria-labelledby="library-title">
    <div className={shelf?"study-catalog":"study-catalog is-compact"}>
      <h2 id="library-title"><a href={libraryUrl} aria-label="Open library">Your library <ChevronRight size={16}/></a></h2>
      <div className="study-destinations">
        {shortcuts.map(([name,href,Icon,hint])=><a href={href} key={href}>
          <span className="study-glyph"><Icon size={18}/></span>
          <span>{name}{!shelf && <small>{hint}</small>}</span>
        </a>)}
      </div>
      {(term||study.materials.length>4) && <label className="study-search"><Search size={16}/>
        <input type="search" aria-label="Find a material" placeholder="Find by title or type" value={term}
          onChange={e=>{search(e.target.value);expand(false);}}/>
      </label>}
    </div>
    {!study.libraryReady ? <p className="study-placeholder" role="status">Opening your library…</p> :
      shelf && <div className="study-shelf">
        {lead && <Lead item={lead}/>}
        {!matches.length && q && <p className="study-placeholder">No matching materials.</p>}
        {rest.length>0 && <div className="study-results">
          <div className="study-items">
            {rest.slice(0,expanded ? rest.length : 3).map(item=><Row key={item.key} item={item}/>)}
          </div>
          {rest.length>3 && <button className="text-button study-toggle" aria-expanded={expanded}
            onClick={()=>expand(!expanded)}>{expanded?"Show less":"Show "+(rest.length-3)+" more"}</button>}
        </div>}
      </div>}
    <Notice groups={materialKeys} study={study}/>
    {study.client && typeof study.workspace==="string" && <DocumentStudy key={study.studyKey} study={study}/>}
  </section>;
}

export function StudySessions({study, classroomUrl, destinations, settingsUrl}) {
  const [filter,select]=useState("all");
  const list=filter==="skills"?study.skillChats:study.sessions.filter(item=>filter==="all" || (filter==="lessons" ? item.group==="lessons" : item.group!=="lessons"));
  const [expanded,expand]=useState(false);
  return <section className="study-sessions glass" aria-labelledby="recent-title">
    <div className="panel-heading">
      <h2 id="recent-title">Recent sessions</h2>
      {study.hosted && <div role="group" aria-label="Filter sessions" className="study-filters">
        {[["all","All"],["chats","Chats"],["lessons","Lessons"],...(study.skillChats.length || filter==="skills" ? [["skills","Skill chats"]] : [])].map(([key,label])=>
          <button key={key} aria-pressed={key===filter} onClick={()=>{select(key);expand(false);}}>{label}</button>)}
      </div>}
    </div>
    {filter==="skills" && <p className="study-scope">Saved skill chats across workspaces</p>}
    {!study.sessionsReady?<p role="status" className="study-placeholder">Loading sessions…</p>:
      !list.length ? <p className="study-placeholder">{study.failures.some(key=>sessionKeys.includes(key)) ? "Some sessions are unavailable." : filter==="lessons" ? "Saved lessons will appear here." :
        filter==="chats" ? "Saved chats will appear here." : study.hosted ? "Return here to pick up a chat or lesson." : "Your saved skill chats will appear here."}</p>:
      <div className="study-items">{list.slice(0,expanded?list.length:4).map(item=><Row key={item.key} item={item} showDate/>)}</div>}
    {list.length>4 && <button className="text-button study-toggle" aria-expanded={expanded}
      onClick={()=>expand(!expanded)}>{expanded ? "Show less" : "Show more sessions"}</button>}
    <Notice study={study} groups={sessionKeys}/>
    <div className="study-places home-footnote">
      <a href={classroomUrl}><Presentation size={16}/>Classroom</a>
      <a className="launch-socratic" href="/skill-chat?start=socratic"><Brain size={16}/>Socratic tutor</a>
      <a href={destinations.practice}><SquareCheckBig size={16}/>Practice</a>
      <a href={destinations.notebook}><PenLine size={16}/>CoWriter</a>
      <a href="/skills"><Shapes size={16}/>Skills</a>
      {!study.hosted && <a href={settingsUrl}><Settings2 size={16}/>Connections &amp; models</a>}
    </div>
  </section>;
}
