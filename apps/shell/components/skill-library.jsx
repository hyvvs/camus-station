"use client";

import {keepCreation,savedCreation,keepReview,savedReview,beginSwitch,finishSwitch,switchResults} from "../lib/skill-recovery.mjs";
import {useContext, useEffect, useLayoutEffect, useRef, useState} from "react";
import {ArrowUpRight, BookOpen, Brain, MessageCircle, Presentation, RefreshCw, Search, Shapes} from "lucide-react";
import {StudyHomeContext} from "./frame-boundary.jsx";
import {OriginalHistory} from "./skill-history.jsx";
import {watchWorkspace} from "../lib/skill-history.mjs";
import {GeneratedLinks,WorkspaceHistoryContext} from "./skill-artifacts.jsx";
import {SaveCopy,SavedItems,downloadText,saveMarkdown} from "./saved-skills.jsx";
import PackageImport,{PackExport,PackageActions,ChangedActions,FolderChange} from "./skill-import.jsx";
import {gatewayGet,gatewayPost} from "../lib/gateway.mjs";
import {skillDescription} from "../continuous/brand-prose.cjs";
import css from "./skill-library.module.css";
import {SkillAccess} from "./skill-access.jsx";
import {copyPairs,describeSkill,matchesSkill,purposes,skillOrigins,withRuntime} from "../lib/skill-discovery.mjs";

import {draftChats,draftMessages,draftExcerpt,exportReplies,readSkill,serializeSkill,versionDraft,nextVersionHandle} from "../lib/personal-skill-file.mjs";

const layers={workspace:"Workspace", account:"Personal", user:"Personal", admin:"Shared", builtin:"Built in"};
const destinations={tutor:"Chat", classroom:"Classroom", installed:"Installed"};
const sources={...destinations,personal:"Personal skills",starterBinding:"Socratic tutor"};

function ChatExcerpt({choose,cancel}){
  const [offset,page]=useState(0),[chat,open]=useState(null);
  const [data,show]=useState(null),[indices,select]=useState([]);
  const [error,warn]=useState("");
  useEffect(()=>{
    const controller=new AbortController();
    const path=chat ? "/sessions/"+chat.id+"?dt_workspace=" :
      "/sessions?limit=32&offset="+offset+"&dt_workspace=";
    show(null);warn("");select([]);
    (async()=>{
      try{
        const response=await fetch("/native/tutor/api"+path,{signal:controller.signal,
          credentials:"same-origin",cache:"no-store",redirect:"error"});
        if(!response.ok)throw Error();
        const body=await response.json();
        if(!controller.signal.aborted)show(chat ? {messages:draftMessages(body,chat.id)} :
          {rows:draftChats(body),more:body.sessions.length===32});
      }catch{
        if(!controller.signal.aborted)warn("Couldn’t open this selection. Reopen Chat and try again.");
      }
    })();
    return ()=>controller.abort();
  },[chat,offset]);
  const selectedText=indices.filter(i=>data?.messages?.[i]?.text);
  const hasReplies=selectedText.some(i=>data.messages[i].role==="assistant");
  function useText(){
    try{choose(draftExcerpt(data.messages,indices));}catch(e){warn(e.message);}
  }
  return <section className={css.excerpt} aria-label="Choose from Chat">
    <strong dir="auto">{chat?.title || "Chats in General"}</strong>
    <p>{chat ? "Choose only the instructions you want to reuse. Remove private details before installing." :
      "Choose a conversation to see its messages. Your draft stays here."}</p>
    {!data && !error && <p role="status">Loading…</p>}
    {data && <div className={css.excerptList}>
      {data.rows?.map(row=><button type="button" key={row.id} dir="auto" onClick={()=>open(row)}>{row.title}</button>)}
      {!chat && !data.rows?.length && <p>No saved chats on this page.</p>}
      {data.messages?.map((row,i)=><label key={i}>
        <input type="checkbox" checked={indices.includes(i)} onChange={event=>{
          warn("");select(event.target.checked?[...indices,i]:indices.filter(n=>n!==i));
        }}/>
        <span><strong>{row.role==="assistant"?"Assistant":"You"}</strong><br/><bdi>{row.text}</bdi>{!!row.generated?.length && <small> · Generated attachments ({row.generated.length})</small>}</span>
      </label>)}
      {chat && !data.messages?.length && <p>No messages to reuse in this chat.</p>}
    </div>}
    {chat && data?.messages && <GeneratedLinks key={chat.id} chat={chat} messages={data.messages} indices={indices} Save={SaveCopy}/>}
    {error && <p role="alert">{error}</p>}
    <div className={css.actions}>
      <button type="button" onClick={cancel}>Cancel selection</button>
      {chat ? <>
        <button type="button" onClick={()=>open(null)}>Back to chats</button>
        {hasReplies && <button type="button" onClick={()=>{
          try{downloadText(exportReplies(data.messages,indices),"camus-replies.txt");}
          catch(e){warn(e.message);}
        }}>Download selected replies</button>}
        {hasReplies &&
          <SaveCopy key={indices.join(",")} label="Save selected replies"
            read={()=>({kind:"replies",text:exportReplies(data.messages,indices)})}/>}

        <button type="button" className={css.primary} disabled={!selectedText.length} onClick={useText}>Use selected text</button>
      </> : <>
        {offset>0 && <button type="button" onClick={()=>page(offset-32)}>Newer chats</button>}
        {data?.more && <button type="button" onClick={()=>page(offset+32)}>Older chats</button>}
      </>}
    </div>
  </section>;
}

