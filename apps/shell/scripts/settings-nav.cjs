const routes=require("../lib/settings-routes.json");
exports.chooseSetting=async(page,id)=>{
 const nav=page.locator('[data-camus-settings-nav]:visible'),link=nav.locator('[data-settings-id="'+id+'"]');
 if(!await link.isVisible()){
  const browse=nav.getByRole("button",{name:"Browse settings",exact:true});if(await browse.isVisible())await browse.click();
  const row=routes.find(row=>row.id===id);if(!row)throw new Error("Unknown settings destination");
  const expand=nav.locator('[data-settings-group="'+row.group+'"] .settings-group-toggle');if(await expand.getAttribute("aria-expanded")==="false")await expand.click();
 }
 await link.waitFor({state:"visible"});await link.click();
};
