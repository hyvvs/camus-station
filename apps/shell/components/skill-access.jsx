"use client";
import {watchWorkspace} from "../lib/skill-history.mjs";

import {useEffect, useRef, useState} from "react";
import {ShieldCheck} from "lucide-react";
import {StudyOptions} from "../components/study-options.jsx";
import {studyPrompt} from "../lib/skill-launch.mjs";
import {gatewayPost} from "../lib/gateway.mjs";
import css from "./skill-access.module.css";

const labels = {
  network:"Access the network", exec:"Run commands in isolation",
  "workspace-read":"Read approved workspace files", "workspace-write":"Save workspace files",
  mcp:"Use connected tools"
};
const workerOperations = {
  "workspace-write":"Saving files and cards", "workspace-read":"Reading files",
  network:"Network access", exec:"Isolated commands", mcp:"Connected tools"
};
const confirmation = {
  "pause-operation":"Stop delegated skills that need this operation at their next permission check? Saved work and individual decisions stay in place.",
  "resume-operation":"Restore the existing permission rules? Interrupted jobs still need a new request.",
  "trust-source":"Pre-approve reviewed capabilities from this verified source in General, including scheduled work? Individual blocks still apply.",
  "remove-trust":"Remove this source’s automatic approval? Separate explicit permissions remain in effect.",
  "reset-agents":"Clear agent-specific approvals and refusals in General? Existing skill and source permissions will still apply.",
  "worker-allow":"Allow this worker to use this version when selected? Its instructions go to the chosen model for that task. No extra tools, channels or scheduled access.",
  "card-allow":"Allow this worker to create a private review card only when you choose it for a question? It saves just the final answer in Skills. It cannot read other cards, attachments or chat history.",
  "save-allow":"Let this Partner skill save a copy of the final text in Skills only when you choose Save answer? No chat history, attachments or access to other files.",
  "channel-allow":"Allow Socratic questions from your linked accounts on this service? Only direct messages can use this selection. The question goes through the channel and the chosen model.",
  "channel-save":"Let this channel save the final text in your personal Skills library for questions marked Save answer? Groups, attachments and chat history are excluded.",
  "worker-revoke":"Withdraw access for this worker? New and resumed requests must use a fresh selection. Already delivered text stays in place.",
  "allow-guidance":"Use these instructions when selected in Chat or Classroom? The text goes to your chosen model. This grants no extra tools or scheduled access.",
  "agent-always":"Allow this agent chain to use this version in General for the run type shown?",
  "agent-block":"Block this agent chain for this version in General?",
  "trust-all":"Trust all reviewed skills in General, including future versions and scheduled runs? Explicit blocks still apply.",
  "always-allow":"Allow this version across General, including scheduled runs?",
  revoke:"Block this version in every chat and scheduled run in General? Saved work stays in place.",
  reset:"Remove the workspace decision? Starter and trust settings will apply again."
};

function status(row) {
  if (!row.enabled) return "Disabled";
  if (row.workspace===false) return "Blocked in General";
  if (row.chatChoice===false) return "Blocked here";
  if (row.status==="ask") return "Needs approval";
  if (row.workspace===true) return "Allowed in General";
  if (row.chatChoice===true) return "Allowed here";
  if (row.starter) return "Approved starter";
  return row.capabilities.length ? "Trusted" : "Instructions only";
}

const channels={telegram:"Telegram",slack:"Slack",mattermost:"Mattermost",
  feishu:"Feishu",napcat:"NapCat",whatsapp:"WhatsApp",zulip:"Zulip",
  msteams:"Teams",wecom:"WeCom",qq:"QQ",dingtalk:"DingTalk"};