function Trial({instructions,available,record,full}){
  const [engine,choose]=useState("tutor"),[question,ask]=useState("");
  const [review,check]=useState(null), [error,warn]=useState(""), [running,work]=useState(false);
  const request=useRef(null);
  function cancel(){
    request.current?.abort();request.current=null;
    work(false);check(null);warn("");
  }
  useEffect(()=>{
    cancel();
    return ()=>{request.current?.abort();request.current=null;};
  },[instructions,question,engine]);
  const ready=available(engine);
  const reviewed=review && review.instructions===instructions && review.engine===engine && review.question===question;
  async function send(){
    if(request.current || !ready || full)return;
    const controller=request.current=new AbortController();
    const data={instructions,engine,question};
    work(true);warn("");
    try{
      const response=await gatewayPost("/skill-library/trial/"+(reviewed?"run":"review"),
        reviewed?{...data,review:review.review}:data,false,controller.signal);
      if(controller.signal.aborted)return;
      if(!reviewed)check({...response,...data});
      else{
        record({...data,model:review.model,provider:review.provider,answer:response.answer});
        check(null);
      }
    }catch(e){
      if(!controller.signal.aborted){check(null);warn(e.status?e.message:"Couldn’t finish the trial. Check the connection.");}
    }finally{
      if(request.current===controller){request.current=null;work(false);}
    }
  }
  return <section aria-label="Model trial">
    <p>One question with the draft instructions above. No tools, files, chat history or learner profile. The provider may retain the request.</p>
    <div className={css.actions}>
      {Object.keys(destinations).slice(0,2).map(key=>
        <button type="button" key={key} aria-pressed={key===engine} disabled={running || !available(key)}
          onClick={()=>choose(key)}>{destinations[key]} model</button>)}
    </div>
    <label>Trial question<textarea dir="auto" rows={2} maxLength={2000} value={question} disabled={running}
      onChange={event=>ask(event.target.value)}/></label>
    {reviewed && <p role="status">Send the instructions and question to <bdi>{review.provider} · {review.model}</bdi>?
      This uses your plan or provider credits. Stopping a sent request may still count.</p>}
    {error && <p role="alert">{error}</p>}
    {full && <p>Download and clear a result before starting another trial.</p>}
    <div className={css.actions}>
      {(running || reviewed) && <button type="button" onClick={cancel}>{running?"Stop trial":"Cancel trial"}</button>}
      <button type="button" className={css.primary} disabled={running || full || !ready || !question.trim() || !instructions.trim()}
        onClick={send}>{running?"Working…":reviewed?"Run once":"Review trial"}</button>
    </div>
  </section>;
}

function DraftTrials({visible,values,unavailable,restore,disabled,history,update}){
  const [open,toggle]=useState(false);
  const [removing,remove]=useState(null);
  const full=history.length>=12;
  const {instructions,handle,description}=values;
  const same=row=>row.instructions===instructions && row.handle===handle && row.description===description;
  function save(result){
    if(full)return;
    update(old=>[{handle,description,instructions,...result,id:crypto.randomUUID()},...old]);
    remove(null);
  }
  return <details className={css.excerpt} onToggle={e=>{
    if(e.currentTarget===e.target)toggle(e.currentTarget.open);
  }}>
    <summary>Trials and draft history{history.length?" · "+history.length:""}</summary>
    {visible && open && <>
      <p>Checkpoints and trials clear on refresh. Save a version or answer to keep it in Skills.</p>
      <div className={css.actions}>
        <button type="button" disabled={disabled || full || !instructions.trim() || history.some(same)}
          onClick={()=>save({})}>Save checkpoint</button>
        <SaveCopy label="Save version" key={JSON.stringify([handle,description,instructions])}
          disabled={disabled || !handle.trim() || !description.trim() || !instructions.trim()}
          read={()=>({kind:"version",handle:"my-"+handle.trim(),description,instructions})}/>
      </div>
      {instructions.trim() && !disabled && <Trial instructions={instructions} available={key=>!unavailable(key)}
        record={save} full={full}/>}
      {history.length>0 && <div className={css.history}>
        {history.map((row,index)=><details key={row.id} open={index===0}>
          <summary>{row.answer?"Trial":"Checkpoint"} {history.length-index} · <bdi>{row.handle?"my-"+row.handle:"Untitled"}</bdi>
            {same(row)?" · Current text":""}</summary>
          {row.answer && <>
            <p>{destinations[row.engine]} · <bdi>{row.provider} · {row.model}</bdi></p>
            <strong dir="auto">{row.question}</strong>
            <pre tabIndex={0} dir="auto">{row.answer}</pre>
          </>}
          <p dir="auto">{row.description}</p>
          <details><summary>Saved instructions</summary><pre tabIndex={0} dir="auto">{row.instructions}</pre></details>
          <div className={css.actions}>
            <button type="button" disabled={same(row) || disabled} onClick={()=>restore({
              instructions:row.instructions,handle:row.handle,description:row.description
            })}>Restore draft</button>
            <button type="button" onClick={()=>downloadText(row.instructions,"camus-instructions.txt")}>Download text</button>
            {row.answer && <button type="button" onClick={()=>downloadText(row.question+"\n\n"+row.answer+"\n",
              "camus-trial.txt")}>Download result</button>}
            {row.answer && <SaveCopy label="Save answer" read={()=>({kind:row.engine,text:row.answer})}/>}
            {row.answer && <details>
              <summary>Keep full trial</summary>
              <p>Save the instructions, question, answer, model and provider in your private history.</p>
              <SaveCopy label="Save full trial" read={()=>({kind:"trial",engine:row.engine,provider:row.provider,
                model:row.model,instructions:row.instructions,question:row.question,text:row.answer})}/>
            </details>}

            {removing===row.id ? <>
              <button type="button" onClick={()=>remove(null)}>Keep</button>
              <button type="button" onClick={()=>{update(old=>old.filter(item=>item.id!==row.id));remove(null);}}>Confirm clear</button>
            </> : <button type="button" onClick={()=>remove(row.id)}>Clear entry</button>}
          </div>
        </details>)}
      </div>}
    </>}
  </details>;
}

function readReviewedCopy(row){
  return gatewayPost("/skill-library/export",{engine:row.native.engine,
    id:row.targets ? row.nativeRowId : row.id,review:row.versionRef});
}

function CompareTransfer({handle,values,rows,fork}){
  const [open,toggle]=useState(false),[data,set]=useState(null);
  const next=nextVersionHandle(handle,rows);
  useEffect(()=>{
    if(!open)return;
    return watchWorkspace(async signal=>{
      const copies=await gatewayPost("/skill-library/compare-transfer",{handle},false,signal);
      if(!signal.aborted)set(copies);
    },()=>set(false));
  },[handle,open]);
  function local(engine){
    const copy=data[engine],title=destinations[engine];
    if(copy.status!=="present")return <div key={engine}><strong>{title}</strong>
      <p>{copy.status==="absent"?"No copy found.":"Couldn’t check this copy."}</p></div>;
    const changes=[copy.title!==handle && "title",copy.description!==values.description && "description",
      copy.instructions!==values.instructions && "instructions"].filter(Boolean);
    return <div key={engine}>
      <strong>{title}</strong> · <small>{copy.versionRef.slice(7,19)}</small>
      <p>{changes.length?"Different "+changes.join(", "):"Matches this draft"}</p>
      {changes.length>0 && <>
        {copy.title!==handle && <bdi>{copy.title}</bdi>}
        <p dir="auto">{copy.description}</p>
        <pre className={css.instructions} tabIndex={0} dir="auto">{copy.instructions}</pre>
      </>}
    </div>;
  }
  return <section className={css.excerpt} aria-label="Compare imported skill">
    <strong>/{handle} is already in your library</strong>
    <p>Keep this draft under a new handle or reuse a matching copy. Existing instructions and permissions stay in place.</p>
    <div className={css.actions}>
      <button type="button" onClick={()=>{set(null);toggle(!open);}}>{open?"Close comparison":"Compare local copies"}</button>
      <button type="button" className={css.primary} onClick={()=>fork(next)}>Keep both as /my-{next}</button>
    </div>
    {open && (data?<div className={css.comparison}>
      <div><strong>This draft</strong>
        <p dir="auto">{values.description}</p>
        <pre className={css.instructions} tabIndex={0} dir="auto">{values.instructions}</pre>
      </div>
      {["tutor","classroom"].map(local)}
    </div>:<p role="status">{data===null?"Checking copies…":"Copies are unavailable. Reopen the comparison to retry."}</p>)}
  </section>;
}

