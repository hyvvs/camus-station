"use client";

import {useContext, useEffect, useState} from "react";
import {ArrowUpRight, BookOpen, Brain, MessageCircle, Presentation, RefreshCw, Search, Shapes} from "lucide-react";
import {StudyHomeContext} from "./frame-boundary.jsx";
import {gatewayGet} from "../lib/gateway.mjs";
import {skillDescription} from "../continuous/brand-prose.cjs";
import css from "./skill-library.module.css";

const layers={workspace:"Workspace", account:"Personal", user:"Personal", admin:"Shared", builtin:"Built in"};
const destinations={tutor:"Chat", classroom:"Classroom", installed:"Installed"};
const sources={...destinations,starterBinding:"Socratic tutor"};

function Entry({row}) {
  const {native, availability}=row;
  const target=native?.engine || "installed";
  const Icon=target==="tutor" ? MessageCircle : target==="classroom" ? Presentation : Shapes;
  const disabled=availability.tutor==="workspace-disabled";
  const label=disabled ? "Off in this workspace" : native ? layers[native.layer] : "No linked tool";
  return <li className={css.row}>
    <Icon size={18} aria-hidden="true"/>
    <div>
      <h3>{row.name}</h3>
      {row.description && <p dir="auto">{row.description}</p>}
    </div>
    <div className={css.where}>{destinations[target]}<small>{label}</small></div>
  </li>;
}

export function SkillLibrary({learningHref,classroomHref}) {
  const context=useContext(StudyHomeContext);
  const scope=context?.workspace;
  // A new workspace must never render the previous workspace's selection,
  // even for the first paint or when a slow request completes out of order.
  return <Collection key={JSON.stringify([scope])} {...{scope,learningHref,classroomHref}}/>;
}

function Collection({scope,learningHref,classroomHref}) {
  const [inventory,show]=useState(null);
  const [query,search]=useState("");
  const [target,select]=useState("");
  const [attempt,retry]=useState(0);
  useEffect(()=>{
    if(typeof scope!=="string") return;
    let active=true, generation=0;
    async function refresh(){
      const ticket=++generation;
      const current=()=>active && generation===ticket;
      show(null);
      try {
        const value=await gatewayGet("/skill-library?dt_workspace="+encodeURIComponent(scope));
        if(!current())return;
        if(value.scope?.id!==scope || value.scope.engine!=="tutor" || value.scope.kind!=="workspace")
          throw Error("Scope changed");
        const rows=value.skills.map(row=>({...row,description:skillDescription({
          source:row.native?.layer,description:row.description})}));
        const unavailable=value.engines.classroom?.httpStatus===404;
        const missing=Object.entries(value.engines)
          .filter(([id,state])=>state.status!=="ready" && !(id==="classroom" && unavailable))
          .map(([id])=>sources[id]);
        show({rows,missing,unavailable});
      } catch {
        if(current())show({rows:[],error:true,missing:[]});
      }
    }
    const resume=()=>{if(!document.hidden)void refresh();};
    void refresh();
    document.addEventListener("visibilitychange",resume);
    window.addEventListener("online",resume);
    window.addEventListener("pageshow",resume);
    return ()=>{
      active=false;
      document.removeEventListener("visibilitychange",resume);
      window.removeEventListener("online",resume);
      window.removeEventListener("pageshow",resume);
    };
  },[scope,attempt]);

  const needle=query.trim().toLocaleLowerCase();
  const rows=inventory?.rows.filter(row=>
    (!target || (row.native?.engine || "installed")===target) &&
    [row.name,row.description,row.native?.id].some(text=>text?.toLocaleLowerCase().includes(needle))) || [];
  const filters=Object.keys(destinations).filter(key=>key===target ||
    inventory?.rows.some(row=>(row.native?.engine || "installed")===key));
  return <section className={css.library} aria-labelledby="skills-title">
    <div className={css.head}>
      <h1 id="skills-title">Skills</h1>
      <a href={learningHref}><BookOpen size={16}/>Learning library</a>
      <a className={css.primary} href="/skill-chat?start=socratic">
        <Brain size={17}/>{scope ? "Start Socratic chat in General" : "Start Socratic chat"}
      </a>
    </div>
    <div className={"glass "+css.panel}>
      <div className={css.tools}>
        <label className={css.search}><Search size={16}/>
          <input type="search" aria-label="Search skills" placeholder="Search skills" value={query}
            onChange={event=>search(event.target.value)}/>
        </label>
        {(filters.length>1 || target) && <div className={css.filters} role="group" aria-label="Filter skills">
          {["",...filters].map(key=><button type="button" key={key} aria-pressed={target===key}
            onClick={()=>select(key)}>{destinations[key] || "All"}</button>)}
        </div>}
        <button type="button" title="Refresh skills" aria-label="Refresh skills"
          disabled={!inventory} onClick={()=>retry(n=>n+1)}><RefreshCw size={16}/></button>
      </div>
      <div className={css.caption}>
        <span role="status">{!inventory ? "Loading skills…" : inventory.error ? "Couldn’t load skills. Try refreshing." :
          rows.length+" "+(rows.length===1?"skill":"skills")}</span>
        <a href="/space/skills">Manage Chat skills <ArrowUpRight size={14}/></a>
        {inventory?.unavailable ? <small>Classroom skills are unavailable in this setup.</small> :
          <a href={classroomHref}>Manage Classroom skills <ArrowUpRight size={14}/></a>}
      </div>
      {inventory?.missing.length>0 && <p className={css.note} role="status">
        Some skills couldn’t load ({inventory.missing.join(", ")}). Refresh to try again.
      </p>}
      {rows.length>0 ? <ul aria-label="Skills" className={css.list}>
        {rows.map(row=><Entry key={row.id} row={row}/>)}
      </ul> : inventory && !inventory.error && !inventory.missing.length &&
        <p className={css.note}>{needle || target ? "No skills match this search." : "No skills in this workspace yet."}</p>}
    </div>
  </section>;
}
