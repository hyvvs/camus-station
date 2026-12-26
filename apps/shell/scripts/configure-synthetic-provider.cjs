// Real canonical Settings flow, scoped to the disposable model fixture.
const assert=require('node:assert/strict');
module.exports.configureSyntheticProvider=async({page,at})=>{
 await page.locator('.account-button[href$="/settings/connections"]').click();await at('/settings/connections','shell');await page.locator('[data-connections-ready="true"]').waitFor();
 await page.getByRole('button',{name:'Add provider',exact:true}).click();await page.getByLabel('Name',{exact:true}).fill('Continuous verification');await page.getByLabel('Provider type',{exact:true}).selectOption('ollama');await page.getByLabel('API endpoint',{exact:true}).fill('http://model-fixture:9001/v1');await page.getByLabel('API key',{exact:true}).fill('synthetic-fixture-key');await page.getByLabel('Model IDs',{exact:true}).fill('study-model');await page.getByRole('button',{name:'Save provider',exact:true}).click();
 const provider=page.locator('.connection-card').filter({has:page.getByRole('heading',{name:'Continuous verification',exact:true})});await provider.getByLabel('Learning model',{exact:true}).selectOption('study-model');await provider.getByRole('button',{name:'Use for learning',exact:true}).click();const reviewDialog=page.getByRole('dialog');await reviewDialog.getByRole('button',{name:'Apply model',exact:true}).click();await page.getByRole('button',{name:'Restore previous defaults',exact:true}).waitFor();
 const learning=await page.evaluate(async()=>(await(await fetch('/gateway/connections')).json()).learning);assert.ok(learning.review);
 return learning;
};