const emptyCreation=()=>({handle:"",description:"",instructions:"",destinations:[]});

function PersonalSkill({inventory,onDone,onRefresh,visible,importing,history,update,add}) {
  const [base,compare]=useState(null);
  const copies=(inventory?.rows || []).filter(row=>row.review==="personal-instructions" &&
    !row.package && row.native && row.availability.tutor!=="workspace-disabled");
  const [source,pick]=useState(false);
  useEffect(()=>{if(!visible)pick(false);},[visible]);
  const [values,set]=useState(emptyCreation);
  const scope=inventory?.draftContext;
  const loaded=useRef(null);
  const [keep,retain]=useState(true),[recovered,restore]=useState(false);
  const [incomplete,interrupted]=useState(false),[storageError,storageFailed]=useState(false);
  useLayoutEffect(()=>{
    if(!scope || loaded.current===scope)return;
    const replaced=!!loaded.current;
    loaded.current=scope;
    if(replaced){
      set(emptyCreation());stage(null);preview(null);compare(null);pick(false);
      restore(false);interrupted(false);retain(true);
    }
    try{
      const previous=savedCreation(scope);
      if(previous){
        // A first inventory can arrive after someone started typing offline.
        // Leave those edits in place and use the existing replacement choice.
        if(!replaced && (values.handle || values.description || values.instructions || values.destinations.length)){
          stage({...previous.values,recovered:true,installing:previous.installing});
        }else{
          set(previous.values);restore(true);interrupted(previous.installing);
        }
      }
    }catch{storageFailed(true);}
  },[scope]);
  function saveTab(next,enabled,installing=false){
    if(!scope && !loaded.current)return;
    try{keepCreation(scope || loaded.current,enabled?next:null,installing);storageFailed(false);}
    catch{storageFailed(true);}
  }
  const [busy,work]=useState(false);
  const [review,preview]=useState(null);
  const [error,warn]=useState("");
  const actions=useRef(null);
  const [pending,stage]=useState(null);
  function propose(draft){
    pick(false); preview(null);warn("");
    if(values.handle || values.instructions || values.description || values.destinations.length)stage(draft);
    else accept(draft);
  }
  async function revise(row){
    if(busy)return;
    work(true);warn("");
    try{
      const skill=await readReviewedCopy(row);
      propose(versionDraft(skill,row,inventory.rows));
    } catch {warn("Couldn’t open this version. Refresh Skills to check the original.");}
    finally {work(false);}
  }
  function accept({original,privateSource,recovered:earlier,installing,...file}){
    compare(original || null);
    const next={...file,destinations:earlier?file.destinations:[]};
    const enabled=keep && !original && !privateSource;
    set(next);retain(enabled);saveTab(next,enabled,!!installing);restore(!!earlier);interrupted(!!installing);
    stage(null);
    preview(null);
    warn("");
  }
  async function load(event){
    const file=event.target.files?.[0];
    if(!file || busy)return;
    event.target.value="";
    work(true);preview(null);warn("");stage(null);
    try {
      propose(await readSkill(file));
    } catch(e) {warn(e.message);}
    finally {work(false);}
  }
  useEffect(()=>{
    if(!review && !error)return;
    const element=actions.current;
    const reveal=()=>{
      // Leave space for the floating navigation, including after a phone rotation.
      const bounds=element.getBoundingClientRect();
      if(bounds.top<80 || bounds.bottom>window.innerHeight-100){
        element.scrollIntoView({block:"center",behavior:"instant"});
      }
    };
    reveal();
    window.addEventListener("resize",reveal);
    return ()=>window.removeEventListener("resize",reveal);
  },[review,error]);
  const input=(key,value)=>{
    const next={...values,[key]:value};
    set(next);saveTab(next,keep);restore(false);interrupted(false);
    preview(null);
    warn("");
  };
  const handle="my-"+values.handle.trim();
  const collision=inventory?.rows?.some(row=>[row.name,row.handle,row.native?.id].includes(handle));
  const unavailable=key=>!inventory || inventory.error || inventory.missing.includes(destinations[key]) ||
    (key==="classroom" && inventory.unavailable);
  async function submit(event){
    event.preventDefault();
    if(busy || pending || source)return;
    warn("");
    work(true);
    try {
      const body={...values,handle:"my-"+values.handle.trim()};
      if(base && base.handle===body.handle){
        warn("Choose a different handle to keep the original version.");
        return;
      }
      if(!review) {
        preview(await gatewayPost("/skill-library/review",body));
        return;
      }
      saveTab(values,keep,true);
      const result=await gatewayPost("/skill-library/install",{...body,review:review.review});
      saveTab(null,false);
      onDone(body.handle,result.destinations);
    } catch (e) {
      preview(null);
      if(review)interrupted(true);
      warn(e.status ? e.message : "Couldn’t confirm the change. Review again to check what was saved.");
    } finally {
      if(review){
        window.dispatchEvent(new Event("camus:skills-changed"));
        onRefresh();
      }
      work(false);
    }
  }
  return <>
    <OriginalHistory Save={SaveCopy}/>
    <SavedItems disabled={busy || !!pending || !!source || !!review} restore={draft=>{
      add(true);propose({...draft,privateSource:true});
      requestAnimationFrame(()=>document.getElementById("personal-skill")?.scrollIntoView({block:"start"}));
    }}/>
    <form hidden={!visible || importing} id="personal-skill" className={css.form} onSubmit={submit}>
    <fieldset disabled={busy}>
      <legend>Personal skill</legend>
      {scope && <div className={css.recovery}>
        <label><input type="checkbox" checked={keep}
          onChange={event=>{retain(event.target.checked);saveTab(values,event.target.checked,incomplete);}}/>
          Keep draft in this tab for 24 hours</label>
        {recovered && <span role="status">Draft recovered</span>}
        {storageError && <span role="alert">Couldn’t update the tab copy. Download your draft before leaving.</span>}
      </div>}
      <label>Import personal Markdown<input type="file" accept=".md,text/markdown" onChange={load}/></label>
      {!source && !pending && <div className={css.actions}>
        <button type="button" onClick={()=>{preview(null);pick(true);}}>From a chat</button>
        <button type="button" onClick={()=>propose({handle:"",description:"",
          instructions:"Ask what I want to learn. Let me try first.\n\nGive one hint if I get stuck. Then ask me to explain the idea in my own words."})}>Try an example</button>
        {copies.length>0 && <button type="button" onClick={()=>{preview(null);warn("");pick("version");}}>New version</button>}
      </div>}
      {source==="version" && visible && <section className={css.excerpt} aria-label="Choose a version">
        <strong>Start from a personal skill</strong>
        <p>Keep the original and its conversations. The new copy starts without permissions or destinations.</p>
        <div className={css.excerptList}>
          {copies.map(row=><button type="button" key={row.id} onClick={()=>revise(row)}>
            <span>{row.name} · {row.targets ? "Chat and Classroom" : destinations[row.native.engine]} · {row.versionRef.slice(7,19)}</span>
          </button>)}
        </div>
        <div className={css.actions}><button type="button" onClick={()=>pick(false)}>Cancel selection</button></div>
      </section>}
      {source===true && visible && <ChatExcerpt cancel={()=>pick(false)} choose={instructions=>
        propose({handle:"",description:"",instructions,privateSource:true})}/>}
      {pending && <div className={css.actions}>
        <p>{pending.recovered?"An earlier draft is available. Replace your current text and destinations with it?":"Replace your draft and clear the selected destinations?"}</p>
        <button type="button" onClick={()=>{if(pending.recovered)saveTab(values,keep,incomplete);stage(null);}}>Keep draft</button>
        <button type="button" onClick={()=>accept(pending)}>Replace draft</button>
      </div>}
      {base && <details className={css.excerpt}>
        <summary>Original /{base.handle} · {base.versionRef.slice(7,19)}</summary>
        <p dir="auto">{base.description}</p>
        <pre dir="auto">{base.instructions}</pre>
        <div className={css.actions}>
          <button type="button" disabled={source || !!pending} onClick={()=>propose({
            description:base.description,instructions:base.instructions,handle:values.handle,original:base
          })}>Restore original text</button>
        </div>
      </details>}
      <div className={css.fields}>
        <label>Handle<span className={css.handle}>my-<input required maxLength={61}
          autoCapitalize="off" autoCorrect="off" spellCheck={false} aria-label="Skill handle"
          pattern="[a-z0-9]+(-[a-z0-9]+)*" title="Lowercase letters, numbers and single hyphens"
          placeholder="study-guide" value={values.handle} onChange={e=>input("handle",e.target.value)}/></span></label>
        <label>Description<input required placeholder="When should this skill be used?"
          value={values.description} onChange={e=>input("description",e.target.value)}/></label>
      </div>
      <label>Instructions<textarea required rows={4} value={values.instructions}
        onChange={e=>input("instructions",e.target.value)} placeholder="Describe how you want to study…"/></label>
      {visible && !pending && !source && !review && collision && /^my-[a-z0-9]+(-[a-z0-9]+)*$/.test(handle) &&
        <CompareTransfer key={handle} {...{handle,values}} rows={inventory.rows}
          fork={name=>{const next={...values,handle:name,destinations:[]};set(next);saveTab(next,keep);restore(false);interrupted(false);}}/>}
      <DraftTrials {...{visible,values,unavailable,history,update}} restore={draft=>propose({...draft,privateSource:true})}
        disabled={!!source || !!pending || !!review}/>
      {values.instructions && <details className={css.excerpt}>
        <summary>Preview Markdown</summary>
        <pre dir="auto">{serializeSkill({...values,handle:"my-"+values.handle.trim()})}</pre>
        <div className={css.actions}><button type="button" disabled={source || !!pending}
          onClick={async()=>{
            const skill={...values,handle:"my-"+values.handle.trim()};
            try{
              await readSkill(new File([serializeSkill(skill)],"SKILL.md"));
              saveMarkdown(skill);warn("");
            }catch(e){warn(e.message);}
          }}>Download draft</button></div>
      </details>}
      <div ref={actions}>
      {incomplete && !review && <p role="status">Installation interrupted. Review again to check both destinations. Matching copies will be reused.</p>}
      <div className={css.actions}>
        {["tutor","classroom"].map(key=><label key={key}>
          <input type="checkbox" checked={values.destinations.includes(key)}
            disabled={unavailable(key) && !values.destinations.includes(key)}
            onChange={e=>input("destinations",["tutor","classroom"].filter(id=>
              id===key ? e.target.checked : values.destinations.includes(id)))}/>
          {destinations[key]}
        </label>)}
        <button type="submit" className={css.primary} disabled={source || !!pending || !values.destinations.length ||
          values.destinations.some(unavailable)}>{busy ? "Checking…" : review ? "Confirm installation" : "Review skill"}</button>
      </div>
      {review && <p role="status">{Object.entries(review.destinations).map(([id,status])=>
        destinations[id]+(status==="new"?" · Add":" · Reuse matching instructions")).join("  /  ")}
        <br/>Version {review.versionRef.slice(7,19)} · Instructions only. No extra tool access.
      </p>}
      {error && <p role="alert">{error}</p>}
      </div>
    </fieldset>
  </form></>;
}

