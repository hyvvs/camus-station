"use client";
import {useEffect, useRef, useState} from "react";

import {gatewayPost} from "../lib/gateway.mjs";

const bindingPath="/study-context/materials/chat/";
const changed="camus:passage-changed";

export function usePassageBinding(recipient) {
  const key=recipient ? JSON.stringify(recipient) : null;
  const [record,set]=useState(null);
  useEffect(()=>{
    if (!key) {set(null);return;}
    let request;
    function refresh() {
      request?.abort();
      const controller=request=new AbortController();
      const target=JSON.parse(key);
      const lesson=target.reference.engine==="classroom";
      gatewayPost(lesson?"/study-context/materials/course/status":bindingPath+"status",
        lesson?{stage:target.reference.id}:{recipient:target},false,controller.signal)
        .then(value=>{if (!controller.signal.aborted) set({key,...value});})
        .catch(()=>{if (!controller.signal.aborted) set({key,unknown:true});});
    }
    refresh();
    window.addEventListener(changed,refresh);
    window.addEventListener("focus",refresh);
    return ()=>{
      request?.abort();
      window.removeEventListener(changed,refresh);
      window.removeEventListener("focus",refresh);
    };
  },[key]);
  return record?.key===key ? record : null;
}

function CourseDraft({stage,draft}) {
  const [review,setReview]=useState(null);
  const [lesson,setLesson]=useState("");
  const [busy,wait]=useState(false);
  const [error,warn]=useState("");
  const request=useRef(null);
  useEffect(()=>()=>request.current?.abort(),[]);
  async function act(action) {
    if(request.current) return;
    const controller=request.current=new AbortController();
    wait(true);warn("");
    try {
      const result=await gatewayPost("/study-context/materials/course/"+action,
        {stage,run:draft.run,revision:draft.revision,...(action==="resume"?{scope:review.scope}:{})},
        false,controller.signal);
      if(controller.signal.aborted) return;
      if(action==="dismiss") window.dispatchEvent(new Event(changed));
      else if(action==="resume") setLesson(result.lessonId);
      else setReview(result);
    } catch (e) {
      if(!controller.signal.aborted) {setReview(null);warn(e.message||"Check this draft again.");}
    } finally {request.current=null;wait(false);}
  }
  return <section className="passage-turn" aria-label="Interrupted lesson">
    <strong>{lesson?"Lesson ready":"Interrupted lesson"} · {draft.units?"Units "+draft.units.join(" and "):"Unit "+draft.unit}</strong>
    {lesson ? <a href={"/classroom/"+encodeURIComponent(lesson)}>Open resumed lesson</a> : <>
      <small>{draft.editions?"Editions "+draft.editions.join(" and "):"Edition "+draft.edition} · Your saved work stays in Classroom.</small>
      {review && <>
        {(review.quotes||[review.quote]).map((quote,i)=><blockquote key={i}>{quote}</blockquote>)}
        <small>{review.count} saved {review.count===1?"scene":"scenes"} · {review.provider} · {review.model}</small>
        <small>Resume this lesson and allow the Guide and Reader to use {review.quotes?"both passages":"this passage"} again.
          Camus reuses the saved plan. No new model request is needed to finish it.</small>
      </>}
      <div className="pdf-line">
        <button type="button" disabled={busy} onClick={()=>act(review?"resume":"review-draft")}>
          {busy?"Checking…":review?"Allow and resume":"Review draft"}</button>
        {review ? <button type="button" disabled={busy} onClick={()=>setReview(null)}>Cancel</button> :
          <button type="button" disabled={busy} onClick={()=>act("dismiss")}>Forget recovery link</button>}
      </div>
      {error && <small role="alert">{error}</small>}
    </>}
  </section>;
}

export function PassageBinding({recipient,binding,edit}) {
  return <>
    {binding?.drafts?.map(draft=><CourseDraft key={draft.run} stage={recipient.reference.id} draft={draft}/>)}
    <CurrentBinding recipient={recipient} binding={binding} edit={edit}/>
  </>;
}