function WorkerAccess({workers=[],skillId,busy,onSwitch,children}){
  const [selected,select]=useState("");
  const available=workers.filter(item=>item.skillId===skillId && !item.blocked && !item.savesFor);
  const external=available.filter(item=>channels[item.worker]);
  const active=external.some(item=>item.worker===selected)?selected:"";
  const count=external.filter(item=>item.approved).length;
  return <>
    {available.filter(item=>!channels[item.worker]).map(children)}
    {external.length>0 && <div className={css.channels}>
      <label>Messaging channels
        <select value={active} disabled={busy}
          onChange={event=>{onSwitch();select(event.target.value);}}>
          <option value="">Choose a channel · {count} allowed</option>
          {external.map(item=><option key={item.worker} value={item.worker}>
            {channels[item.worker]} · {item.approved?"Allowed":"Off"}
          </option>)}
        </select>
      </label>
      {/* Keep unsent questions mounted while changing channels. */}
      {external.map(item=><div key={item.worker} hidden={item.worker!==active}>{children(item)}</div>)}
    </div>}
  </>;
}

function PartnerStart({id,saveId,cardId,channel}){
  const [operation,choose]=useState("");
  const target=channel?"a direct message to your linked "+channel+" bot":"a private Partner chat in General";
  const [topic,edit]=useState(""), [result,notify]=useState("");
  const [fields,configure]=useState({});
  const prompt=studyPrompt(topic,fields);
  useEffect(()=>{choose("");notify("");},[id,cardId,saveId]);
  const message="@"+((operation==="answer"?saveId:operation==="card"?cardId:null) || id)+" "+prompt.text.replaceAll("\n"," · ");
  async function copy(){
    try{await navigator.clipboard.writeText(message);notify("Copied. Paste into "+target+".");}
    catch{notify("Select and copy the message below.");}
  }
  return <details className={css.start}>
    <summary>{channel?"Prepare a "+channel+" question":"Prepare a Partner question"}</summary>
    <p>For one message in {target}. Nothing is sent here.</p>
    {saveId && <div className={css.actions}><label><input type="checkbox" checked={operation==="answer"}
      onChange={event=>{choose(event.target.checked?"answer":"");notify("");}}/> Save answer in Skills</label></div>}
    {cardId && <div className={css.actions}><label><input type="checkbox" checked={operation==="card"}
      onChange={event=>{choose(event.target.checked?"card":"");notify("");}}/> Make a private review card</label></div>}
    <label>{channel?channel+" question":"Question"}<input value={topic} maxLength={1500} dir="auto"
      onChange={event=>{edit(event.target.value);notify("");}}/></label>
    <StudyOptions fields={fields} prompt={prompt} change={value=>{configure(value);notify("");}}/>
    {prompt.error && <p role="alert">{prompt.error}</p>}
    {prompt.text && <>
      <div className={css.actions}><button type="button" onClick={copy}>Copy message</button>
        {result && <span role="status">{result}</span>}</div>
      <code tabIndex={0}>{message}</code>
    </>}
  </details>;
}