const shortRef=value=>value.replace(/^sha256:/,"").slice(0,12);

function compareFiles(row,target,against){
  const {skillId,installationId,revision}=row.package;
  return gatewayPost("/skill-library/packages/compare",{
    skillId,installationId,revision,versionRef:row.versionRef,target,...(against?{against}:{})
  });
}

function CompareVersions({row,target,initial,remember}){
  const [against,base]=useState(initial?.against || ""),[allActions,expand]=useState(false);
  const alternatives=row.package.versions.filter(version=>version.versionRef!==target);
  const [detail,show]=useState(initial?.detail || null), [error,warn]=useState(""), [busy,work]=useState(false);
  async function compare(){
    work(true);warn("");
    try{show(await compareFiles(row,target,against));}catch(e){warn(e.status?e.message:"Couldn’t check these versions. Try again.");}
    finally{work(false);}
  }
  return <section aria-label="Version history">
    {!!alternatives.length && <label className={css.baseline}>Compare with
      <select value={against} disabled={busy} onChange={event=>{base(event.target.value);remember(target,event.target.value);show(null);warn("");expand(false);}}>
        <option value="">Active · {shortRef(row.versionRef)}</option>
        {alternatives.map(v=><option key={v.versionRef} value={v.versionRef}>Saved · {shortRef(v.versionRef)}</option>)}
      </select>
    </label>}
    {detail?.comparison && <p>Compared with {shortRef(detail.comparison.against)} · {detail.comparison.added} added · {detail.comparison.modified} changed · {detail.comparison.removed} removed
      {detail.comparison.noticesChanged && " · License notices changed"}</p>}
    <FolderChange move={detail?.comparison?.folderChange}/>
    {!detail ? <button type="button" disabled={busy} onClick={compare}>{busy?"Checking…":"Compare instructions"}</button> :
      <>
      {detail.actions && <p>{detail.actions.changed?"Package actions changed.":detail.actions.current===false?"Both action definitions are unsupported.":"Package actions match."}</p>}
      {detail.actions && (detail.actions.current || detail.actions.proposed) && <button type="button" aria-expanded={allActions}
        onClick={()=>expand(value=>!value)}>{allActions?"Hide unchanged actions":"Show all actions"}</button>}
      {detail.current===detail.proposed && <p>The instruction files match.</p>}
      {(detail.current!==detail.proposed || detail.actions?.changed || allActions || detail.sources) && <div className={css.comparison}>
        {["current","proposed"].map(key=><div key={key}>
          <strong>{key==="current"?(against?"Saved version":"Current version"):"Selected version"}</strong>
          {detail.sources?.[key] && <p><code dir="ltr">{detail.sources[key]}</code></p>}
          {detail.actions && (allActions ? <PackageActions form={detail.actions[key]}/> : detail.actions.changed &&
            <ChangedActions form={detail.actions[key]} other={detail.actions[key==="current"?"proposed":"current"]}/>)}
          {detail.current!==detail.proposed && <pre className={css.instructions} tabIndex={0} dir="auto">{detail[key]}</pre>}
        </div>)}
      </div>}
      </>}
    {error && <p role="alert">{error}</p>}
  </section>;
}

