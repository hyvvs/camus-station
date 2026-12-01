"use client";
import {useEffect,useState} from 'react';
import {useParams,notFound} from 'next/navigation';
import {gatewayGet} from '../lib/gateway.mjs';
import PBLExamples from '@classroom/app/pbl-v3/pbl-examples';
import {ProjectWorkspace} from '@classroom/components/sandbox/project-workspace';

function NativeSandboxGate({children}){
 const [state,setState]=useState({loading:true,error:'',enabled:null});
 async function read(){setState(old=>({...old,loading:old.enabled===null,error:''}));try{const value=await gatewayGet('/engines/classroom/availability');setState({loading:false,error:'',enabled:value.sandboxWorkspace});}catch(e){setState(old=>({...old,loading:false,error:e.message}));}}
 useEffect(()=>{void read();},[]);
 if(state.loading)return <p role="status">Opening this learning tool…</p>;
 const warning=state.error?<div role="alert"><p>{state.error}</p><button onClick={read}>Try again</button></div>:null;
 if(state.enabled===null)return warning;
 if(!state.enabled)notFound();
 return <>{warning}{children}</>;
}
export function NativePblPage(){return <NativeSandboxGate><PBLExamples/></NativeSandboxGate>;}
export function NativeProjectPage(){const {workspaceId}=useParams();if(typeof workspaceId!=='string'||!/^[A-Za-z0-9._:-]{1,128}$/.test(workspaceId))notFound();return <NativeSandboxGate><ProjectWorkspace key={workspaceId} workspaceId={workspaceId}/></NativeSandboxGate>;}
