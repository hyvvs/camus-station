"""One read-only capability view, projected from the original engine authorities.

No model request, setting write, key copy, silent default repair or role collapse.
Native configuration verification is deliberately not inference acceptance.
"""
from __future__ import annotations
import asyncio
import hashlib
import time
from fastapi import Depends, HTTPException, Request
from chatgpt import ConnectionError, PLAN_SCOPE

TUTOR = {
    'llm': ('Chat', 'tutor-llm'), 'task': ('Background tasks', 'tutor-task-models'),
    'embedding': ('Embeddings', 'tutor-embedding'), 'search': ('Web search', 'tutor-search'),
    'tts': ('Speech', 'tutor-voice'), 'stt': ('Transcription', 'tutor-voice'),
    'imagegen': ('Images', 'tutor-multimodal'), 'videogen': ('Video', 'tutor-multimodal'),
}
TUTOR_STATES = {'enabled_verified': 'configured', 'available_disabled': 'disabled',
                'unavailable': 'unavailable', 'misconfigured': 'needs_setup', 'not_selected': 'not_selected'}
CLASSROOM_STATES = {'assigned': 'configured', 'disabled': 'disabled', 'unassigned': 'not_selected', 'invalid': 'needs_setup'}

def connection_state(vault, owner, learning):
    """Use current authorization facts; never renew or probe an account."""
    if not isinstance(learning, dict) or learning.get('kind') not in {'chatgpt', 'provider'}:return None
    kind, identifier, model = learning['kind'], learning.get('connection'), learning.get('model')
    if not isinstance(identifier, str) or not isinstance(model, str):return None
    generated = 'camus-' + hashlib.sha256((kind+':'+identifier+':'+model).encode()).hexdigest()[:24]
    record = vault.get(owner, kind, identifier)
    status = 'available' if record else 'needs_setup'
    if record and kind == 'chatgpt':
        if not record.get('access_token') or (record.get('expires_at', 0) <= time.time()+90 and not record.get('refresh_token')):
            status = 'needs_reconnect'
        elif PLAN_SCOPE not in record.get('scopes', []):status = 'plan_access_needed'
    elif record and ('chat' not in record.get('capabilities',[]) or model not in record.get('models',[])):
        status = 'needs_setup'
    return {'generated': generated, 'status': status}


def selected_connection(vault, owner):
    return connection_state(vault, owner, vault.get(owner, 'preferences', 'learning'))


def managed_connections(vault, owner):
    result = {}
    for raw in vault.list(owner, 'review'):
        value = connection_state(vault, owner, raw)
        if value:result[value['generated']] = {**value, 'source': 'saved_connection'}
    selected = selected_connection(vault, owner)
    if selected:result[selected['generated']] = {**selected, 'source': 'learning_default'}
    return result


def tutor_rows(snapshot, catalog, connections):
    if not isinstance(snapshot, dict) or snapshot.get('schema_version') != 'deeptutor.settings-readiness/v2' or not isinstance(snapshot.get('rows'), list):
        raise ValueError('Unsupported native readiness response')
    services = catalog['services']
    found = {}
    for raw in snapshot['rows']:
        if not isinstance(raw, dict):raise ValueError('Invalid native readiness row')
        identifier = raw.get('id'); identifier = identifier if isinstance(identifier, str) else ''
        if not identifier.startswith('catalog.') or identifier[8:] not in TUTOR:continue
        service = identifier[8:]
        if service in found or raw.get('state') not in TUTOR_STATES or any(type(raw.get(k)) is not bool for k in ('configured','enabled','available','verified','required')):
            raise ValueError('Invalid native readiness row')
        label, setting = TUTOR[service]
        bucket = services.get(service); bucket = bucket if isinstance(bucket,dict) else {}
        selection = bucket.get('selection'); selection = selection if isinstance(selection,dict) else {}
        active = selection.get('profile_id') if service=='task' and bucket.get('mode')=='reference' else bucket.get('active_profile_id')
        connection = connections.get(active) if isinstance(active,str) else None; shared = bool(connection)
        status = TUTOR_STATES[raw['state']]
        # Original task_llm_scope/task_model_agent leave the conversation or
        # active model in control when no separate task model is selected.
        inherits = service=='task' and (bucket.get('mode')=='inherit' or raw['state']=='not_selected')
        if inherits:
            status='follows_chat';shared=False
        elif shared and connection['status'] != 'available':status = connection['status']
        found[service] = {'id': service, 'label': label, 'setting': setting, 'status': status,
                          'configured': raw['configured'], 'enabled': raw['enabled'], 'required': raw['required'],
                          'source': 'conversation_default' if inherits else connection['source'] if shared else 'native', 'verification': 'configuration'}
        if service=='task':
            overrides=bucket.get('overrides')
            found[service]['taskOverrides']=len(overrides) if isinstance(overrides,dict) else 0
    if set(found) != set(TUTOR):raise ValueError('Incomplete native readiness response')
    return [found[key] for key in TUTOR]


