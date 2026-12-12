// Test-only equivalent of Playwright's serviceWorkers:block init script.
// Access itself throws in opaque sandboxed frames; keep the native sandbox.
module.exports=function blockServiceWorkerRegistration(){
 let worker;try{worker=navigator.serviceWorker;}catch{return;}
 if(worker)worker.register=async()=>{throw new Error('Service worker registration blocked by test');};
};
