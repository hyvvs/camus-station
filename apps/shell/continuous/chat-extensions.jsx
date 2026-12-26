"use client";
import {cloneElement, createContext, useContext, useLayoutEffect, useRef} from 'react';
import {createPortal} from 'react-dom';

export const ChatExtensionsContext = createContext(null);
const PrimaryComposer = createContext(false);

export function MainComposer({children}) {
  const draft=useRef(null);
  return <PrimaryComposer.Provider value={draft}>{children}</PrimaryComposer.Provider>;
}

export function useDraftInput(input) {
  const draft=useContext(PrimaryComposer);
  useLayoutEffect(()=>{
    if(!draft)return;
    draft.current=input;
    return ()=>{if(draft.current===input)draft.current=null;};
  },[draft,input]);
}

export function useTopicWriter(){
  const draft=useContext(PrimaryComposer);
  return topic=>{
    const input=draft?.current?.current;
    if(!input)throw Error();
    const previous=input.getValue();
    input.setValue(previous+(previous && !/\s$/.test(previous)?"\n":"")+topic);
  };
}

export function useMainComposer() {
  const primary = useContext(PrimaryComposer);
  const chat = useContext(ChatExtensionsContext);
  return primary && Boolean(chat);
}

// The list stays in the composer's React tree so it retains the native
// resource-reuse policy, translations, and the current draft's selection.
export function ConversationSkillPicker({count, children, fallback, proposal}) {
  const primary = useMainComposer();
  const chat = useContext(ChatExtensionsContext);
  const slot = chat?.skillSlot;
  if (!primary || !slot || slot.route !== chat.key) return fallback;
  return <>
    {slot.offer && proposal && createPortal(cloneElement(proposal,{tray:slot}),slot.open ? slot.body : slot.offer)}
    {count > 0 && createPortal(<small>{count}</small>, slot.badge)}
    {slot.open && createPortal(children(slot.close), slot.body)}
  </>;
}
