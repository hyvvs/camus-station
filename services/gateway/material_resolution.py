"""Resolve original material/context metadata through native owner/grant APIs.

No payload copy, new grants, native setting write or selection expansion. File
content stays native. Versions describe exactly the supplied metadata/hash;
registered metadata alone does not claim parsed, indexed or readable bytes.
"""
from __future__ import annotations
import asyncio
import hashlib
import json
import re
from urllib.parse import quote, urlsplit
import httpx
from fastapi import Depends, HTTPException, Request
from deeptutor_client import DeepTutorClient, TutorUnavailable
from merge_contracts.study_context import ContextError, NativePointer, ScopedResourceSelection


def document_format(row):
    # The parser gets just an extension, never a path or learner-supplied
    # filename. Only native Reading's supported types can be extracted.
    name = row.get("filename") or row.get("originalName")
    mime = row.get("mime_type") or row.get("mime")
    if not isinstance(name, str) or mime == "application/pdf":
        return {}
    suffix = re.search(r"\.([a-z0-9]{1,16})$", name.lower())
    if not suffix or suffix[1] == "pdf":
        return {}
    return {"documentFormat": suffix[1]}


def digest(value):
    return hashlib.sha256(json.dumps(value,sort_keys=True,separators=(',',':'),ensure_ascii=False).encode()).hexdigest()


def segment(identifier):
    if identifier in ('.','..') or len(identifier)>4096:
        raise HTTPException(404,'This native reference is unavailable')
    return quote(identifier,safe='')


class MetadataLimit(HTTPException):
    """The native reply exceeded the per-request budget."""


async def metadata(client,path,params=None,shape=dict):
    try:
        async with client.stream('GET',path,params=params) as response:
            if response.status_code in (401,403,404):
                raise HTTPException(response.status_code,'This native reference is unavailable')
            if response.status_code!=200:raise HTTPException(502,'The original engine could not resolve this reference')
            raw=bytearray()
            async for chunk in response.aiter_bytes():
                raw.extend(chunk)
                if len(raw)>4*1024*1024:raise MetadataLimit(502,'The native metadata response is too large')
            value=json.loads(raw)
            if not isinstance(value,shape):raise ValueError()
            return value
    except (httpx.HTTPError,ValueError,RecursionError):
        raise HTTPException(503,'The original engine is unavailable. Try again') from None


