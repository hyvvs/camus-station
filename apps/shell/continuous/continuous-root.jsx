"use client";
import {useCallback,useEffect,useLayoutEffect,useRef,useState,useMemo} from 'react';
import {usePathname,useRouter,useSearchParams} from 'next/navigation';
import {isWorkbenchEnabled} from '@classroom/lib/config/feature-flags';
import {ClassroomGuidance,usePackageCatalog} from './skill-selection.jsx';
import {HubProvider} from './hub-proposal.jsx';
import {ChatExtensionsContext} from './chat-extensions.jsx';
import {ChatLayout} from './chat-layout.jsx';
import {usePassageBinding} from '../components/passage-turn.jsx';
import DocumentStudy from '../components/document-study.jsx';
import {Desktop} from '../components/desktop.jsx';
import {ContinuousFrameContext,StudyHomeContext} from '../components/frame-boundary.jsx';
import {moveWithinBook} from './book-navigation.mjs';
import {routeSnapshot} from './route-snapshot.mjs';
import {NativeProviders} from './native-providers.jsx';
import {NativeFieldLabels} from './native-field-labels.jsx';
import {NativeViewport} from './native-viewport.jsx';
import {NativeModalInteractions} from './native-modal-interactions.jsx';
import {NativeSlots} from './native-slots.jsx';
import {NativeStyles} from './native-styles.jsx';
import {SessionContinuity} from './session-continuity.jsx';
import {nativeRoute} from '../lib/native-navigation.mjs';
import {activeWorkspaceId,scopedUrl,rememberWorkspaceId,workspaceIdOf} from './tutor-workspace-scope';
import {SharedContext,contextScope,nativePointer,resumeContextChat} from './shared-context.mjs';
import {invalidateAgentSkills} from '@classroom/lib/workbench/agent-skills';
import {invalidateClientCache} from '@tutor/lib/client-cache';
import {CREATIONS_SAVED_EVENT} from '@tutor/lib/creations';
import {subscribeSessionChanges} from '@tutor/lib/session-events';
import {invalidateLLMOptionsCache} from '@tutor/lib/llm-options';
import {modelSettingsClient} from '@classroom/lib/model-settings/client';
import {draftChoice} from "../lib/skill-discovery.mjs";
import {workspaceReady,gatewayGet,gatewayPost} from '../lib/gateway.mjs';

