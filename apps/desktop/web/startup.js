const status=document.getElementById("status"),retry=document.getElementById("retry"),help=document.getElementById("help"),setup=document.getElementById("setup");
async function openWorkspace(command="connect_runtime"){
 document.body.classList.add("busy");status.textContent=command==="setup_runtime"?"Choose the original service bundle manifest…":"Opening your workspace…";
 try{await window.__TAURI_INTERNALS__.invoke(command);}catch(error){status.textContent=String(error);document.body.classList.remove("busy");}
}
retry.addEventListener("click",()=>openWorkspace());
setup.addEventListener("click",()=>openWorkspace("setup_runtime"));
help.addEventListener("click",()=>window.__TAURI_INTERNALS__.invoke("open_setup_guide").catch(error=>{status.textContent=String(error);}));
openWorkspace();