class MaterialResolution:
    def __init__(self,app,config):self.app,self.config,self.transport=app,config,None

    def tutor_client(self,principal):
        token=self.app.state.gateway_sessions.native_token_for_session(principal)
        try:return DeepTutorClient(self.config.deeptutor_api_origin,token,transport=self.transport).http()
        except (TutorUnavailable,ValueError):raise HTTPException(503,'The Tutor reference connection is unavailable') from None

    def classroom_client(self,principal):
        origin=self.config.openmaic_api_origin
        parsed=urlsplit(origin or '')
        if parsed.scheme not in ('http','https') or not parsed.hostname or parsed.username or parsed.password or parsed.path not in ('','/') or parsed.query or parsed.fragment:
            raise HTTPException(503,'The Classroom reference connection is unavailable')
        try:token=self.app.state.gateway_assertions.sign(principal)
        except (RuntimeError,PermissionError):raise HTTPException(503,'The Classroom reference identity is unavailable') from None
        return httpx.AsyncClient(base_url=origin,headers={'Authorization':'Bearer '+token},timeout=15,trust_env=False,follow_redirects=False,transport=self.transport)

    async def tutor_scope(self,principal,workspace,cache):
        if workspace is None:raise HTTPException(400,'Tutor materials require their explicit source workspace')
        if workspace.key not in cache:
            cache[workspace.key]=asyncio.create_task(self.app.state.native_context_resolver.resolve(principal,workspace,None))
        _,proof=await cache[workspace.key]
        return proof['resolvedWorkspace']

    async def classroom_workspace(self,client,principal,workspace):
        value=await metadata(client,'/api/agent/sessions/'+segment(workspace.id))
        # The pinned gatewayJwt owner method defines this exact native mapping.
        if value.get('id')!=workspace.id or value.get('ownerId')!='user:'+principal.subject:
            raise HTTPException(502,'The native Classroom workspace identity did not match')
        return workspace.to_payload()

    async def context(self,principal,pointer,cache):
        ref=pointer.reference
        if ref.engine=='tutor':
            _,proof=await self.app.state.native_context_resolver.resolve(principal,ref,pointer.workspace)
            return proof
        if ref.kind not in ('workspace','stage') or pointer.workspace is not None:
            raise HTTPException(409,'This native context kind is not available in shared context yet')
        async with self.classroom_client(principal) as client:
            if ref.kind=='workspace' and pointer.workspace is None:
                resolved=await self.classroom_workspace(client,principal,ref)
                return {**pointer.to_payload(),'resolvedReference':resolved,'resolvedWorkspace':resolved}
            if ref.kind=='stage' and pointer.workspace is None:
                value=await metadata(client,'/api/stages/'+segment(ref.id)+'/manifest')
                if type(value.get('rev')) is not int or value['rev']<0 or not isinstance(value.get('scenes'),list):
                    raise HTTPException(502,'The native Classroom revision was incomplete')
                return {**pointer.to_payload(),'resolvedReference':ref.to_payload(),'resolvedWorkspace':None,'version':{'kind':'native-revision','value':value['rev']}}
        raise HTTPException(409,'This native context kind is not available in shared context yet')

    async def resource(self,principal,pointer,cache):
        ref=pointer.reference
        if (ref.engine,ref.kind)==('tutor','notebook'):
            workspace=await self.tutor_scope(principal,pointer.workspace,cache)
            async with self.tutor_client(principal) as client:
                data=await metadata(client,'/api/notebooks',{'dt_workspace':pointer.workspace.id})
            rows=[row for row in data.get("notebooks",[]) if isinstance(row,dict) and row.get("id")==ref.id]
            if len(rows)!=1 or rows[0].get("unreadable"):
                raise HTTPException(404,"Notebook unavailable in this workspace")
            row=rows[0]
            count=row.get("record_count")
            if type(count) is not int or count<0 or type(row.get("updated_at")) not in (int,float):
                raise HTTPException(502,"Incomplete notebook metadata")
            version=digest([ref.id,row["updated_at"],count])
            return {**pointer.to_payload(),"resolvedReference":ref.to_payload(),"resolvedWorkspace":workspace,
                    "version":{"kind":"native-metadata","value":version},"metadata":{"records":count},"availability":"registered"}
        if (ref.engine,ref.kind)==('classroom','stage') and pointer.workspace is None:
            from lesson_source import manifest
            async with self.classroom_client(principal) as client:
                version, ids = await manifest(client,ref.id)
            return {**pointer.to_payload(),"resolvedReference":ref.to_payload(),"resolvedWorkspace":None,
                    "version":{"kind":"native-metadata","value":version},"metadata":{"scenes":len(ids)},"availability":"registered"}
        if (ref.engine,ref.kind)==('tutor','file'):
            workspace=await self.tutor_scope(principal,pointer.workspace,cache)
            async with self.tutor_client(principal) as client:
                row=await metadata(client,'/files/library/'+segment(ref.id),{'dt_workspace':pointer.workspace.id})
            if row.get('id')!=ref.id or type(row.get('is_deleted')) is not bool:raise HTTPException(502,'The native file reference did not match')
            if row['is_deleted']:raise HTTPException(404,'This native reference is unavailable')
            version=row.get('sha256');size=row.get('size_bytes');mime=row.get('mime_type')
            if not isinstance(version,str) or not re.fullmatch('[a-f0-9]{64}',version) or type(size) is not int or size<0 or not isinstance(mime,str) or len(mime)>256:
                raise HTTPException(502,'The native file metadata was incomplete')
            return {**pointer.to_payload(),'resolvedReference':ref.to_payload(),'resolvedWorkspace':workspace,'version':{'kind':'sha256','value':version},'metadata':{'bytes':size,'mediaType':mime,**document_format(row)},'availability':'registered'}
        if (ref.engine, ref.kind) == ("tutor", "knowledge-document"):
            from knowledge_document import resolve_member
            return await resolve_member(self, principal, pointer, cache)
        if ref.engine=='tutor' and ref.kind in ('reading-material','book','knowledge-base'):
            from tutor_material_catalog import resolve_catalog_material
            return await resolve_catalog_material(self,principal,pointer,cache)
        if (ref.engine,ref.kind)==('classroom','material'):
            async with self.classroom_client(principal) as client:
                if pointer.workspace is not None:
                    # Native material routes trim sessionId. Refuse an alias
                    # instead of treating a different native session as ours.
                    if pointer.workspace.id!=pointer.workspace.id.strip():raise HTTPException(409,'The native material workspace reference is ambiguous')
                    await self.classroom_workspace(client,principal,pointer.workspace)
                row=await metadata(client,'/api/materials/'+segment(ref.id),{'sessionId':pointer.workspace.id} if pointer.workspace else None)
            row=row.get('material')
            if not isinstance(row,dict) or row.get('materialId')!=ref.id or type(row.get('bytes')) is not int or row['bytes']<0 or row.get('kind') not in ('source','web','image') or not isinstance(row.get('createdAt'),str) or not 1<=len(row['createdAt'])<=128:
                raise HTTPException(502,'The native Classroom material metadata was incomplete')
            extraction=row.get('extraction') or {}
            if not isinstance(extraction,dict):raise HTTPException(502,'The native material processing state was incomplete')
            state=extraction.get('status')
            if state is not None and state not in ('idle','pending','running','done','extracting','ready','failed'):
                raise HTTPException(502,'The native material processing state was incomplete')
            # This is native metadata freshness, not a byte-content hash. Do
            # not return extraction diagnostics, paths, URLs or content.
            version={key:row.get(key) for key in ('materialId','kind','derivedFrom','bytes','createdAt')}
            version['extraction']={key:extraction.get(key) for key in ('status','updatedAt')}
            return {**pointer.to_payload(),'resolvedReference':ref.to_payload(),'resolvedWorkspace':pointer.workspace.to_payload() if pointer.workspace else None,'version':{'kind':'native-metadata','value':digest(version)},'metadata':{'bytes':row['bytes'],'kind':row['kind'],'processingState':state,**document_format(row)},'availability':'registered'}
        raise HTTPException(409,'This original material kind has no shared resolver yet')

    async def resolve(self,principal,context,selection):
        cache={};proof=await self.context(principal,context,cache) if context else None
        if selection.mode=='inherit' and context is None:raise HTTPException(400,'Inherited resources require an explicit native context')
        if selection.mode!='selected':return {'mode':selection.mode,'context':proof,'references':[],'policy':'native' if selection.mode=='inherit' else 'none'}
        semaphore=asyncio.Semaphore(8)
        async def resolve_one(pointer):
            async with semaphore:return await self.resource(principal,pointer,cache)
        results=await asyncio.gather(*(resolve_one(pointer) for pointer in selection.references),return_exceptions=True)
        for result in results:
            if isinstance(result,BaseException):raise result
        keys=[(json.dumps(row['resolvedReference'],sort_keys=True),json.dumps(row['resolvedWorkspace'],sort_keys=True)) for row in results]
        if len(set(keys))!=len(keys):raise HTTPException(400,'Two selected references resolve to the same original resource')
        return {'mode':'selected','context':proof,'references':results,'policy':'selected'}


