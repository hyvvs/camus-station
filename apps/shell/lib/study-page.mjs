// Reconstruct only study content. Never serialize the source DOM or run
// author code. The only program in the opaque frame belongs to Camus.
const elements=new Set(("h1 h2 h3 h4 h5 h6 p br hr ol ul li blockquote pre code em strong b i u small span div section article "+
  "figure figcaption table caption thead tbody tfoot tr td th details summary label input select option textarea sub sup mark").split(" "));
const escape=value=>value.replaceAll("&","&amp;").replaceAll("<","&lt;").replaceAll(">","&gt;").replaceAll('"',"&quot;");

function rebuild(source){
  const template=document.createElement("template");
  template.innerHTML=source;
  let remaining=6000;
  function paint(node,depth){
    if(--remaining<0 || depth>48)throw new RangeError();
    if(node.nodeType===3)return escape(node.data);
    if(node.nodeType!==1 || node.namespaceURI!=="http://www.w3.org/1999/xhtml")return "";
    const tag=node.localName;
    if(/^(script|style|template|noscript|iframe|object|embed|title|canvas|video|audio|picture)$/u.test(tag))return "";
    const attr=key=>escape((node.getAttribute(key)||"").slice(0,200));
    const label=attr("aria-label")?' aria-label="'+attr("aria-label")+'"':"";
    if(tag==="input"){
      const type=node.type;
      if(!["radio","checkbox","text","number","range"].includes(type))return "";
      const bounds=["min","max","step"].map(k=>node.hasAttribute(k)?' '+k+'="'+attr(k)+'"':"").join("");
      return '<input type="'+type+'" autocomplete="off" name="study-'+attr("name")+'" value="'+attr("value")+'" placeholder="'+
        attr("placeholder")+'"'+bounds+label+(node.hasAttribute("checked")?" checked":"")+'>';
    }
    if(tag==="button"){
      const key=node.hasAttribute("data-camus-copy")?"copy":"reply";
      const text=escape(node.textContent.trim().slice(0,250));
      return '<button type="button" data-choice="'+key+'" value="'+(attr("data-camus-"+key)||text)+'">'+text+'</button>';
    }
    const inner=Array.from(node.childNodes,child=>paint(child,depth+1)).join("");
    if(!elements.has(tag))return inner;
    const state=tag==="details" && node.hasAttribute("open")?" open":tag==="option" && node.hasAttribute("selected")?" selected":"";
    return "<"+tag+state+label+">"+inner+(/^(br|hr)$/u.test(tag)?"":"</"+tag+">");
  }
  return Array.from(template.content.childNodes,node=>paint(node,0)).join("");
}

export function pageRequest(event,frame,token){
  const data=event.data;
  if(!frame || event.source!==frame || event.origin!=="null" || !token || !data || Object.keys(data).length!==4 ||
    data.tag!=="camus-study" || data.token!==token || !["reply","copy"].includes(data.action) ||
    typeof data.text!=="string" || !data.text.trim() || data.text.length>1500)return null;
  return {action:data.action,text:data.text.trim()};
}

export function plainReply(text){
  return typeof text==="string" && !!text.trim() && text.length<=1500 && !/(?:^|\s)[@/]\S|[\u0000-\u0008\u000b-\u001f\u007f]/u.test(text);
}

export function studyDocument(source,card,dark){
  if(typeof source!=="string" || source.length>524288)throw new RangeError();
  const random=()=>Array.from(crypto.getRandomValues(new Uint8Array(16)),n=>n.toString(16).padStart(2,"0")).join("");
  const token=random(), nonce=random();
  const body=card?'<h2>Recall the idea</h2><p>Explain it in your own words, then compare.</p>'+
    '<details><summary>Reveal answer</summary><pre>'+escape(source)+'</pre></details>':rebuild(source);
  const csp="default-src 'none'; script-src 'nonce-"+nonce+"'; style-src 'nonce-"+nonce+"'; base-uri 'none'; form-action 'none'";
  const style=`
    :root{color-scheme:light;--bg:#f4f7fa;--ink:#172a38;--line:#c7d4df;--accent:#245dbd;--on:#fff;--quiet:#fff}
    :root[data-dark="true"]{color-scheme:dark;--bg:#162128;--ink:#e7eef4;--line:#40515b;--accent:#a5ccff;--on:#102233;--quiet:#21313b}
    *{box-sizing:border-box}
    body{margin:0;padding:clamp(14px,3vw,26px);background:var(--bg);color:var(--ink);font:15px/1.55 system-ui;overflow-wrap:anywhere;accent-color:var(--accent)}
    main,footer{max-width:70ch;margin:auto}main>:first-child{margin-top:0}
    h1,h2,h3{letter-spacing:-.03em;line-height:1.2;margin-bottom:.6em}
    pre{white-space:pre-wrap;font:inherit}table{border-collapse:collapse}
    td,th{border:1px solid var(--line);padding:4px}summary,button{cursor:pointer;font-weight:600}
    label{display:inline-flex;align-items:center;gap:6px;max-width:100%;margin-inline-end:10px}
    textarea,input,button,select{color:inherit;background:var(--quiet);font:inherit;max-width:100%;border-radius:10px;border:1px solid var(--line)}
    input:not([type=checkbox],[type=radio]),select,button,textarea{padding:7px 11px}
    button{font-size:14px;font-weight:550;margin:4px 6px 4px 0}
    button:hover{border-color:var(--accent)}:focus-visible{outline:2px solid var(--accent);outline-offset:2px}
    footer{margin-top:20px;border-top:1px solid var(--line);padding-top:14px}
    footer label{display:block;font-size:14px}footer textarea{display:block;width:100%;margin-block:6px;resize:vertical}
    footer button:first-of-type{background:var(--accent);color:var(--on);border-color:transparent}
  `;
  const program='const answer=document.querySelector("footer textarea");'+
     'window.addEventListener("message",e=>{if(e.source===parent&&e.data?.token==="'+token+'"&&typeof e.data.dark==="boolean")document.documentElement.dataset.dark=e.data.dark;});'+
    'function review(action,text){if(text.trim())parent.postMessage({tag:"camus-study",token:"'+token+'",action,text:text.slice(0,1500)},"*");}'+
    'document.addEventListener("click",event=>{const b=event.target.closest("button");if(!event.isTrusted||!b)return;'+
    'if(b.dataset.choice){review(b.dataset.choice,b.value);return}'+
    'if(b.id==="copy"){review("copy",String(getSelection()).trim()||answer.value);return;}'+
    'const inputs=document.querySelectorAll("main input, main select, main textarea");'+
    'const parts=Array.from(inputs,x=>x.type==="radio"||x.type==="checkbox"?x.checked?x.value||x.parentElement.innerText:"":x.value);'+
    'const value=[...parts,answer.value].filter(Boolean).join("\\n");if(!value.trim())answer.focus();else review("reply",value);});';
  const html='<!doctype html><html data-dark="'+!!dark+'"><head><meta charset="utf-8"><meta http-equiv="Content-Security-Policy" content="'+csp+'">'+
    '<style nonce="'+nonce+'">'+style+'</style></head><body><main>'+body+'</main><footer>'+
    '<label>Your response<textarea rows="2" maxlength="1500" autocomplete="off"></textarea></label>'+
    '<button type="button">Review reply</button><button type="button" id="copy">Review copy</button></footer>'+
    '<script nonce="'+nonce+'">'+program+'</script></body></html>';
  return {html,token};
}
