const assert=require("node:assert/strict");

// Capture only the new print frame. Chromium then prints that exact document
// to a PDF in an isolated tab, without ever opening the host print dialog.
async function watchPrint(page) {
  await page.evaluate(()=>{
    const insert=Element.prototype.append;
    window.printCalls=[];
    Element.prototype.append=function(...nodes){
      const result=insert.apply(this,nodes);
      for(const node of nodes) {
        if(node instanceof HTMLIFrameElement && node.getAttribute("aria-hidden")==="true"){
          const view=node.contentWindow;
          view.print=()=>{
            window.printCalls.push(view.document.documentElement.outerHTML);
            view.dispatchEvent(new Event("afterprint"));
          };
        }
      }
      return result;
    };
    window.restorePrint=()=>{Element.prototype.append=insert;};
  });
}

async function readPrintedPages(pdf) {
  const {pathToFileURL}=require("node:url");
  const path=require("node:path");
  const web=path.resolve(__dirname,"../../upstream/deeptutor/web");
  const modulePath=require.resolve("pdfjs-dist/legacy/build/pdf.mjs",{paths:[web]});
  const {getDocument}=await import(pathToFileURL(modulePath).href);
  const job=getDocument({data:new Uint8Array(pdf),isEvalSupported:false});
  try {
    const doc=await job.promise;
    const pages=[];
    for(let i=1;i<=doc.numPages;i++){
      const page=await doc.getPage(i);
      const {items}=await page.getTextContent();
      const bounds=page.getViewport({scale:1});
      for(const item of items.filter(it=>it.str?.trim())) {
        const [x,y]=item.transform.slice(-2);
        assert(x>0 && x+item.width<=bounds.width && y>0 && y+item.height<=bounds.height);
      }
      pages.push(items.map(it=>it.str).join(""));
    }
    return pages;
  } finally {await job.destroy();}
}

async function capturePrint(page,action,path,quotes,omitted=0) {
  await watchPrint(page);
  try {
    await action.click();
    await page.waitForFunction(()=>window.printCalls.length===1,null,{timeout:30000});
    assert.equal(await page.locator('iframe[aria-hidden="true"][style*="-10000px"]').count(),0);
    const html=await page.evaluate(()=>window.printCalls[0]);
    const proof=await page.context().browser().newPage();
    try {
      await proof.route("**/*",route=>route.abort());
      await proof.setContent("<!DOCTYPE html>"+html);
      assert.equal(await proof.locator("script,img,iframe,button,form").count(),0);
      assert.deepEqual(await proof.locator("blockquote").allTextContents(),quotes);
      const text=await proof.locator("body").textContent();
      assert.equal(text.includes("passage omitted") || text.includes("passages omitted"),!!omitted);
      if(omitted) assert(text.includes(omitted+" edited or unavailable"));
      assert.equal((text.match(/Camus ref [a-f0-9]{24}/g)||[]).length,quotes.length);
      assert.equal((text.match(/Edition [a-f0-9]{64}/g)||[]).length,quotes.length);
      const pdf=await proof.pdf({path,format:"A4",printBackground:true});
      assert.equal(pdf.toString("ascii",0,5),"%PDF-");
      const pages=await readPrintedPages(pdf);
      const compact=s=>s.replace(/\s/g,"");
      assert.equal(compact(pages.join("")),compact(text));
      if(quotes.length===5 && quotes.every(s=>s.length>280)) {
        assert(pages.length>1);
        for(const quote of quotes) assert(pages.some(s=>compact(s).includes(compact(quote))));
      }
      return text;
    } finally {await proof.close();}
  } finally {await page.evaluate(()=>window.restorePrint());}
}
module.exports={watchPrint,capturePrint,readPrintedPages};