function PackageControls({row,onChange,draftContext}) {
  const {skillId,installationId,revision,scopeRevision,enabled,versions,guidance}=row.package;
  const [pending,review]=useState(null), [busy,work]=useState(false), [error,warn]=useState("");
  const ref=shortRef;
  const panel=useRef(null);
  const [bookmark,mark]=useState(()=>savedReview(draftContext,row));
  const lastReview=useRef(bookmark);
  function remember(target,against=""){
    try{
      keepReview(draftContext,row,target,against,lastReview.current);
      lastReview.current=target?{target,against}:null;
      mark(null);
    }catch{warn("Couldn’t save the review on this device. The saved versions are still in Skills.");}
  }
  async function resume(){
    const {target,against}=bookmark;
    work(true);warn("");
    try{
      const detail=await compareFiles(row,target,against);
      if(!panel.current)return;
      review({...versions.find(v=>v.versionRef===target),initial:{against,detail}});
      mark(null);
      panel.current.open=true;
    }catch(e){warn(e.status ? e.message : "Couldn’t refresh this comparison. Try again.");}
    finally{work(false);}
  }
  async function apply(action,target=null) {
    work(true);
    warn("");
    const switching=action==="switch";
    const marker=switching && beginSwitch(draftContext,row,target);
    try {
      const result=await gatewayPost("/skill-library/packages/manage",{
        action,target,skillId,installationId,revision,scopeRevision,
        ...(switching ? {switchReview:pending.switchReview} : {})
      });
      finishSwitch(marker,true);
      remember(null);
      window.dispatchEvent(new Event("camus:skills-changed"));
      const message={enable:"Enabled in General.",disable:"Disabled in General.",
        switch:"Version changed. Enable it when you’re ready.",
        remove:result.cleanupPending ? "Removed from Skills. Local file cleanup is pending." : "Package removed."};
      onChange(row.name+" · "+message[action]);
    } catch (e) {
      review(null);
      if(switching){
        const uncertain=!e.status || e.status>=500 || e.status===408;
        finishSwitch(marker,!uncertain);
        if(uncertain)window.dispatchEvent(new Event("camus:skills-changed"));
        onChange(row.name+" · "+(uncertain?"Check the active version in Skills before trying again.":e.message));
      }else warn(e.status ? e.message : "Refresh Skills to check what was saved.");
    } finally { work(false); }
  }
  return <>
    {bookmark && !pending && <div className={css.actions}>
      <button disabled={busy} onClick={resume}>Resume update review</button>
      <span>{ref(bookmark.target)}</span>
      <button disabled={busy} onClick={()=>remember(null)}>Forget review</button>
    </div>}
    <details ref={panel} className={css.package} onToggle={e=>{
      if(e.target===e.currentTarget && !e.currentTarget.open && pending){
        if(pending.kind!=="remove")mark(savedReview(draftContext,row));
        review(null);
      }
    }}>
    <summary>Package · {enabled ? "On" : "Off"} in General · {ref(row.versionRef)}</summary>
    {guidance && enabled && !guidance.id && <button onClick={()=>{
      const panel=document.getElementById("skill-permissions");
      if(panel){panel.open=true;panel.querySelector("summary")?.focus();panel.scrollIntoView({block:"start"});}
    }}>Review instruction access</button>}
    {row.package.origin && <PackageImport installed={row.package.origin} onDone={name=>onChange(name+" · Update staged for review.")}/>}
    {row.package.sourceLabel && <p>Source · <bdi>{row.package.sourceLabel}</bdi></p>}
    <p>Package changes leave native copies, conversations and saved work intact.</p>
    {!pending ? <>
      <div className={css.actions}>
        <button disabled={busy} onClick={()=>apply(enabled?"disable":"enable")}>{enabled?"Disable":"Enable"} in General</button>
        <button disabled={busy} onClick={()=>review({kind:"remove"})}>Remove package</button>
      </div>
      {versions.map(v=><div key={v.versionRef} className={css.version}>
        <span title={v.versionRef}>{ref(v.versionRef)} · {v.licenses.join(", ")}</span>
        <button disabled={busy} onClick={()=>{review(v);remember(v.versionRef);}}>Review {v.kind}{versions.length>1 && " · "+ref(v.versionRef)}</button>
      </div>)}
    </> : <>
      {pending.kind==="remove" ? <p>Remove all installed versions? Saved outputs stay in Skills. Chats will need a new selection.</p> :
        <>
          <p>Switch to {ref(pending.versionRef)} ({pending.licenses.join(", ")})? Existing chats keep their saved version.
            Enable the package again in each workspace where you want to use it.</p>
          <p>Files{versions.length>1 && " vs active "+ref(row.versionRef)} · {pending.added} added · {pending.modified} changed · {pending.removed} removed
            {pending.noticesChanged && " · License notices changed"}
            {pending.executables>0 && " · Executable files blocked ("+pending.executables+")"}</p>
          <FolderChange move={pending.folderChange}/>
          <CompareVersions key={row.package.installationId+pending.versionRef} row={row} target={pending.versionRef} initial={pending.initial} remember={remember}/>
        </>}
      <div className={css.actions}>
        <button disabled={busy} onClick={()=>{if(pending.kind!=="remove")remember(null);review(null);}}>Cancel</button>
        {pending.kind!=="remove" && !pending.switchReview && <span role="alert">Couldn’t verify this version. Refresh Skills.</span>}
        <button disabled={busy || (pending.kind!=="remove" && !pending.switchReview)} onClick={()=>pending.kind==="remove" ? apply("remove") : apply("switch",pending.versionRef)}>
          {pending.kind==="remove"?"Confirm removal":pending.kind==="update"?"Apply update":"Roll back"}
        </button>
      </div>
    </>}
    </details>
    {error && <p role="alert">{error}</p>}
  </>;
}

