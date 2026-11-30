"use client";
import { useId, useState } from "react";
import { Search, X, Settings2, Plug, Palette, Bot, BookOpen, Presentation, SlidersHorizontal } from "lucide-react";
import { settingsGroups, settingsHref } from "../lib/settings.mjs";
const icons={Workspace:Settings2,"Models & services":Plug,"Learning & conversation":BookOpen,"Agents & tools":Bot,Classroom:Presentation,System:SlidersHorizontal};
export function SettingsNavigation({ config, active, shell="", engine="shell", available, nativeSearch, notice, onNavigate }) {
  const [query,setQuery]=useState(""),[expanded,setExpanded]=useState(false);
  const sectionsId=useId();
  const groups=settingsGroups({query,engine,available,nativeSearch});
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
      {groups.map(group=><section key={group.label}><h2>{group.label}</h2>{group.entries.map(row=>{const Icon=row.section==="appearance"?Palette:icons[group.label];return <a key={row.id} data-settings-id={row.id} data-tour={row.engine==="tutor"?"tour-nav-"+row.section:undefined} href={settingsHref(row,config,shell,engine)} onClick={event=>go(event,row)} aria-current={active===row.id?"page":undefined} className={active===row.id?"selected":""}><Icon size={16}/><span>{row.label}</span></a>;})}</section>)}
      {!groups.length && <p className="settings-search-empty" role="status">No settings found. Try another word.</p>}
    </div>
  </nav>;
}
