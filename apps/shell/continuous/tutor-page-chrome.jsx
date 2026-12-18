"use client";
import {useContext} from 'react';
import {PageBarSlot as NativePageBarSlot} from '@native-tutor-page-chrome';
import {ChatExtensionsContext} from './chat-extensions.jsx';
import {NativeChatSkills} from '../components/native-chat-skills.jsx';
export * from '@native-tutor-page-chrome';
export function PageBarSlot({children,...props}){
 const chat=useContext(ChatExtensionsContext);
 const {key,...skillProps}=chat||{};
 return <NativePageBarSlot {...props}>
  {props.name==='actions'&&chat&&<NativeChatSkills key={key} routeKey={key} {...skillProps} compact/>}
  {children}
 </NativePageBarSlot>;
}