function CompareCopy({engine,copy,other,keep,busy}){
  const fields=["title","description","instructions"];
  const same=fields.every(key=>copy[key]===other[key]);
  return <div>
    <strong>{destinations[engine]} · <bdi>{copy.title}</bdi></strong>
    <p dir="auto">{copy.description}</p>
    <pre className={css.instructions} aria-label={destinations[engine]+" instructions"} dir="auto" tabIndex={0}>{copy.instructions}</pre>
    <p>{copy.versionRef.slice(7,19)} · {same?"Matching content":"Changed · "+fields.filter(key=>copy[key]!==other[key]).join(", ")}</p>
    <button type="button" disabled={busy} onClick={keep}>Keep in {destinations[engine]}</button>
  </div>;
}

function CopyReview({row,peer,onChange}) {
  const [preview,setPreview]=useState(null);
  const [busy,work]=useState(false);
  const [error,warn]=useState("");
  const here=destinations[row.origin];
  const [comparison,compare]=useState(null);
  function reset(){
    setPreview(null);
    compare(null);
  }
  async function review(action,source=row,proof=preview) {
    if(busy)return;
    warn("");
    work(true);
    try {
      if(action==="compare"){
        const [left,right]=await Promise.all([row,peer].map(item=>
          gatewayPost("/skill-library/review-copy",{engine:item.origin,id:item.id,review:null})));
        if(left.handle!==right.handle || left.destination || right.destination)throw Error();
        setPreview(left);
        compare(right);
        return;
      }
      const result=await gatewayPost("/skill-library/"+action,{
        engine:source.origin,id:source.id,
        review:action==="share-copy" ? proof.share : proof?.review ?? null
      });
      if(action==="review-copy") {
        setPreview(result);
        return;
      }
      reset();
      onChange("Reviewed "+result.destinations.map(key=>destinations[key]).join(" and ")+" instructions.");
      window.dispatchEvent(new Event("camus:skills-changed"));
    } catch(e) {
      reset();
      warn(e.status ? e.message : action==="compare"?"Couldn’t compare both copies. Refresh Skills or review one copy.":"Refresh Skills to check what was saved.");
    } finally { work(false); }
  }
  return <div className={css.package}>
    {!preview ? <button type="button" disabled={busy} onClick={()=>review("review-copy")}>
      {busy ? "Checking…" : "Review "+here+" copy"}
    </button> : comparison && peer ? <>
      <p>/{preview.handle} · Keeping one copy leaves the other copy and its permissions unchanged.</p>
      <div className={css.comparison} role="group" aria-label="Compare personal copies">
        <CompareCopy engine={row.origin} copy={preview} other={comparison} busy={busy} keep={()=>review("keep-copy")}/>
        <CompareCopy engine={peer.origin} copy={comparison} other={preview} busy={busy} keep={()=>review("keep-copy",peer,comparison)}/>
      </div>
      <button type="button" disabled={busy} onClick={reset}>Cancel</button>
    </> : <>
      {preview.description!==row.description && <p dir="auto">{preview.description}</p>}
      <pre className={css.instructions} aria-label="Skill instructions" dir="auto" tabIndex={0}>{preview.instructions}</pre>
      <p>/{preview.handle} · {preview.versionRef.slice(7,19)} · Permissions and other copies stay unchanged.</p>
      <div className={css.actions}>
        <button type="button" disabled={busy} onClick={reset}>Cancel</button>
        {peer && !preview.destination && <button type="button" disabled={busy} onClick={()=>review("compare")}>
          Compare with {destinations[peer.origin]}
        </button>}
        {preview.destination && <button type="button" disabled={busy} onClick={()=>review("share-copy")}>
          Keep and add to {destinations[preview.destination]}
        </button>}
        <button type="button" disabled={busy} onClick={()=>review("keep-copy")}>Keep in {here}</button>
      </div>
    </>}
    {error && <p role="alert">{error}</p>}
  </div>;
}

function PersonalActions({row}){
  const context=useContext(StudyHomeContext);
  const commands=row.package?.guidance?.launcher?.commands;
  const [command,choose]=useState("");
  async function start(engine){
    warn("");work(true);
    try {await context.useInDraft(row,engine,command);}
    catch(e){warn(e.message==="runtime"?"Classroom needs the workbench and agent service. Check Settings.":
      e.message==="changed"?"This skill or action changed. Refresh Skills to check the current version.":
      "Couldn’t check "+destinations[engine]+". Try again.");}
    finally {work(false);}
  }
  const [error,warn]=useState(""),[busy,work]=useState(false);
  async function download(){
    warn("");work(true);
    try {
      saveMarkdown(await readReviewedCopy(row));
    } catch(e){warn(e.status ? e.message : "Couldn’t download the instructions. Refresh Skills.");}
    finally{work(false);}
  }
  return <div className={css.package}>
    <div className={css.actions}>
      {context?.useInDraft && commands && <select className={css.historySource} aria-label={"Start "+row.name+" with"}
        value={command} onChange={event=>choose(event.target.value)} disabled={busy}>
        <option value="">Plain question</option>
        {commands.map(item=><option key={item.name} value={item.name}>{item.label} (/{item.name})</option>)}
      </select>}
      {context?.useInDraft && ["tutor","classroom"].map(engine=>row.availability[engine]==="available" &&
        <button key={engine} type="button" disabled={busy} onClick={()=>start(engine)}>Use in {destinations[engine]}</button>)}
      {!row.package && <button type="button" disabled={busy} onClick={download}>Download SKILL.md</button>}
    </div>
    {error && <p role="alert">{error}</p>}
  </div>;
}

const issueText={
  unavailable:"unavailable. Refresh to check again.",
  unconfigured:"needs setup in Settings.",
  restricted:"off in this workspace.",
  "name-conflict":"another skill uses this name.",
  runtime:"enable the workbench and agent service in Settings."
};