async def material_body(request,with_revision=False,*,with_document=False):
    if request.headers.get('content-type','').split(';',1)[0].lower()!='application/json':raise HTTPException(415,'Use application/json')
    data=bytearray()
    async for chunk in request.stream():
        data.extend(chunk)
        if len(data)>1024*1024:raise HTTPException(413,'Material reference request is too large')
    try:value=json.loads(data)
    except (ValueError,UnicodeError,RecursionError):raise HTTPException(400,'Invalid JSON') from None
    if with_document:
        if not isinstance(value,dict) or 'document' not in value:raise HTTPException(400,'Choose an exact document')
        document=value.pop('document')
    if not isinstance(value,dict) or set(value)!=({'context','selection','revision'} if with_revision else {'context','selection'}):raise HTTPException(400,'Use only the native context and resource selection')
    try:
        context=NativePointer.from_payload(value['context']) if value['context'] is not None else None
        selection=ScopedResourceSelection.from_payload(value['selection'])
    except ContextError:raise HTTPException(400,'Invalid scoped native resource selection') from None
    if len(selection.references)>1000:raise HTTPException(400,'Resolve at most 1000 original references per request')
    if with_revision:
        if type(value['revision']) is not int or value['revision']<0:raise HTTPException(400,'Use a valid study context revision')
        if with_document:return context,selection,value['revision'],document
        return context,selection,value['revision']
    return context,selection


def register_material_resolution(app,config,write_dependency,enabled,still_current):
    service=MaterialResolution(app,config);app.state.material_resolution=service
    @app.post('/gateway/study-context/materials/resolve')
    async def resolve_materials(request:Request,principal=Depends(write_dependency)):
        enabled(principal);context,selection=await material_body(request)
        result=await service.resolve(principal,context,selection)
        still_current(request,principal)
        return result
