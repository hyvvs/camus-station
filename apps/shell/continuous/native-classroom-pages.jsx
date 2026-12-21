"use client";
import {useEffect,useState} from 'react';
import {useRouter,notFound} from 'next/navigation';
import {gatewayGet} from '../lib/gateway.mjs';
import {isWorkbenchEnabled} from '@classroom/lib/config/feature-flags';
import {ClassicHomePage} from '@classroom/app/classic-home';
import {WorkspaceEntry} from '@classroom/components/workbench/WorkspaceEntry';
import './classroom-skills.css';
import {WorkbenchLaunchBridge} from '@classroom/app/workbench/new/client';
function NativeWorkbenchGate({mode}){
 const router=useRouter(),[state,setState]=useState({loading:true,error:'',enabled:null});
 async function read(){setState(old=>({...old,loading:old.enabled===null,error:''}));try{const value=await gatewayGet('/engines/classroom/availability');setState({loading:false,error:'',enabled:isWorkbenchEnabled()&&value.agentRuntime});}catch(e){setState(old=>({...old,loading:false,error:e.message}));}}
 useEffect(()=>{void read();},[]);
 useEffect(()=>{if(!state.loading&&!state.error&&!state.enabled&&mode==='workspace')router.replace('/classroom');},[state,mode,router]);
 if(state.loading)return <p role="status">Opening your classroom…</p>;
 const warning=state.error?<div role="alert"><p>{state.error}</p><button onClick={read}>Try again</button></div>:null;
 if(state.enabled===null)return warning;
 if(!state.enabled){if(mode==='bridge')notFound();return <>{warning}{mode==='home'?<ClassicHomePage/>:null}</>;}
 return <>{warning}{mode==='bridge'?<WorkbenchLaunchBridge/>:<WorkspaceEntry/>}</>;
}
export function NativeClassroomHome(){return <NativeWorkbenchGate mode="home"/>;}
export function NativeWorkbenchPage(){return <NativeWorkbenchGate mode="workspace"/>;}
export function NativeWorkbenchBridge(){return <NativeWorkbenchGate mode="bridge"/>;}