function Description({text,name}){
  const [full,expand]=useState(false);
  if(text.length<=130)return <p dir="auto">{text}</p>;
  const intro=Array.from(text).slice(0,120).join("").replace(/\s+\S*$/u,"");
  return <p dir="auto">{full?text:intro+"…"}{" "}
    <button className={css.more} aria-expanded={full} aria-label={(full?"Less about ":"More about ")+name}
      onClick={()=>expand(!full)}>{full?"Less":"More"}</button>
  </p>;
}

function Entry({row,peer,onChange,general,draftContext}) {
  const {native, availability}=row;
  const target=native?.engine || "installed";
  const Icon=target==="tutor" ? MessageCircle : target==="classroom" ? Presentation : Shapes;
  const disabled=availability.tutor==="workspace-disabled";
  const canLaunch=row.package?.guidance?.id && Object.values(availability).includes("available");
  const label=row.package?.guidance ? (canLaunch?"Ready in General":row.package.guidance.id?"No available destination":"Instructions only") : disabled ? "Off in this workspace" : native ? layers[native.layer] : "No linked tool";
  return <li className={css.row}>
    <Icon size={18} aria-hidden="true"/>
    <div>
      <h3>{row.name}</h3>
      {row.description && <Description text={row.description} name={row.name}/>}
      {row.origin==="installed" && <small className={css.provenance}>
        {[skillOrigins[row.discovery.source],...(row.licenseIds || [])].filter(Boolean).join(" · ")}
      </small>}
    </div>
    <div className={css.where}>
      {canLaunch ? ["tutor","classroom"].filter(id=>availability[id]==="available").map(id=>destinations[id]).join(" · ") :
        row.targets ? "Chat · Classroom" : destinations[target]}
      <small>{disabled && row.targets ? "Chat off here" : label}</small>
      {row.review==="personal-instructions" && <small title={row.versionRef}>Version {row.versionRef.slice(7,19)}</small>}
      {Object.entries(row.destinationIssues || {}).map(([engine,issue])=>
        <small key={engine}>{destinations[engine]} · {issueText[issue]}</small>)}
      {row.review==="changed" && <small>Edited separately</small>}
      {row.review==="independent-copy" && <small>Independent copy · No package permissions</small>}
      {row.review==="check-unavailable" && <small>Version unverified</small>}
    </div>
    {general && !disabled && !row.targets && row.canReviewCopy &&
      <CopyReview key={peer?.id} row={row} peer={peer} onChange={onChange}/>}
    {general && (!disabled || availability.classroom==="available") &&
      row.review==="personal-instructions" && <PersonalActions row={row}/>}
    {canLaunch && <PersonalActions row={{...row,review:"package-instructions"}}/>}
    {row.package && <PackageControls draftContext={draftContext} key={[row.package.installationId,row.package.revision,row.package.scopeRevision].join("/")} row={row} onChange={onChange}/>}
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
  const workbench=useContext(StudyHomeContext)?.workbench;
  const [inventory,show]=useState(null);
  const [query,search]=useState("");
  const [target,select]=useState("");
  const [purpose,choosePurpose]=useState(""),[source,chooseSource]=useState("");
  function resetFilters(text=""){
    search(text);select("");choosePurpose("");chooseSource("");
  }
  const [attempt,retry]=useState(0);
  const [adding,add]=useState(false),[installed,confirm]=useState("");
  const packagePanel=useRef(null);
  const [importing,importOpen]=useState(false),[filtering,filterOpen]=useState(false);
  const [formKey,resetForm]=useState(0);
  const [history,update]=useState([]);
  const refresh=()=>retry(n=>n+1);
  function finished(handle,where){
    resetFilters(handle);
    confirm("Installed "+handle+" in "+where.map(key=>destinations[key]).join(" and ")+".");
    resetForm(n=>n+1);
    add(false);
  }
  useEffect(()=>{
    if(typeof scope!=="string") return;
    let active=true, generation=0;
    async function refresh(signal){
      const ticket=++generation;
      const current=()=>active && !signal?.aborted && generation===ticket;
      // Keep filters and expanded originals while a named workspace is
      // rechecked. A denied inventory must unmount all of its history.
      if(!scope)show(null);
      try {
        const value=await gatewayGet("/skill-library?dt_workspace="+encodeURIComponent(scope),signal);
        if(!current())return;
        if(value.scope?.id!==scope || value.scope.engine!=="tutor" || value.scope.kind!=="workspace")
          throw Error("Scope changed");
        let classroom="ready";
        if(!scope && value.skills.some(row=>(row.package?.guidance?.id || row.review==="personal-instructions") &&
          row.availability?.classroom==="available")){
          try{
            if(workbench===false || !(await gatewayGet("/engines/classroom/availability",signal)).agentRuntime)
              classroom="runtime";
          }catch{classroom="unavailable";}
          if(!current())return;
        }
        const rows=value.skills.map(row=>describeSkill({...withRuntime(row,classroom),description:skillDescription({
          source:row.native?.layer,description:row.description || row.package?.guidance?.description || ""})}));
        const unavailable=value.engines.classroom?.httpStatus===404;
        const missing=Object.entries(value.engines)
          .filter(([id,state])=>state.status!=="ready" && !(id==="classroom" && unavailable))
          .map(([id])=>sources[id]);
        if(scope && value.engines.tutor?.status!=="ready" && !missing.includes(sources.tutor))
          missing.push(sources.tutor);
        if(!scope){
          const recovered=switchResults(value.draftContext,rows);
          if(recovered.length)confirm(recovered.map(({name,version,matched})=>
            name+" · "+(matched?"Selected version is active":"Switch unconfirmed. Current version")+" · "+shortRef(version)
          ).join(" · "));
        }
        show({rows,missing,unavailable,historyContext:value.scope.historyContext,draftContext:value.draftContext});
      } catch {
        if(current())show({rows:[],error:true,missing:[]});
      }
    }
    // A named workspace can be withdrawn independently of an open chat.
    // Revalidate the inventory itself, even when no history panel is open.
    if(scope)return watchWorkspace(refresh,()=>{
      show({rows:[],error:true,missing:[]});
    },{shared:true});
    const resume=()=>{if(!document.hidden)void refresh();};
    void refresh();
    document.addEventListener("visibilitychange",resume);
    window.addEventListener("camus:skills-refresh",resume);
    window.addEventListener("online",resume);
    window.addEventListener("pageshow",resume);
    return ()=>{
      active=false;
      document.removeEventListener("visibilitychange",resume);
      window.removeEventListener("camus:skills-refresh",resume);
      window.removeEventListener("online",resume);
      window.removeEventListener("pageshow",resume);
    };
  },[scope,attempt,workbench]);

  const pairs=copyPairs(scope===""?inventory?.rows || []:[]);
  const filtered=Boolean(query.trim() || target || source || purpose);
  const rows=inventory?.rows.filter(row=>matchesSkill(row,{target,source,purpose,query})) || [];
  const filters=Object.keys(destinations).filter(key=>key===target ||
    inventory?.rows.some(row=>matchesSkill(row,{target:key})));
  const origins=Object.keys(skillOrigins).filter(key=>key===source ||
    inventory?.rows.some(row=>row.discovery.source===key));
  const options=purposes.filter(key=>key===purpose ||
    inventory?.rows.some(row=>row.discovery.topics.includes(key)));
  return <section className={css.library} aria-labelledby="skills-title">
    <div className={css.head}>
      <h1 id="skills-title">Skills</h1>
      <a href={learningHref}><BookOpen size={16}/>Learning library</a>
      {inventory?.rows.some(row=>row.package?.skillId==="socratic-tutor" && !row.package.enabled) ?
        <button type="button" className={css.findStarter} onClick={()=>{resetFilters(inventory.rows.find(row=>row.package?.skillId==="socratic-tutor").name);}}>Review Socratic tutor</button> :
      inventory?.rows.some(row=>row.package?.skillId==="socratic-tutor" && row.package.blocked) ?
        <button type="button" className={css.findStarter} onClick={()=>{
          const panel=document.getElementById("skill-permissions");
          if(panel){panel.open=true;panel.querySelector("summary")?.focus();panel.scrollIntoView({block:"start"});}
        }}>Review Socratic access</button> :
      <a className={css.primary} href="/skill-chat?start=socratic">
        <Brain size={17}/>{scope ? "Start Socratic chat in General" : "Start Socratic chat"}
      </a>}
    </div>
    <div className={"glass "+css.panel}>
      <div className={css.tools+" "+css.discovery} data-filters={filtering}>
        <button type="button" className={css.filterToggle} aria-expanded={filtering}
          onClick={()=>filterOpen(!filtering)}>Filters{(target || purpose || source) ? " · "+[target,purpose,source].filter(Boolean).length : ""}</button>
        <label className={css.search}><Search size={16}/>
          <input type="search" aria-label="Search skills" placeholder="Search skills" value={query}
            onChange={event=>{search(event.target.value);confirm("");}}/>
        </label>
        {(filters.length>1 || target) && <div className={css.filters} role="group" aria-label="Filter skills">
          {["",...filters].map(key=><button type="button" key={key} aria-pressed={target===key}
            onClick={()=>select(key)}>{destinations[key] || "All"}</button>)}
        </div>}
        {(options.length>1 || purpose) && <select className={css.historySource} value={purpose}
          aria-label="Skill purpose" onChange={event=>choosePurpose(event.target.value)}>
          <option value="">All purposes</option>
          {options.map(key=><option key={key}>{key}</option>)}
        </select>}
        {(origins.length>1 || source) && <select className={css.historySource} value={source}
          aria-label="Skill source" onChange={event=>chooseSource(event.target.value)}>
          <option value="">All sources</option>
          {origins.map(key=><option key={key} value={key}>{skillOrigins[key]}</option>)}
        </select>}
        {scope==="" && <button type="button" aria-expanded={adding} disabled={!inventory && !adding}
          onClick={()=>{add(!adding);confirm("");}}>{adding ? "Close form" : "Add skill"}</button>}
        <button type="button" title="Refresh skills" aria-label="Refresh skills"
          disabled={!inventory} onClick={()=>retry(n=>n+1)}><RefreshCw size={16}/><span className={css.refreshLabel}>Refresh</span></button>
      </div>
      {scope==="" && <div hidden={!adding}>
        <PackageImport panel={packagePanel} draftContext={inventory?.draftContext} onOpen={importOpen} onDone={(name,staged,again)=>{
          resetFilters(name);confirm(name+(staged?" · Update staged for review.":" · Installed off in General."));
          add(again);refresh();window.dispatchEvent(new Event("camus:skills-changed"));
        }}/></div>}
      <div className={css.utilities}>
      {scope==="" && inventory?.rows && <PackExport key={inventory.draftContext} scope={inventory.draftContext} rows={inventory.rows}/>}
      {scope && inventory && !inventory.error && !inventory.missing.includes(sources.tutor) && <WorkspaceHistoryContext.Provider value={inventory.historyContext || ""} key={JSON.stringify([scope,inventory.historyContext])}>
        <OriginalHistory scope={scope}/>
      </WorkspaceHistoryContext.Provider>}
      {scope==="" && <PersonalSkill key={formKey} history={history} update={update} visible={adding} importing={importing}
        add={value=>{
          if(value && packagePanel.current){packagePanel.current.open=false;importOpen(false);}
          add(value);
        }} inventory={inventory} onDone={finished} onRefresh={refresh}/>}

      {scope==="" && <SkillAccess revision={attempt} onSaved={review=>{
        if(review.packages.some(item=>item.guidance))refresh();
        const blocked=review.packages.some(r=>r.skillId==="socratic-tutor" && r.workspace===false);
        show(previous=>previous?.rows ? {...previous,rows:previous.rows.map(r=>
          r.package?.skillId==="socratic-tutor" ? {...r,package:{...r.package,blocked}} : r)} : previous);
      }}/>}
      </div>
      {installed && <p role="status" className={css.note}>{installed}</p>}
      <div className={css.caption}>
        <span role="status">{!inventory ? "Loading skills…" : inventory.error ? "Couldn’t load skills. Try refreshing." :
          rows.length+" "+(rows.length===1?"skill":"skills")}</span>
        {filtered && <button type="button" className={css.clear} onClick={()=>resetFilters()}>Clear filters</button>}
        <a href="/space/skills">Manage Chat skills <ArrowUpRight size={14}/></a>
        {inventory?.unavailable ? <small>Classroom skills are unavailable in this setup.</small> :
          <a href={classroomHref}>Manage Classroom skills <ArrowUpRight size={14}/></a>}
      </div>
      {inventory?.missing.length>0 && <p className={css.note} role="status">
        Some skills couldn’t load ({inventory.missing.join(", ")}). Refresh to try again.
      </p>}
      {rows.length>0 ? <ul aria-label="Skills" className={css.list}>
        {rows.map(row=><Entry draftContext={inventory.draftContext} key={JSON.stringify([inventory.draftContext,row.id,row.package?.installationId,row.package?.revision,row.package?.scopeRevision,row.versionRef])} row={row} peer={pairs.get(row.id)} general={scope===""} onChange={message=>{confirm(message); refresh();}}/>)}
      </ul> : inventory && !inventory.error && !inventory.missing.length &&
        <p className={css.note}>{filtered ? "No skills match this search." : "No skills in this workspace yet."}</p>}
    </div>
  </section>;
}
