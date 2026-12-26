"use client";
import {commandExample,commandSuggestions,studyChoices} from "../lib/skill-launch.mjs";
import css from "./study-options.module.css";

export function CommandOptions({launcher,command,values,change,busy,topic,help}){
  const item=launcher.commands.find(c=>c.name===command);
  const suggestions=command?[]:commandSuggestions(topic,launcher);
  return <section className={css.options} onKeyDown={event=>event.stopPropagation()}>
    {help && <div role="status" className={css.help}>
      <strong>{help.label}</strong> <code>{commandExample(help)}</code>
      {help.hint && <p dir="auto">{help.hint}</p>}
      {help.fields.map(field=><p key={field.name}><code>--{field.name}</code> · {field.label}
        {field.required?" (required)":""}{field.options?" · "+field.options.join(" / "):""}</p>)}
      <button type="button" disabled={busy} onClick={()=>change({command:help.name,topic:"",values:{}})}>Use this action</button>
    </div>}
    {suggestions.length>0 && <div role="group" aria-label="Matching skill actions" className={css.suggestions}>
      {suggestions.map(action=><button type="button" disabled={busy} key={action.name}
        onClick={()=>change({command:action.name,topic:"",values:{}})}>
        /{action.name} · {action.label}
      </button>)}
    </div>}
    <fieldset disabled={busy}>
      <label>Skill action
        <select value={command} onChange={event=>change({command:event.target.value,values:{},...(suggestions.length || help?{topic:""}:{})})}>
          <option value="">Plain question</option>
          {launcher.commands.map(c=><option key={c.name} value={c.name}>{c.label} (/{c.name})</option>)}
        </select>
      </label>
      {item?.fields.map(field=>{
        const props={value:Object.hasOwn(values,field.name)?values[field.name]:"",required:!!field.required,
          onChange:event=>change({values:{...values,[field.name]:event.target.value}})};
        return <label key={field.name}>{field.label}{field.required?" *":""}
          {field.type==="choice" ? <select {...props}><option value="">Choose…</option>
            {field.options.map(choice=><option key={choice}>{choice}</option>)}</select> :
            <input {...props} inputMode={field.type==="number"?"numeric":"text"} dir="auto" maxLength={field.type==="number"?4:320}/>}
        </label>;
      })}
    </fieldset>
    {item?.hint && <p dir="auto">{item.hint}</p>}
    {item?.template && <p className={css.template} dir="auto">{item.originalTemplate || item.template}</p>}
    {item && <p>To type this in Plain question, use <code>{commandExample(item)}</code></p>}
  </section>;
}

export function StudyOptions({fields,change,prompt,busy,expanded,expand}) {
  const update=(key,value)=>change({...fields,[key]:value,
    ...(key==="mode"?{with:"",count:""}:{})});
  return <section className={css.options} onKeyDown={event=>event.stopPropagation()}>
    <details open={expanded}>
      {/* In a recoverable draft, save the disclosure on activation. A queued
          native toggle can arrive after the next field edit or a reload. */}
      <summary onClick={expand ? event=>{
        event.preventDefault();
        expand(!expanded);
      } : undefined}>Study options</summary>
      <fieldset disabled={busy}>
        {Object.entries(studyChoices).map(([key,choices])=><label key={key}>
          {{mode:"Activity",level:"Current level",format:"Response format"}[key]}
          <select value={fields[key] || ""} onChange={event=>update(key,event.target.value)}>
            <option value="">Use skill default</option>
            {Object.entries(choices).map(([value,label])=><option key={value} value={value}>{label}</option>)}
          </select>
        </label>)}
        {fields.mode==="compare" && <label>Compare with<input dir="auto" maxLength={250}
          value={fields.with || ""} onChange={event=>update("with",event.target.value)}/></label>}
        {["quiz","practice"].includes(fields.mode) && <label>Count (1–10)<input inputMode="numeric"
          maxLength={2} value={fields.count || ""} onChange={event=>update("count",event.target.value)}/></label>}
      </fieldset>
      <p>Or type flags after the topic, such as <code>--mode quiz --count 3 --level beginner --format brief</code> or <code>--mode compare --with ice</code>.</p>
    </details>
    {prompt.structured && <output aria-label="Draft preview" dir="auto">{prompt.text}</output>}
  </section>;
}