export function ContinuousRoot({navigation,routeOwners,children,tutor,classroom,locale,resources,initialMobileLayout}){
 const pathname=usePathname(),router=useRouter(),search=useSearchParams();
 const owned=routeOwners.find(row=>new RegExp(row.pattern).test(pathname)),owner=owned?.engine||'shell';
 const snapshot=useMemo(()=>owned&&routeSnapshot(owned.path,pathname,search.toString()),[owned,pathname,search]);
 const snapshots=useRef({tutor:{pathname:'/chat',search:'',params:{}},classroom:{pathname:'/classroom',search:'',params:{}}});
 useLayoutEffect(()=>{if(snapshot&&owner!=='shell')snapshots.current[owner]=snapshot;},[snapshot,owner]);
 const tutorRoute=owner==='tutor'&&snapshot?snapshot:snapshots.current.tutor,classroomRoute=owner==='classroom'&&snapshot?snapshot:snapshots.current.classroom;
 const [ready,setReady]=useState(false),[error,setError]=useState(''),[styled,setStyled]=useState(null),[contextError,setContextError]=useState({});
 const contextClient=useMemo(()=>new SharedContext(gatewayGet,gatewayPost,(message,unavailable)=>setContextError({message,unavailable})),[]);
 const tutorWasSettings=useRef(false);
 useLayoutEffect(()=>{if(owner==='tutor')tutorWasSettings.current=pathname.startsWith('/settings');},[owner,pathname]);
 const retainedTutor=owner!=='tutor'&&(!pathname.startsWith('/settings')||pathname==='/settings/connections')&&tutorWasSettings.current?null:tutor;
 const chatRoutes=useRef(new Map());
 useLayoutEffect(()=>{if(ready&&owner==='tutor'&&/^\/chat(?:\/|$)/.test(pathname))chatRoutes.current.set(activeWorkspaceId(),pathname+(search.size?'?'+search.toString():''));},[ready,owner,pathname,search]);
 const [workspace,setWorkspace]=useState(null);
 // Keep one route in memory in this tab, never persist browsing history.
 const lastStudy=useRef(null);
 useLayoutEffect(()=>{
  if(!ready||owner==='shell')return;
  if(/^\/(?:learning\/(?:books|reading)|chat|notebooks|knowledge-bases|classroom)\/[^/]+/.test(pathname)){
   lastStudy.current={scope:activeWorkspaceId(),path:pathname};
  }
 },[ready,owner,pathname,search]);
 const homeContext={client:contextClient,workspace:ready?workspace:null,lastPath:lastStudy.current?.scope===workspace?lastStudy.current?.path:null};
 useEffect(()=>{if(ready&&owner==='tutor')setWorkspace(activeWorkspaceId());},[ready,owner,pathname,search]);
 const localHref=useCallback(href=>{const url=new URL(href,'http://workspace.local');return routeOwners.find(row=>new RegExp(row.pattern).test(url.pathname))?.engine==='tutor'&&workspace!==null?scopedUrl(href,workspace):href;},[routeOwners,workspace]);
 const rejected=contextError.unavailable;
 const chatUnavailable=!!rejected&&contextScope(rejected)===workspace&&pathname==='/chat/'+encodeURIComponent(rejected.reference.id);
 useLayoutEffect(()=>{
  if(!rejected)return;
  const scope=contextScope(rejected),link=chatRoutes.current.get(scope);
  if(link?.split('?')[0]==='/chat/'+encodeURIComponent(rejected.reference.id))chatRoutes.current.delete(scope);
 },[rejected]);
 const resumeChat=chatUnavailable?localHref('/chat'):owner==='tutor'&&/^\/chat(?:\/|$)/.test(pathname)?pathname+(search.size?'?'+search.toString():''):chatRoutes.current.get(workspace??'')||(workspace!==null?resumeContextChat(contextClient.current,workspace):null);
 const hostNavigation={links:Object.fromEntries(Object.entries(navigation.links).map(([id,href])=>[id,id==='chat'&&resumeChat?resumeChat:localHref(href)])),tools:navigation.tools.map(row=>({...row,href:row.label==='Chat'&&resumeChat?resumeChat:localHref(row.href)}))};
 const [offer,propose]=useState(null);
 const guidance=usePackageCatalog(ready && owner==="classroom" && workspace==="" ? "classroom" : null);
 useEffect(()=>{
  if(!offer)return;
  if((pathname!=="/skills" && pathname!==offer.path) || workspace!==""){propose(null);return;}
  if(!offer.reply)return;
  const timeout=setTimeout(()=>propose(null),120000);
  return ()=>clearTimeout(timeout);
 },[offer,pathname,workspace]);
 const reviewReply=(reply,id)=>{
  if(workspace!=="" || activeWorkspaceId()!=="" || location.pathname!=="/skills" ||
     typeof id!=="string" || !/^[a-zA-Z0-9_-]{0,256}$/u.test(id))throw Error();
  const path=id?"/chat/"+id:"/chat";
  propose({engine:"tutor",path,reply,dismiss:()=>propose(null)});
  router.push(path+"?dt_workspace=");
 };
 const useInDraft=async (row,engine,command="")=>{
  const guidance=row.package?.guidance;
  if(workspace!=="" || !["tutor","classroom"].includes(engine))throw Error();
  if(engine==="classroom" && (!isWorkbenchEnabled() || !(await gatewayGet("/engines/classroom/availability")).agentRuntime))
   throw Error("runtime");
  const actions=guidance?.id ? await gatewayGet("/skill-library/guidance/"+engine+"/actions") : [];
  const destination=draftChoice(row,engine,command,actions);
  if(!destination)throw Error("changed");
  if(location.pathname!=="/skills" || activeWorkspaceId()!=="")return;
  const url=engine==="tutor" ? (resumeChat || localHref("/chat")) : "/workspace";
  const path=new URL(url,location.href).pathname;
  propose({engine,path,id:destination.id,layer:destination.layer,name:row.name,handle:row.handle,versionRef:destination.versionRef,launcher:destination.launcher,command,dismiss:()=>propose(null)});
  router.push(url);
 };
 const styleReady=useCallback(value=>setStyled(value),[]);
 const chatMatch=owner==='tutor'&&pathname.match(/^\/chat(?:\/([A-Za-z0-9_-]+))?$/);
 const [skillSlot,setSkillSlot]=useState(null);
 const stageId=owner==='classroom' && pathname.match(/^\/classroom\/([A-Za-z0-9_-]+)$/)?.[1];
 const recipient=stageId ? {reference:{engine:'classroom',kind:'stage',id:stageId},workspace:null}
   : chatMatch?.[1] && !chatUnavailable ? nativePointer(pathname,workspace) : null;
 const binding=usePassageBinding(ready && typeof workspace==='string' ? recipient : null);
 const studyPanel=ready && typeof workspace==='string' && recipient ?
   <DocumentStudy key={pathname+'?'+search.toString()} study={{...homeContext,recipient,binding}}/> : null;
 const chatExtension=useMemo(()=>chatMatch?{skillSlot,setSkillSlot,unavailable:chatUnavailable?localHref('/chat'):null,retryContext:()=>contextClient.retry(),key:pathname+'?'+search.toString(),sessionId:chatMatch[1]||null,shell:'',onNavigate:href=>router.push(href)}:null,[owner,pathname,search,router,chatUnavailable,localHref,contextClient,skillSlot]);
 const [classroomSettings,setClassroomSettings]=useState(false);
 const route=owner==='shell'?{active:pathname.startsWith('/settings')?'settings':pathname==='/skills'?'skills':'home',title:undefined}:nativeRoute(owner,pathname,owner==='classroom'&&classroomSettings);
 useEffect(()=>{
  const changed=()=>{invalidateLLMOptionsCache();void modelSettingsClient.load().catch(()=>{});};
  window.addEventListener('camus:engine-settings-changed',changed);return()=>window.removeEventListener('camus:engine-settings-changed',changed);
 },[]);
 useEffect(()=>{
  const bus=typeof BroadcastChannel==="function" ? new BroadcastChannel("camus-skills") : null;
  const refresh=()=>{
   invalidateClientCache("skills:");
   window.dispatchEvent(new Event(CREATIONS_SAVED_EVENT));
   void invalidateAgentSkills().catch(()=>{});
  };
  const changed=()=>{refresh();bus?.postMessage("refresh");};
  if(bus)bus.onmessage=()=>{refresh();window.dispatchEvent(new Event("camus:skills-refresh"));};
  window.addEventListener("camus:skills-changed",changed);
  return ()=>{bus?.close();window.removeEventListener("camus:skills-changed",changed);};
 },[]);
 async function open(){setError('');try{
  await workspaceReady();const saved=await contextClient.load();
  const explicit=workspaceIdOf(new URLSearchParams(location.search));
  if(explicit===null&&saved?.selection)rememberWorkspaceId(contextScope(saved.selection));
  setWorkspace(activeWorkspaceId());setReady(true);
 }catch(e){setError(e.message);}}
 useEffect(()=>{void open();},[]);
 useEffect(()=>{
  if(!ready||owner!=='tutor')return;
  const sync=()=>{
   if(!contextClient.current)return;
   const id=activeWorkspaceId(),stored=contextScope(contextClient.current.selection);
   if(/^\/chat(?:\/|$)/.test(pathname)||stored!==id)void contextClient.select(nativePointer(pathname,id));
  };
  sync();return subscribeSessionChanges(sync);
 },[ready,owner,pathname,search,contextClient]);
 useEffect(()=>{
  const refresh=()=>{if(document.visibilityState==='visible')void contextClient.load();};
  window.addEventListener('focus',refresh);window.addEventListener('online',refresh);
  return()=>{window.removeEventListener('focus',refresh);window.removeEventListener('online',refresh);};
 },[contextClient]);
 useLayoutEffect(()=>{document.documentElement.dataset.mergeNative=owner;document.documentElement.dataset.mergeContinuous="true";document.documentElement.removeAttribute("data-camus-chatbar");},[owner]);
 useLayoutEffect(()=>{document.documentElement.dataset.camusRoute=pathname;},[pathname]);
 // Keep native links intercepted before a returned route can paint/click.
 useLayoutEffect(()=>{
  const navigate=event=>{
   const anchor=event.target.closest?.('a[href]');
   if(!anchor||event.defaultPrevented||event.button!==0||event.metaKey||event.ctrlKey||event.shiftKey||event.altKey||anchor.target||anchor.hasAttribute('download'))return;
   const url=new URL(anchor.href,location.href);
   if(url.origin!==location.origin||url.pathname.startsWith('/gateway/')||url.pathname.startsWith('/api/')||url.pathname.startsWith('/native/')||url.pathname.startsWith('/native-assets/'))return;
   if(!routeOwners.some(row=>new RegExp(row.pattern).test(url.pathname)))return;
   if(url.pathname===location.pathname&&url.search===location.search&&url.hash)return;
   event.preventDefault();
   if(document.documentElement.dataset.mergeNative==='classroom'&&document.querySelector('[data-settings-engine="classroom"][data-settings-busy="true"]'))return;
   window.dispatchEvent(new CustomEvent('camus:route-intent',{detail:{href:url.pathname+url.search+url.hash}}));
   const destination=localHref(url.pathname+url.search+url.hash);
   if(!moveWithinBook(destination))router.push(destination);
   window.dispatchEvent(new Event('merge-desktop:navigated'));
  };
  document.addEventListener('click',navigate);return()=>document.removeEventListener('click',navigate);
 },[router,routeOwners,localHref]);
 useEffect(()=>{
  // Activity suspends native effects. Reapply the canonical palette on return,
  // including components whose theme listener was inactive during the change.
  const paint=()=>{
   const html=document.documentElement;
   const mode=html.dataset.themeMode==='light'?'light':'dark';
   const stored=localStorage.getItem('merge-kit.desktop-paint.v2');
   let value={};try{value=JSON.parse(stored||'{}');}catch{}
   window.dispatchEvent(new CustomEvent('merge-desktop:theme-applied',{detail:{theme:value.appearance?.theme||'system',editorTheme:html.dataset.editorTheme,mode}}));
   if(owner==='tutor')window.dispatchEvent(new CustomEvent('deeptutor:code-block-settings',{detail:{codeBlockTheme:html.dataset.editorTheme||'auto'}}));
  };
  const timer=requestAnimationFrame(paint);return()=>cancelAnimationFrame(timer);
 },[owner]);
 return <ContinuousFrameContext.Provider value={true}>
  <NativeViewport engine={owner}/><NativeFieldLabels engine={owner}/><NativeModalInteractions engine={owner}/><NativeSlots engine={owner} onSettingsChange={setClassroomSettings}/>
  <div id="merge-desktop-root"><SessionContinuity contextError={rejected&&!chatUnavailable?'':contextError.message} newChat={chatUnavailable?localHref('/chat'):null} onRetryContext={()=>contextClient.retry()}/><NativeStyles engine={owner} onReady={styleReady}/>
   <Desktop hasLessonSources={binding?.hasSources} passageBound={binding?.bound} sourceCount={binding?.collection?.length} studyPanel={studyPanel} active={route.active} pageTitle={route.title} {...hostNavigation} native={owner!=='shell'}>{owner==='shell'?<StudyHomeContext.Provider value={{...homeContext,useInDraft,reviewReply,workbench:isWorkbenchEnabled()}}>{children}</StudyHomeContext.Provider>:null}</Desktop>
   {!ready&&<div className="workspace-opening" role={error?'alert':'status'}>{error||'Opening your workspace…'}{error&&<button type="button" className="secondary-action" onClick={open}>Try again</button>}</div>}
   {ready&&owner!=='shell'&&styled!==owner&&styled!=='failed'&&<p className="workspace-opening" role="status">Opening this learning tool…</p>}
  </div>
  <div id="merge-native-content" hidden={owner==='shell'||!ready||styled!==owner}>
   <ClassroomGuidance.Provider value={guidance}>
   <HubProvider path={ready && workspace==="" && ((chatMatch && !chatUnavailable) || pathname==="/workspace") ? pathname : null}
     offer={offer?.path===pathname && workspace===""?offer:null}>
   <ChatLayout key={chatExtension?.key||'inactive'} enabled={!!chatMatch&&ready&&styled===owner}/>
   {ready&&<ChatExtensionsContext.Provider value={chatExtension}><NativeProviders engine={owner} tutor={retainedTutor} classroom={classroom} locale={locale} resources={resources} initialMobileLayout={initialMobileLayout} tutorRoute={tutorRoute} classroomRoute={classroomRoute}/></ChatExtensionsContext.Provider>}
   </HubProvider>
   </ClassroomGuidance.Provider>
  </div>

 </ContinuousFrameContext.Provider>;
}
