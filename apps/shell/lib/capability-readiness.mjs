const families = [
 ["Chat and study", "llm", "classroom"],
 ["Background tasks", "task", "agent"],
 ["Lesson planning", null, "course.outline"],
 ["Embeddings", "embedding", null],
 ["Web search", "search", "webSearch"],
 ["Speech output", "tts", "tts"],
 ["Speech input", "stt", "asr"],
 ["Images", "imagegen", "image"],
 ["Video", "videogen", "video"],
];
export const readinessLabels = Object.freeze({configured:"Configured",follows_chat:"Follows chat",disabled:"Off",unavailable:"Unavailable",needs_setup:"Needs setup",not_selected:"Not selected",needs_reconnect:"Reconnect required",plan_access_needed:"Plan access needed",browser:"Browser speech",forbidden:"Access restricted"});
const roleNames = {llm:"Default text model","material.chapters":"Material chapters","course.research":"Lesson research","course.outline":"Lesson outline","course.agents":"Teaching agents","course.content":"Lesson content","course.content.slide":"Slides","course.content.quiz":"Quizzes","course.content.interactive":"Interactive activities","course.content.pbl":"Project learning","course.actions":"Lesson actions",classroom:"Classroom discussions",agent:"Agent tools","agent.title":"Conversation titles",tts:"Speech output",asr:"Speech input",image:"Images",video:"Video",webFetch:"Web pages",webSearch:"Web search",document:"Documents"};
export function roleName(id){return roleNames[id] || id;}
export function readinessCell(engine,id){
 if(!id)return null;
 const row=engine?.rows?.find(row=>row.id===id);
 if(engine?.status!=="available" || !row)return {id,status:engine?.status==="forbidden"?"forbidden":"unavailable"};
 return {...row,status:Object.hasOwn(readinessLabels,row.status)?row.status:"unavailable"};
}
export function readinessRows(report){
 const tutor=report?.engines?.find(e=>e.engine==="tutor"),classroom=report?.engines?.find(e=>e.engine==="classroom");
 return families.map(([label,t,c])=>({label,tutor:readinessCell(tutor,t),classroom:readinessCell(classroom,c)}));
}
