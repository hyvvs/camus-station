// Only a fresh /citation/print response belongs here. Build a clean, same-origin
// print document so a modal, sidebar or neighboring conversation cannot print.
const layout = `
  @page { margin: 18mm 18mm 20mm; }
  * { box-sizing: border-box }
  html { color-scheme: only light; background: white; color: #17212b; }
  body { margin: 0; font: 10pt/1.5 "Segoe UI", Arial, sans-serif; overflow-wrap: anywhere; }
  header { display: flex; align-items: baseline; justify-content: space-between;
           padding-bottom: 10pt; border-bottom: 1.5pt solid #263948; break-after: avoid; }
  h1 { margin: 0; font: 500 21pt/1.3 Georgia, serif; }
  b { font-size: 10pt; letter-spacing: .05em; }
  article { break-inside: avoid; border-bottom: .6pt solid #aeb9c4; padding: 18pt 0; }
  h2 { margin: 0; font-size: 10pt; line-height: 1.4; color: #294b68; break-after: avoid; }
  blockquote { margin: 12pt 0; white-space: pre-wrap; font: 13pt/1.55 Georgia, serif;
               border-left: 2pt solid #496883; padding-left: 13pt; orphans: 3; widows: 3; }
  p { margin: 6pt 0 0; }
  aside { margin-top: 8pt; font-weight: 600; color: #713913; }
  code { display: block; font: 8.5pt/1.6 Consolas, monospace; color: #35485b; }
  footer { margin-top: 14pt; font-size: 9pt; color: #3a5265; break-inside: avoid; }
`;

function build(doc, {rows,omitted}) {
  doc.title = "Camus Station - Sources";
  doc.documentElement.lang = "en";
  function add(parent, name, text="") {
    const node=doc.createElement(name);
    node.textContent=text;
    parent.append(node);
    return node;
  }
  add(doc.head,"style",layout);
  const title=add(doc.body,"header");
  add(title,"h1",rows[0].passage?"Lesson sources":"Source passage");
  add(title,"b","Camus Station");
  if (omitted) add(doc.body,"aside",omitted+(omitted===1
    ?" edited or unavailable passage omitted.":" edited or unavailable passages omitted."));
  for (const row of rows) {
    const article=add(doc.body,"article");
    add(article,"h2",(row.passage?"Passage "+row.passage+"  /  ":"")+row.location);
    add(article,"blockquote",row.excerpt).dir="auto";
    add(article,"code","Camus ref "+row.reference);
    add(article,"code","Edition "+row.edition);
    for(const notice of row.notices) add(article,"aside",notice);
  }
  add(doc.body,"footer","To check the original, paste a Camus ref into Open a Camus reference in Search & compare. Access is checked again when you open it.");
}

export function printCitations(data) {
  const frame=document.createElement("iframe");
  frame.setAttribute("aria-hidden","true");
  frame.tabIndex=-1;
  frame.style.cssText="position:fixed;left:-10000px;top:0;width:800px;height:1100px;border:0;pointer-events:none";
  document.body.append(frame);
  let timer;
  function cleanup() {
    clearTimeout(timer);
    frame.remove();
  }
  try {
    const view=frame.contentWindow;
    build(view.document,data);
    view.addEventListener("afterprint",cleanup,{once:true});
    // Some webviews provide no afterprint event when a print is cancelled.
    timer=setTimeout(cleanup,120000);
    view.print();
  } catch (error) {
    cleanup();
    throw error;
  }
}