export function SkillAccess({chatId=null, inline=false, expanded=false, onSaved, revision=""}) {
  const panel=useRef(null);
  const [open,setOpen]=useState(expanded),[attempt,reload]=useState(0);
  const [review,show]=useState(null),[pending,confirm]=useState(null);
  const [busy,working]=useState(false),[error,warn]=useState(""),[note,announce]=useState("");
  const generation=useRef(0),writing=useRef(false),shown=useRef(null);

  useEffect(()=>{
    if(inline) return;
    function anchor(){
      if(location.hash!=="#skill-permissions")return;
      setOpen(true);
      requestAnimationFrame(()=>panel.current?.scrollIntoView({block:"start"}));
    }
    anchor();
    window.addEventListener("hashchange",anchor);
    return ()=>window.removeEventListener("hashchange",anchor);
  },[inline]);

  useEffect(()=>{
    if(!open)return;
    confirm(null);warn("");show(null);shown.current=null;
    const stop=watchWorkspace(async signal=>{
      if(writing.current)return;
      const ticket=++generation.current;
      const value=await gatewayPost("/skill-library/permissions/review",{chatId},false,signal);
      if(signal.aborted || ticket!==generation.current)return;
      if(shown.current!==value.review){confirm(null);announce("");}
      shown.current=value.review;
      show(value);warn("");
    },()=>{
      generation.current++;
      shown.current=null;confirm(null);announce("");show(null);warn("Couldn’t load skill permissions.");
    },{shared:true,skills:true});
    return ()=>{generation.current++;stop();};
  },[open,attempt,chatId,revision]);

  async function save(decision,skillId=null) {
    if(!review||busy)return;
    if(confirmation[decision] && (pending?.decision!==decision || pending?.skillId!==skillId)){
      confirm({decision,skillId});announce("");return;
    }
    const ticket=++generation.current;
    writing.current=true;confirm(null);warn("");announce("");working(true);
    try {
      const updated=await gatewayPost("/skill-library/permissions/decide",{
        chatId,skillId:skillId==="" ? null : skillId,decision:({"worker-allow":"always-allow","card-allow":"always-allow","save-allow":"always-allow","channel-allow":"always-allow","channel-save":"always-allow","worker-revoke":"revoke","allow-guidance":"always-allow","agent-always":"always-allow","agent-block":"revoke"})[decision] || decision,review:review.review
      });
      if(ticket===generation.current){
        shown.current=updated.review;show(updated);announce("Permission saved.");onSaved?.(updated);
      }
      window.dispatchEvent(new Event("camus:skills-changed"));
      window.dispatchEvent(new CustomEvent("camus:permissions-changed",{detail:panel.current}));
    } catch (e) {
      if(ticket===generation.current){
        show(null);
        warn(e.status===409?"Access or the installed version changed. Review it again.":"Couldn’t confirm the change. Check the saved permissions.");
      }
    } finally {writing.current=false;working(false);}
  }
  const action=(id,label,skillId=null,text=label)=><button type="button" disabled={busy}
    aria-label={text===label?undefined:label} onClick={()=>save(id,skillId)}>{text}</button>;
  const ask=skillId=>pending && pending.skillId===skillId && <div className={css.confirm}>
    <p>{confirmation[pending.decision]}</p>
    <div className={css.actions}>
      <button type="button" onClick={()=>confirm(null)}>Cancel</button>
      {action(pending.decision,"Confirm",skillId)}
    </div>
  </div>;
  return <details ref={panel} id={inline?undefined:"skill-permissions"}
    className={css.access+" "+(inline?css.inline:"")} open={open}
    onToggle={event=>{
      if(event.target!==panel.current)return;
      setOpen(event.currentTarget.open);confirm(null);
      if(!event.currentTarget.open){show(null);announce("");}
    }}>
    <summary><ShieldCheck size={16}/>Skill permissions</summary>
    {open && <div className={css.content}>
      {error && <div role="alert">{error} <button type="button" onClick={()=>reload(v=>v+1)}>Refresh permissions</button></div>}
      {!error && !review && <p role="status">Checking access…</p>}
      {review && <>
        {!inline && <div className={css.setting}>
          <div><strong>{review.trustAll?"Trust all skills":"Ask once per skill"}</strong>
            <p>General workspace · Reviewed packages only. Personal instructions can’t grant tools or file access.</p></div>
          {review.trustAll?action("ask","Ask once per skill"):action("trust-all","Trust all skills")}
          {ask(null)}
        </div>}
        {!inline && review.pausedOperations && <details className={css.advanced}>
          <summary>Worker operations{review.pausedOperations.length ? " · "+review.pausedOperations.length+" paused" : ""}</summary>
          <p>Pause delegated skills in General, including scheduled work. These controls can only restrict existing permissions.</p>
          {Object.entries(workerOperations).map(([key,title])=>{
            const paused=review.pausedOperations.includes(key);
            return <div key={key}>
              <div className={css.setting}>
                <span>{title}{paused?" · Paused":""}</span>
                {action(paused?"resume-operation":"pause-operation",paused?"Resume":"Pause",key)}
              </div>
              {ask(key)}
            </div>;
          })}
        </details>}
        {review.requests.map(row=><div key={row.token} className={css.entry}>
          <div className={css.title}>
            <strong><bdi>{row.agent==="chat-reminder" && row.engine==="tutor" && row.schedule ? "Chat reminder" : row.agent}</bdi> · <bdi>{row.name}</bdi></strong>
            <span>{row.status==="ask"?"Needs approval":row.status==="approved"?"Approved":"Blocked"}</span>
          </div>
          <p>{row.engine==="tutor"?"Chat":"Classroom"} · {row.schedule?"Scheduled · "+row.schedule:"Interactive"}
            {row.parents.length>0 && <> · Requested by <bdi>{row.parents.join(" → ")}</bdi></>}</p>
          <details className={css.version}><summary>{row.skillId} · {row.versionRef.split(":").at(-1).slice(0,12)}</summary>
            <code>{row.versionRef}</code>{row.source && <p dir="auto">{row.source}</p>}
          </details>
          <p>{row.capabilities.length ? row.capabilities.map(key=>labels[key]).join(" · ") : "Instructions only. No tool or file permissions."}</p>
          <p>{row.blocked?"Review the skill block first.":row.workspace===false?"This assignment is blocked in General.":
            row.status==="approved" && row.admitted?"Revoking access stops this assignment at its next check.":
            row.status==="approved"?"Approved for the next run.":row.schedule?"This schedule needs workspace approval.":
            "Allow covers this agent chain in the requesting conversation."}</p>
          <div className={css.actions}>
            {!row.blocked && row.workspace!==false && row.status!=="approved" && !row.schedule &&
              action("allow","Allow",row.token)}
            {!row.blocked && row.workspace!==false && row.status!=="approved" &&
              action("agent-always","Always allow",row.token)}
            {!row.blocked && row.workspace!==false && row.status!=="denied" &&
              action("not-now",row.status==="approved"?"Block in this chat":"Not now",row.token)}
            {!inline && row.workspace!==false && action("agent-block","Revoke agent access",row.token)}
            {!inline && row.workspace!==null && action("reset","Use default access",row.token)}
          </div>
          {ask(row.token)}
        </div>)}
        {review.packages.map(row=><div key={row.skillId} className={css.entry}>
          <div className={css.title}><strong dir="auto">{row.name}</strong><span>{status(row)}</span></div>
          <details className={css.version}>
            <summary>{chatId?"This chat":"General"} · Version {row.versionRef.split(":").at(-1).slice(0,12)}</summary>
            <code>{row.versionRef}</code>
          </details>
          <p>{row.guidance?"Use by selection in Chat and Classroom. No scheduled runs.":chatId ? "Chat assistant · Allow applies only to this conversation." : "Chat assistant and scheduled reminders in General."}</p>
          <p>{row.capabilities.length ? row.capabilities.map(key=>labels[key]).join(" · ") :
            "Instructions only. No extra tool permissions."}</p>
          {row.enabled && !row.guidance && <p>{row.scheduled==="denied" ? "Scheduled runs are blocked." : row.scheduled==="approved" ?
            "Scheduled runs are allowed." : "Scheduled runs need workspace approval."}</p>}
          <div className={css.actions}>
            {row.enabled && row.guidance && row.workspace==null && action("allow-guidance","Allow instructions",row.skillId)}
            {chatId && row.enabled && row.workspace!==false && row.status!=="approved" &&
              action("allow","Allow",row.skillId)}
            {row.enabled && row.workspace!==true && (!chatId || row.workspace!==false) && row.capabilities.length>0 &&
              action("always-allow","Always allow",row.skillId)}
            {chatId && row.enabled && row.workspace!==false && row.chatChoice!==false &&
              action("not-now",row.status==="ask"?"Not now":"Block in this chat",row.skillId)}
            {!chatId && row.workspace!==null &&
              action("reset",row.workspace===false?"Restore default access":"Use default access",row.skillId)}
            {!chatId && row.workspace!==false && action("revoke","Revoke access",row.skillId)}
            {chatId && row.workspace===false && <a href="/skills#skill-permissions">Review workspace access</a>}
          </div>
          {ask(row.skillId)}
          <WorkerAccess workers={review.workers} skillId={row.skillId} busy={busy} onSwitch={()=>confirm(null)}>{item=>{
            const channel=channels[item.worker];
            const linked=review.workers.filter(option=>option.savesFor===item.worker && option.skillId===row.skillId);
            const writer=linked.find(option=>option.operation!=="card");
            const card=linked.find(option=>option.operation==="card");
            const label=channel || (item.worker==="classroom"?"Classroom":"private Partners");
            const suffix=channel?" from "+channel:"";
            const permission=(id,text,token)=>action(id,text,token,channel ? text.split(" ")[0] : text);
            return <div key={item.token} className={css.worker}>
              <div className={css.setting}>
                <span>{channel?"Direct messages":item.worker==="partner"?"Private Partners":label} · {item.approved?"Allowed":"Off"}</span>
                {item.approved ? permission("worker-revoke","Revoke for "+label,item.token) :
                  permission(channel?"channel-allow":"worker-allow","Allow in "+label,item.token)}
              </div>
              {ask(item.token)}
              {channel && !item.approved && <p>Linked accounts only</p>}
              {writer && <>
                <div className={css.setting}>
                  <span>{channel?"Save answers":"Save requested answers"} · {writer.approved?"Allowed":"Off"}</span>
                  {writer.approved ? permission("worker-revoke","Revoke saving"+suffix,writer.token) :
                    permission(channel?"channel-save":"save-allow","Allow saving"+suffix,writer.token)}
                </div>
                {ask(writer.token)}
              </>}
              {card && <>
                <div className={css.setting}>
                  <span>{channel?"Review cards":"Create review cards"} · {card.approved?"Allowed":"Off"}</span>
                  {card.approved ? permission("worker-revoke","Revoke cards"+suffix,card.token) :
                    permission("card-allow","Allow cards"+suffix,card.token)}
                </div>
                {ask(card.token)}
              </>}
              {item.approved && (item.worker==="classroom" ?
                <p>Choose Socratic tutor in the Classroom skill menu for your next lesson.</p> :
                <PartnerStart key={item.id} id={item.id} channel={channel} saveId={writer?.id} cardId={card?.id}/>)}
            </div>;
          }}</WorkerAccess>
        </div>)}
        {!inline && <details className={css.advanced}>
          <summary>Trusted sources and agents</summary>
          <p>Only verified sources are eligible. Trust skips permission prompts for reviewed capabilities. It never installs or updates a package.</p>
          {!review.sources.length && <p>No verified sources yet.</p>}
          {review.sources.map(row=><div className={css.entry} key={row.token}>
            <strong dir="auto">{row.source}</strong>
            <div className={css.actions}>
              {row.trusted?action("remove-trust","Remove trust",row.token):action("trust-source","Trust source",row.token)}
            </div>
            {ask(row.token)}
          </div>)}
          <div className={css.actions}>{action("reset-agents","Reset agent decisions","")}</div>
          {ask("")}
        </details>}
        {!review.packages.length && !review.requests.length && <p>{inline?"No matching reviewed version. Check Skills before launching.":
          "No packages with reviewed permissions in General yet."}</p>}
      </>}
      <span role="status">{note}</span>
      {review && <div className={css.actions}><button type="button" disabled={busy}
        onClick={()=>{announce("");reload(v=>v+1);}}>Refresh requests</button></div>}
    </div>}
  </details>;
}
