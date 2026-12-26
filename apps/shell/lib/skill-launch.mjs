// A study prompt is ordinary draft text. No option changes tools, routing or access.
export const studyChoices = {
  mode: {explain:"Explain",practice:"Practice",quiz:"Quiz",compare:"Compare",summarize:"Summarize"},
  level: {beginner:"Beginner",intermediate:"Intermediate",advanced:"Advanced"},
  format: {steps:"Step by step",outline:"Outline",table:"Table",brief:"Short answer"},
};
const flags = ["mode","with","count","level","format"];
const bad = error => ({error,text:""});

// Quoted topics and values may contain literal flag names. Only the
// enclosing quotes, escaped quotes and escaped backslashes are syntax.
function commandArgs(line,fields=[]){
  let positions=fields.length;
  let rest=line.trim();
  function take(){
    const quote=rest[0];
    if(quote!=='"' && quote!=="'"){
      const end=rest.search(positions?/\s/u:/\s+--(?=\S)/u);
      const value=end<0?rest:rest.slice(0,end);
      rest=end<0?"":rest.slice(end).trimStart();
      return value;
    }
    let value="";
    for(let i=1;i<rest.length;i++){
      const c=rest[i];
      if(c===quote){
        const boundary=positions?/^(?:\s|$)/u:/^(?:\s+--\S|$)/u;
        if(!boundary.test(rest.slice(i+1)))return null;
        rest=rest.slice(i+1).trimStart();
        return value;
      }
      value+=c==="\\" && (rest[i+1]===quote || rest[i+1]==="\\") ? rest[++i] : c;
    }
    return null;
  }
  const inputs=new Map();
  if(positions && !rest.startsWith("--")){
    for(let i=1;i<=positions;i++){
      if(rest.startsWith("--"))break;
      if(!rest)return bad("Provide "+positions+" arguments. Quote multi-word arguments.");
      const value=take();
      if(value===null)return bad("Check the quotes around argument "+i+".");
      inputs.set(fields[i-1].name,value);
    }
    if(!rest)return {topic:"",inputs};
    if(!rest.startsWith("--"))return bad("Too many arguments. Quote multi-word arguments.");
    // Remaining named flags share the same duplicate and value checks.
    // Positions always precede flags so multi-word flag values stay intact.
  }
  positions=0;
  const topic=/^--\S/u.test(rest)?"":take();
  if(topic===null)return bad("Check the quotes around the topic.");
  while(rest){
    const flag=/^--([a-z][a-z0-9_-]*)(?:=|\s+)/u.exec(rest);
    if(!flag || inputs.has(flag[1]))return bad("Check the flags. Give each flag one value.");
    rest=rest.slice(flag[0].length).trimStart();
    const value=/^--\S/u.test(rest)?"":take();
    if(value===null)return bad("Check the quotes around --"+flag[1]+".");
    if(!value.trim())return bad("Enter a value for --"+flag[1]+".");
    inputs.set(flag[1],value);
  }
  return {topic,inputs};
}

// Native pickers search action names and labels too. Return each match
// with its own package, never infer authority from a command name.
export function pickerActions(choices,filter){
  const needle=filter.trim().toLocaleLowerCase().replace(/^\//,"").replaceAll("/",":");
  if(!needle)return [];
  return choices.flatMap(row=>row.launcher.commands
    .filter(action=>action.name.includes(needle) || action.label.toLocaleLowerCase().includes(needle))
    .map(action=>({row,action})));
}

export function commandSuggestions(topic,launcher){
  if(!/^\/[a-z0-9_:/-]*$/u.test(topic.trim()))return [];
  const query=topic.trim().slice(1).replaceAll("/",":");
  return launcher.commands.filter(item=>item.name.startsWith(query));
}

export function commandExample(item){
  if(item.template)return ["/"+item.name,...item.fields.map(f=>JSON.stringify(f.label)),
    ...(item.template.includes("$ARGUMENTS")?["…"]:[])].join(" ");
  return ["/"+item.name,...item.fields.map(field=>{
    const example=field.options?.[0] || (field.type==="number"?"1":"…");
    return "--"+field.name+" "+(/[\s"\\]|^--/u.test(example)?JSON.stringify(example):example);
  })].join(" ");
}

// A package can describe named inputs for its instructions. Never pass raw
// command text to a native parser or execute a command from a manifest.
export function commandPrompt(raw,launcher,command="",values={}){
  if(typeof raw!=="string" || raw.length>1500 || /[\u0000-\u001f]/u.test(raw))
    return bad("Use a single line of up to 1,500 characters.");
  const typed=/^\/([a-z][a-z0-9_:/-]*)(?:\s+|$)/u.exec(raw.trim());
  if(!command && !typed)return raw.trim()==="/"?bad("Choose an action from this skill."):null;
  if(typed && command)return bad("Choose the plain question option before typing a command.");
  const name=typed?typed[1].replaceAll("/",":"):command;
  const item=launcher.commands.find(option=>option.name===name);
  if(!item)return bad("Choose a command listed for this skill.");
  const tail=typed?raw.trim().slice(typed[0].length):"";
  if(typed && (tail==="--help" || tail==="-h"))
    return {...bad("Choose an action or enter its inputs to continue."),help:item};
  const args=typed ? commandArgs(tail,item.template?item.fields:[]) :
    {topic:raw.trim(),inputs:new Map(Object.entries(values))};
  if(args.error)return args;
  const {topic,inputs}=args;
  if([...inputs.keys()].some(key=>!item.fields.some(field=>field.name===key)))
    return bad("Use only the flags shown for this command.");
  const safe=s=>typeof s==="string" && s.length<=1500 && !/[\u0000-\u001f]|(?:^|\s)[@/]\S/u.test(s);
  if(!safe(topic))return bad("Keep mentions and other commands in the native draft.");
  const lines=[item.label+" ("+item.name+")"];
  if(topic)lines.push(topic);
  for(const field of item.fields){
    const source=inputs.get(field.name) ?? "";
    if(!safe(source))return bad("Check “"+field.label+"”.");
    const value=source.trim();
    if(!value && !field.required)continue;
    if(!value || value.length>320 ||
       (field.type==="choice" && !field.options.includes(value)) ||
       (field.type==="number" && !/^[1-9]\d{0,3}$/u.test(value)))
      return bad("Check “"+field.label+"”"+(field.type==="number"?". Use a number from 1 to 9999.":"."));
    inputs.set(field.name,value);
    lines.push(field.label+": "+value);
  }
  if(item.template){
    const rest=item.template.includes("$ARGUMENTS");
    if(rest && !topic)return bad("Add a topic or question for this action.");
    // One literal pass. User text is never reinterpreted as a placeholder.
    const filled=item.template.replace(/\$(ARGUMENTS|[1-6])\b/gu,
      (_,slot)=>slot==="ARGUMENTS"?topic:inputs.get(item.fields[Number(slot)-1].name));
    if(filled.length>1500 || !filled.split("\n").every(safe))return bad("Check the action text and shorten its arguments.");
    lines.splice(0,lines.length,filled,...(!rest && topic?[topic]:[]));
  }
  const text=lines.join("\n");
  return text.length<=1500?{text,error:"",structured:true}:bad("Shorten the prompt to 1,500 characters.");
}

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
