"use client";
import {useId,useLayoutEffect,useRef} from 'react';
import {SettingRow as OriginalRow} from '@native-tutor-settings-shared';
export * from '@native-tutor-settings-shared';
export function SettingRow(props){
 const id=useId(),ref=useRef(null);
 useLayoutEffect(()=>{const nodes=[...ref.current.querySelectorAll('input:not([type="hidden"]),select,textarea,[role="switch"],[role="combobox"]')].filter(e=>e.getAttribute('aria-hidden')!=='true'&&!e.hidden);
  if(nodes.length===1){const node=nodes[0];if(!node.getAttribute('aria-label')&&!node.getAttribute('aria-labelledby')&&!node.labels?.length)node.setAttribute('aria-labelledby',id);}
 });
 return <OriginalRow {...props} control={<div ref={ref}><label className="sr-only" id={id}>{props.title}</label>{props.control}</div>}/>;
}