function CurrentBinding({recipient,binding,edit}) {
  const [error,warn]=useState("");
  const [busy,wait]=useState(false);
  const course=recipient.reference.engine==="classroom";
  if (!binding?.bound) return binding?.unknown ? <small>Couldn’t check passage access.</small> : null;
  async function disconnect() {
    wait(true);warn("");
    try {
      if (course) await gatewayPost("/study-context/materials/course/revoke",{stage:recipient.reference.id,revision:binding.revision});
      else await gatewayPost(bindingPath+"disconnect",{recipient,revision:binding.revision});
    } catch { warn("Finish any active turn and check the current passage again."); }
    finally { wait(false);window.dispatchEvent(new Event(changed)); }
  }
  if (binding.collection) return <section className="passage-turn" aria-label="Connected collection">
    <strong>{binding.mode==="sources-only"?"Sources only":"Separate outside explanations allowed"}{binding.remembered?" · Remembered on this device":""}</strong>
    {binding.collection.map((entry,i)=><small key={entry.sourceId}>{i+1}. {entry.name} · Units {entry.first}–{entry.last} · {entry.sha256.slice(0,12)}</small>)}
    <div className="pdf-line">
      <button type="button" disabled={busy} onClick={edit}>Edit collection</button>
      <button type="button" disabled={busy} onClick={disconnect}>Disconnect collection</button>
    </div>
    {error && <span role="alert">{error}</span>}
  </section>;
  if (course) return <section className="passage-turn" aria-label="Course source">
    <strong>Guided discussion</strong>
    <small>The Guide and Reader use {binding.paired?"both saved passages":"the saved passage"}. Revoking access stops future answers and keeps the course.</small>
    <button type="button" disabled={busy} onClick={disconnect}>Revoke passage access</button>
    {error && <span role="alert">{error}</span>}
  </section>;
  return <section className="passage-turn" aria-label="Chat source">
    <strong>{binding.mode ? "This chat uses a passage" : "Choose the passage again to continue"}</strong>
    <small>{binding.mode==="allow-outside" ? "Outside explanations are allowed." : "Passage only."}
      {binding.remembered && " Remembered on this device."}
      {" "}Disconnect to resume regular chat with its history, tools and memory.</small>
    <button type="button" disabled={busy} onClick={disconnect}>Disconnect passage</button>
    {error && <span role="alert">{error}</span>}
  </section>;
}
export default function PassageTurn({recipient, source, mark}) {
  const lesson = recipient.reference.engine==="classroom";
  const [save,setSave] = useState(false);
  const [remember,rememberSource]=useState(false);
  const [guided,guide] = useState(false);
  const course=lesson && save && guided;
  const pin = save && !lesson;
  const [question,change] = useState("");
  const [outside,allow] = useState(false);
  const [review,confirm] = useState(null);
  const [answer,show] = useState(null);
  const [error,warn] = useState("");
  const [busy,wait] = useState(false);
  const request = useRef(null);
  const status = useRef(null);
  const {page,start,quote,citationId} = mark;
  const prompt = pin ? "Use this passage for new text questions in this chat." : question.trim();

  useEffect(()=>()=>request.current?.abort(),[]);
  useEffect(()=>{
    if (answer || error || review) status.current?.scrollIntoView({block:"nearest"});
  },[answer,error,review]);

  function reset() {
    request.current?.abort();
    request.current=null;
    wait(false);confirm(null);show(null);warn("");
  }

  async function submit() {
    if (request.current || !prompt) return;
    const controller=request.current=new AbortController();
    wait(true);warn("");
    try {
      const options={
        recipient, ...(pin && remember?{remember:true}:{}), ...source.range, sha256:source.sha256, citation:{page,start,quote,citationId},
        mode:outside?"allow-outside":"sources-only", question:prompt,
        ...(review ? {scope:review.scope} : {})
      };
      const action=pin?"pin":course?"course":save?"lesson":null;
      const result=await source.run.turn(review?(action||"generate"):action?action+"-review":"review",options,controller.signal);
      if (result.bound) window.dispatchEvent(new Event(changed));
      if (controller.signal.aborted) return;
      if (review) show(result.answer || result);
      else confirm(result);
    } catch (e) {
      if (course) window.dispatchEvent(new Event(changed));
      if (!controller.signal.aborted) {confirm(null);warn(e.message || "Review this passage again.");}
    } finally {
      if (!controller.signal.aborted) {request.current=null;wait(false);}
    }
  }

  return <section className="passage-turn" aria-label="Passage study" data-recall={answer?.gap ? "true":undefined}>
    <strong>{lesson?(save?"Create a lesson":"Recall exercise"):"Ask this passage"}</strong>
    {!review ? <>
      <label><input type="checkbox" checked={save} disabled={busy}
        onChange={event=>{setSave(event.target.checked);if(lesson)allow(false);}}/>
        {lesson?"Save a new Classroom lesson":"Use in the chat composer"}</label>
      {pin && <label><input type="checkbox" checked={remember} disabled={busy}
        onChange={event=>rememberSource(event.target.checked)}/>Remember this passage after restart</label>}
      {lesson && save && <label><input type="checkbox" checked={guided} disabled={busy}
        onChange={event=>guide(event.target.checked)}/>Include guided discussion</label>}
      {!pin && <label>{lesson?"Topic to practise":"Question"}
        <textarea value={question} maxLength={1000} rows={2} disabled={busy}
          onChange={event=>change(event.target.value)}/>
      </label>}
      {!(save && lesson) && <label><input type="checkbox" checked={outside} disabled={busy}
        onChange={event=>allow(event.target.checked)}/>Include a separate explanation from outside the passage</label>}
      <small>Only your prompt and the highlighted text go to the model. No chat history, memory or tools.</small>
    </> : <>
      <small>{review.provider} · {review.model} · {outside?"Outside explanation allowed":"Passage only"}</small>
      <p>{prompt}</p>
      {!answer && <><blockquote>{quote}</blockquote><small>{pin?"Each future question":"Sending this request"} may count toward your model limits.</small></>}
    </>}
    {!answer && <small>{pin && remember ? "Save an encrypted reference on this device. Camus rechecks access before use. Disconnect to forget it." :
      pin ? "Applies until disconnected. Each reply is saved in this conversation. After a restart, review the passage again." :
      course ? "Save a guided course. The Guide and Reader can use this passage for future questions. You can revoke access in Study a passage." :
      save ? "Create slides and a quiz from the passage. Your current lesson stays unchanged. This restriction applies to generation only." :
      "Closing this view clears the result."}</small>}
    <div ref={status} aria-live="polite">
      {error && <span role="alert">{error}</span>}
      {answer && <Result answer={answer}/>}
      <div className="pdf-line">
        {!answer && <button type="button" disabled={busy || !prompt} onClick={submit}>
          {busy ? (review?"Working…":"Checking…") : !review ? "Review request" : pin ? "Use passage" : course ? "Create guided course" : save ? "Save lesson" : lesson ? "Create exercise" : "Find answer"}
        </button>}
        {(busy || review) && <button type="button" onClick={reset}>
          {busy?"Cancel":answer?"Another question":"Edit"}
        </button>}
      </div>
    </div>
  </section>;
}

function Result({answer}) {
  if (answer.bound) return <p>Passage connected. Close this panel and ask in Chat.</p>;
  if (answer.lessonId) return <a href={"/classroom/"+encodeURIComponent(answer.lessonId)}>Open new lesson</a>;
  if (answer.unsupported) return <p>This passage doesn’t answer that. Try another question or source.</p>;
  const {excerpt,gap,outsideExplanation}=answer;
  return <>
    <strong>{gap?"Fill in the blank":"From this passage"}</strong>
    <blockquote>{gap?excerpt.replace(gap,"_____"):excerpt}</blockquote>
    {gap && <details><summary>Reveal answer</summary>{gap}</details>}
    {outsideExplanation && <><strong>Outside explanation</strong><p>{outsideExplanation}</p></>}
  </>;
}
