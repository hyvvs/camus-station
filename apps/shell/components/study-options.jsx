"use client";
import {studyChoices} from "../lib/skill-launch.mjs";
import css from "./study-options.module.css";

export function StudyOptions({fields,change,prompt,busy,expanded,expand}) {
  const update=(key,value)=>change({...fields,[key]:value,
    ...(key==="mode"?{with:"",count:""}:{})});
  return <section className={css.options} onKeyDown={event=>event.stopPropagation()}>
    <details open={expanded} onToggle={event=>{
      if(expand && event.currentTarget.open!==expanded)expand(event.currentTarget.open);
    }}>
      <summary>Study options</summary>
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
