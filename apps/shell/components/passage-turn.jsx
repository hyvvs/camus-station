"use client";
import {useEffect, useRef, useState} from "react";

// A one-use interaction in the current study dialog. No chat draft, lesson
// editor, history, tool configuration or learner memory is read or written.
export default function PassageTurn({recipient, source, mark}) {
  const lesson = recipient.reference.engine==="classroom";
  const [question,change] = useState("");
  const [outside,allow] = useState(false);
  const [review,confirm] = useState(null);
  const [answer,show] = useState(null);
  const [error,warn] = useState("");
  const [busy,wait] = useState(false);
  const request = useRef(null);
  const status = useRef(null);
  const {page,start,quote,citationId} = mark;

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
    if (request.current || !question.trim()) return;
    const controller=request.current=new AbortController();
    wait(true);warn("");
    try {
      const options={
        recipient, ...source.range, sha256:source.sha256, citation:{page,start,quote,citationId},
        mode:outside?"allow-outside":"sources-only", question:question.trim(),
        ...(review ? {scope:review.scope} : {})
      };
      const result=await source.run.turn(review?"generate":"review",options,controller.signal);
      if (controller.signal.aborted) return;
      if (review) show(result.answer);
      else confirm(result);
    } catch (e) {
      if (!controller.signal.aborted) {confirm(null);warn(e.message || "Review this passage again.");}
    } finally {
      if (!controller.signal.aborted) {request.current=null;wait(false);}
    }
  }

  return <section className="passage-turn" aria-label="Passage study" data-recall={answer?.gap ? "true":undefined}>
    <strong>{lesson?"Recall exercise":"Ask this passage"}</strong>
    {!review ? <>
      <label>{lesson?"Topic to practise":"Question"}
        <textarea value={question} maxLength={1000} rows={2} disabled={busy}
          onChange={event=>change(event.target.value)}/>
      </label>
      <label><input type="checkbox" checked={outside} disabled={busy}
        onChange={event=>allow(event.target.checked)}/>Include a separate explanation from outside the passage</label>
      <small>Only your prompt and the highlighted text go to the model. No chat history, memory or tools.
        Closing this view clears the result.</small>
    </> : <>
      <small>{review.provider} · {review.model} · {outside?"Outside explanation allowed":"Passage only"}</small>
      <p>{question.trim()}</p>
      {!answer && <><blockquote>{quote}</blockquote><small>Sending this request may count toward your model limits.</small></>}
    </>}
    <div ref={status} aria-live="polite">
      {error && <span role="alert">{error}</span>}
      {answer && <Result answer={answer}/>}
      <div className="pdf-line">
        {!answer && <button type="button" disabled={busy || !question.trim()} onClick={submit}>
          {busy ? (review?"Working…":"Checking…") : !review ? "Review request" : lesson ? "Create exercise" : "Find answer"}
        </button>}
        {(busy || review) && <button type="button" onClick={reset}>
          {busy?"Cancel":answer?"Another question":"Edit"}
        </button>}
      </div>
    </div>
  </section>;
}

function Result({answer}) {
  if (answer.unsupported) return <p>This passage doesn’t answer that. Try another question or source.</p>;
  const {excerpt,gap,outsideExplanation}=answer;
  return <>
    <strong>{gap?"Fill in the blank":"From this passage"}</strong>
    <blockquote>{gap?excerpt.replace(gap,"_____"):excerpt}</blockquote>
    {gap && <details><summary>Reveal answer</summary>{gap}</details>}
    {outsideExplanation && <><strong>Outside explanation</strong><p>{outsideExplanation}</p></>}
  </>;
}