def classroom_rows(view, connections):
    """Keep every root and child slot, original inheritance, locks and nulls."""
    if not isinstance(view, dict) or not isinstance(view.get('slots'), list):raise ValueError('Invalid classroom settings view')
    rows = [];seen = set()
    for raw in view['slots']:
        if not isinstance(raw, dict):raise ValueError('Invalid classroom slot')
        identifier, effective = raw.get('slot'), raw.get('effective')
        if not isinstance(identifier, str) or not identifier or len(identifier)>128 or identifier in seen or not isinstance(effective, dict) or effective.get('status') not in CLASSROOM_STATES or type(raw.get('locked')) is not bool:
            raise ValueError('Invalid classroom slot')
        seen.add(identifier);state = effective['status'];status = CLASSROOM_STATES[state]
        connection = connections.get(effective.get('providerId')); shared = bool(connection)
        if shared and state == 'assigned' and connection['status'] != 'available':status = connection['status']
        # Original native ASR falls back to browser speech only when unassigned.
        if identifier == 'asr' and state == 'unassigned':status = 'browser'
        source = raw.get('source',{}); inherited = source.get('from') if isinstance(source,dict) and source.get('kind')=='inherited' else None
        if inherited is not None and (not isinstance(inherited,str) or len(inherited)>128):raise ValueError('Invalid inherited slot')
        rows.append({'id': identifier, 'status': status, 'setting': None if raw.get('configOnly') is True else 'classroom-course-models' if raw.get('capability')=='chat' or identifier=='llm' else {'tts':'classroom-tts','asr':'classroom-asr','image':'classroom-image','video':'classroom-video','webFetch':'classroom-web-fetch','webSearch':'classroom-web-search','document':'classroom-pdf'}.get(identifier,'classroom-providers'),
                     'configured': state=='assigned', 'enabled': state!='disabled', 'locked': raw['locked'], 'configOnly': raw.get('configOnly') is True,
                     'inheritedFrom': inherited, 'source': connection['source'] if shared else 'native', 'verification': 'configuration'})
    if not rows:raise ValueError('Empty classroom settings view')
    return rows


class CapabilityReadiness:
    def __init__(self, app):self.app = app
    async def read(self, principal):
        native = self.app.state.native_settings
        routing = self.app.state.model_routing
        connections = managed_connections(self.app.state.connection_vault, principal.owner_id)
        async def tutor():
            snapshot, (catalog, routes, version) = await asyncio.gather(
                native.request(principal,'tutor','GET','/api/settings/readiness'),
                routing.snapshot(principal, 'tutor'))
            return tutor_rows(snapshot,catalog,connections), routing.project(routes, version)
        async def classroom():
            view, routes, version = await routing.snapshot(principal, 'classroom')
            return classroom_rows(view,connections), routing.project(routes, version)
        results = await asyncio.gather(tutor(),classroom(),return_exceptions=True)
        engines = []
        for name, result in zip(('tutor','classroom'),results):
            if isinstance(result, BaseException):
                status = 'forbidden' if isinstance(result,ConnectionError) and result.status in {401,403} else 'unavailable'
                engines.append({'engine': name,'status': status,'rows': []})
            else:engines.append({'engine': name,'status': 'available','rows': result[0], 'routing': result[1]})
        return {'schemaVersion': 1,'modelRequestsMade': False,'engines': engines}


def register_capability_readiness(app, config, session_dependency):
    service = CapabilityReadiness(app);app.state.capability_readiness = service
    @app.get('/gateway/connections/readiness')
    async def readiness(request:Request,principal=Depends(session_dependency)):
        from app import _origin
        if _origin(request) != config.authority_origin:raise HTTPException(403,'Application origin required')
        return await service.read(principal)
