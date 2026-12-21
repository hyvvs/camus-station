"use client";
import {createContext, useContext} from 'react';
import {createPortal} from 'react-dom';

export const ChatExtensionsContext = createContext(null);
const PrimaryComposer = createContext(false);

export function MainComposer({children}) {
  return <PrimaryComposer.Provider value={true}>{children}</PrimaryComposer.Provider>;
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
    {!slot.open && slot.offer && createPortal(proposal,slot.offer)}
    {count > 0 && createPortal(<small>{count}</small>, slot.badge)}
    {slot.open && createPortal(children(slot.close), slot.body)}
  </>;
}
