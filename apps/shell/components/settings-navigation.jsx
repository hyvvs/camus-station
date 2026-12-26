"use client";
import { useEffect, useId, useState } from "react";
import { Search, X, Settings2, Plug, Bot, BookOpen, SlidersHorizontal, ChevronDown, FolderOpen, AudioLines, Wrench } from "lucide-react";
import { SETTINGS_ROUTES, settingsGroups, settingsHref } from "../lib/settings.mjs";
const icons={General:Settings2,"AI connections":Plug,Learning:BookOpen,"Knowledge & files":FolderOpen,"Media & web":AudioLines,"Agents & tools":Wrench,"Agent connections":Bot,System:SlidersHorizontal};
export function SettingsNavigation({ config, active:section, shell="", engine="shell", available, nativeSearch, notice, onNavigate }) {
  const [query,setQuery]=useState(""),[expanded,setExpanded]=useState(false);
  const [anchor,setAnchor]=useState("");
  useEffect(()=>{
    const sync=()=>setAnchor(location.hash);
    sync();
    window.addEventListener("hashchange",sync);
    return ()=>window.removeEventListener("hashchange",sync);
  },[section]);
  const active=section==="connections" && anchor==="#skill-permissions" ? "skill-permissions" : section;
  const sectionsId=useId();
  const groups=settingsGroups({query,engine,available,nativeSearch});
  const activeGroup=SETTINGS_ROUTES.find(row=>row.id===active)?.group;
  const [openGroup,setOpenGroup]=useState(activeGroup||"General");
  useEffect(()=>{if(activeGroup)setOpenGroup(activeGroup);},[active,activeGroup]);
  function go(event,row){
    if(event.button!==0 || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey)return;
    const href=settingsHref(row,config,shell,engine);
    if(onNavigate && onNavigate(row,href)===false)event.preventDefault();
    setExpanded(false);
  }
  return <nav className="workspace-settings-nav" aria-label="Settings categories" data-camus-settings-nav>
    <div className="settings-nav-heading"><strong>Settings</strong><button type="button" className="secondary-action settings-nav-toggle" aria-expanded={expanded} aria-controls={sectionsId} onClick={()=>setExpanded(!expanded)}>{expanded?"Hide sections":"Browse settings"}</button></div>
    {notice && <p className="settings-search-empty" role="status">{notice}</p>}
    <label className="settings-search"><Search size={15}/><input aria-label="Search all settings" placeholder="Search settings" value={query} onChange={event=>{setQuery(event.target.value);setExpanded(true);}}/>{query && <button type="button" aria-label="Clear settings search" onClick={()=>setQuery("")}><X size={14}/></button>}</label>
    <div id={sectionsId} className={"settings-nav-sections"+(expanded?" expanded":"")}>
      {groups.map(group=>{const Icon=icons[group.label],opened=!!query||openGroup===group.label,groupId=sectionsId+"-"+group.label.toLowerCase().replace(/[^a-z]+/g,"-");return <section key={group.label} data-settings-group={group.label} className={activeGroup===group.label?"contains-active":""}>
        <h2>{query?<span className="settings-group-search-label"><Icon size={16}/>{group.label}</span>:<button type="button" className="settings-group-toggle" aria-expanded={opened} aria-controls={groupId} aria-label={(opened?"Collapse ":"Expand ")+group.label} onClick={()=>setOpenGroup(opened?null:group.label)}><Icon size={16}/><span>{group.label}</span><ChevronDown size={14}/></button>}</h2>
        <div id={groupId} className="settings-group-links" hidden={!opened}>{group.entries.map(row=><a key={row.id} data-settings-id={row.id} data-tour={row.engine==="tutor"?"tour-nav-"+row.section:undefined} href={settingsHref(row,config,shell,engine)} onClick={event=>go(event,row)} aria-current={active===row.id?"page":undefined} className={active===row.id?"selected":""}><span>{row.label}</span></a>)}</div>
      </section>;})}
      {!groups.length && <p className="settings-search-empty" role="status">No settings found. Try another word.</p>}
    </div>
  </nav>;
}
