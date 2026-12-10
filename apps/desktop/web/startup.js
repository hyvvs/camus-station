const status=document.getElementById("status"),retry=document.getElementById("retry"),help=document.getElementById("help");
async function openWorkspace(){document.body.classList.add("busy");status.textContent="Opening your workspace…";try{await window.__TAURI_INTERNALS__.invoke("connect_runtime");}catch(error){status.textContent=String(error);document.body.classList.remove("busy");}}
retry.addEventListener("click",openWorkspace);help.addEventListener("click",()=>window.__TAURI_INTERNALS__.invoke("open_setup_guide").catch(error=>{status.textContent=String(error);}));openWorkspace();
