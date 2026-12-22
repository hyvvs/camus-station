// A study prompt is ordinary draft text. No option changes tools, routing or access.
export const studyChoices = {
  mode: {explain:"Explain",practice:"Practice",quiz:"Quiz",compare:"Compare",summarize:"Summarize"},
  level: {beginner:"Beginner",intermediate:"Intermediate",advanced:"Advanced"},
  format: {steps:"Step by step",outline:"Outline",table:"Table",brief:"Short answer"},
};
const flags = ["mode","with","count","level","format"];
const bad = error => ({error,text:""});

export function studyPrompt(raw, fields={}) {
  if(typeof raw!=="string" || raw.length>1500 || /[\u0000-\u001f]/u.test(raw))
    return bad("Use a single line of up to 1,500 characters.");
  const parts=raw.trim().split(/(?:^|\s+)--(?=\S)/u);
  let topic=parts.shift();
  const values={};
  for(const [key,value] of Object.entries(fields)){
    if(!flags.includes(key) || typeof value!=="string")return bad("Check the study options.");
    if(value.trim())values[key]=value.trim();
  }
  if(parts.length && Object.keys(values).length)return bad("Use either typed flags or the form. Clear one to continue.");
  for(const entry of parts){
    const pair=/^([a-z]+)(?:=|\s+)(.+)$/u.exec(entry);
    if(!pair || !flags.includes(pair[1]))return bad("Use --mode, --with, --count, --level or --format followed by a value.");
    const [,key,value]=pair;
    if(Object.hasOwn(values,key))return bad("Use each flag once.");
    if(value.startsWith('"')!==value.endsWith('"'))return bad("Close the quoted option.");
    values[key]=value.replace(/^"(.*)"$/u,"$1").trim();
    if(!values[key])return bad("Enter a value for --"+key+".");
  }
  const {mode,level,format,count,with:other}=values;
  if(Object.keys(values).length && !topic)return bad("Add a topic for these options.");
  for(const key of Object.keys(studyChoices)){
    if(values[key] && !Object.hasOwn(studyChoices[key],values[key]))return bad("Choose a valid "+key+" from Study options.");
  }
  if(mode==="compare" && !other)return bad("Enter another topic to compare.");
  if(other && (mode!=="compare" || other.length>250 || /[\u0000-\u001f]/u.test(other)))
    return bad("Use Compare with another topic of up to 250 characters.");
  if(count && (!["practice","quiz"].includes(mode) || !/^(?:[1-9]|10)$/u.test(count)))
    return bad("Choose Quiz or Practice and enter a count from 1 to 10.");
  if([topic,other || ""].some(s=>/(^|\s)[/@]\S/u.test(s)))return bad("Add commands and mentions directly in the draft.");
  const instructions=[];
  if(mode)instructions.push("Activity: "+studyChoices.mode[mode]+(other?" with "+other:""));
  if(count)instructions.push((mode==="quiz"?"Questions: ":"Exercises: ")+count);
  if(level)instructions.push("Level: "+studyChoices.level[level]);
  if(format)instructions.push("Format: "+studyChoices.format[format]);
  const text=[topic,...instructions].join("\n");
  if(text.length>1500)return bad("Shorten the topic and options to 1,500 characters combined.");
  return {text,error:"",structured:instructions.length>0};
}
