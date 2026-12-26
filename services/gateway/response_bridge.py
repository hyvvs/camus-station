"""Translate native OpenAI-compatible chat into documented plan-usage Responses.

Native function names/history and structured-output schemas survive translation.
Unsupported hosted capabilities fail explicitly; no credential leaves the gateway.
"""
from __future__ import annotations
import json
import copy
import re
import time
import uuid
from chatgpt import ConnectionError

NAME=re.compile(r'[A-Za-z0-9_.-]{1,128}\Z')
UNSUPPORTED={'image_generation','file_search','code_interpreter','computer_use_preview','computer','mcp','tool_search'}


def response_body(raw):
    model=raw.get('model')
    if not isinstance(model,str) or not 1<=len(model)<=256:
        raise ConnectionError('invalid_model','Choose an available account model.')
    result={'model':model,'store':False,'stream':True}
    if 'messages' not in raw:
        if not isinstance(raw.get('input'),(list,str)):
            raise ConnectionError('invalid_input','A conversation is required.')
        for key in ('input','instructions','reasoning','text','include','parallel_tool_calls'):
            if key in raw:result[key]=raw[key]
        tools=raw.get('tools',[])
    else:
        if not isinstance(raw['messages'],list):
            raise ConnectionError('invalid_input','A conversation is required.')
        items=[];instructions=[]
        for message in raw['messages']:
            role=message.get('role');content=message.get('content')
            if role in {'system','developer'}:
                if not isinstance(content,str):
                    raise ConnectionError('invalid_input','Instructions must be text.')
                instructions.append(content)
                continue
            if role=='tool':
                if not isinstance(message.get('tool_call_id'),str):
                    raise ConnectionError('invalid_tool_output','A tool result must identify its call.')
                items.append({'type':'function_call_output','call_id':message['tool_call_id'],'output':content if isinstance(content,str) else json.dumps(content)})
                continue
            if role not in {'user','assistant'}:
                raise ConnectionError('invalid_role','This conversation role is not supported.')
            if content is not None:
                parts=[]
                if isinstance(content,str):content=[{'type':'text','text':content}]
                if not isinstance(content,list):
                    raise ConnectionError('invalid_input','Unsupported message content.')
                for part in content:
                    type=part.get('type')
                    if type in {'text','input_text','output_text'}:
                        parts.append({'type':'output_text' if role=='assistant' else 'input_text','text':part['text']})
                    elif type=='image_url':
                        image=part['image_url'];image={'url':image} if isinstance(image,str) else image
                        parts.append({'type':'input_image','image_url':image['url'],'detail':image.get('detail','auto')})
                    elif type=='file':
                        file=part.get('file',{})
                        if not file.get('file_data'):
                            raise ConnectionError('unsupported_capability','Upload API file IDs require a different provider.')
                        parts.append({'type':'input_file','file_data':file['file_data'],'filename':file.get('filename','document')})
                    else:
                        raise ConnectionError('unsupported_capability','This input requires another configured provider.')
                if parts:items.append({'role':role,'content':parts})
            for call in message.get('tool_calls',[]):
                function=call.get('function',{})
                if not NAME.fullmatch(function.get('name','')) or not isinstance(function.get('arguments'),str) or not isinstance(call.get('id'),str):
                    raise ConnectionError('invalid_tool_call','Invalid function-call history.')
                items.append({'type':'function_call','call_id':call['id'],'namespace':'camus','name':function['name'],'arguments':function['arguments']})
        result['input']=items
        if instructions:result['instructions']='\n\n'.join(instructions)
        if raw.get('reasoning_effort'):result['reasoning']={'effort':raw['reasoning_effort']}
        format=raw.get('response_format')
        if format:
            if format.get('type')=='json_schema':result['text']={'format':{'type':'json_schema',**format['json_schema']}}
            elif format.get('type')=='json_object':result['text']={'format':{'type':'json_object'}}
            elif format.get('type')!='text':raise ConnectionError('unsupported_format','This output format requires another provider.')
        tools=raw.get('tools',[])
    if not isinstance(tools,list):
        raise ConnectionError('invalid_tools','Tools must be a list.')
    functions=[];namespaces=[];seen=set()
    for tool in tools:
        type=tool.get('type')
        if type in UNSUPPORTED:
            raise ConnectionError('unsupported_capability','This hosted tool requires a different configured provider.')
        if type=='namespace':
            if any(t.get('type') not in {'function','custom'} or t.get('defer_loading') for t in tool.get('tools',[])):
                raise ConnectionError('unsupported_capability','Deferred hosted tool search is unavailable on this connection.')
            namespaces.append(tool)
        elif type=='function':
            function=tool.get('function',tool)
            name=function.get('name','')
            if not NAME.fullmatch(name) or name in seen:
                raise ConnectionError('invalid_tools','Function names must be valid and distinct.')
            seen.add(name)
            functions.append({'type':'function','name':name,'description':function.get('description',''),
                              'parameters':function.get('parameters',{'type':'object','properties':{}}),'strict':function.get('strict',False)})
        elif type=='web_search':
            namespaces.append(tool)
        else:
            raise ConnectionError('unsupported_capability','This tool type requires another provider.')
    if functions and isinstance(result.get('input'),list):
        result['input']=[{**item,'namespace':'camus'} if item.get('type')=='function_call' and item.get('name') in seen and not item.get('namespace') else item for item in result['input']]
    # Native explicit-cache markers are an optional optimization rejected by
    # plan-usage models. Remove only protocol block metadata, never text,
    # function arguments, schemas, reasoning items or original call IDs.
    if isinstance(result.get('input'),list):
        result['input']=[{**item,'content':[
            {k:v for k,v in block.items() if k!='prompt_cache_breakpoint'} if isinstance(block,dict) else block
            for block in item['content']]} if isinstance(item,dict) and isinstance(item.get('content'),list) else item
            for item in result['input']]
    if 'parallel_tool_calls' in raw:result['parallel_tool_calls']=raw['parallel_tool_calls']
    result['include']=list(dict.fromkeys([*(result.get('include') or []),'reasoning.encrypted_content']))
    if functions:namespaces.append({'type':'namespace','name':'camus','description':'Tools belonging to this learning workspace','tools':functions})
    if namespaces:result['tools']=namespaces
    choice=raw.get('tool_choice')
    if isinstance(choice,str):result['tool_choice']=choice
    elif isinstance(choice,dict):
        name=choice.get('function',choice).get('name')
        if name not in seen:raise ConnectionError('invalid_tool_choice','Choose a tool included in this request.')
        result['tool_choice']={'type':'function','name':name,'namespace':'camus'}
    return result


def stream_error(event):
    response = event.get('response')
    nested = response.get('error') if isinstance(response, dict) else None
    error = nested or event.get('error') or event
    code=error.get('code') if isinstance(error,dict) else None
    if code in {'subscription_sharing_usage_limit_exceeded','subscription_sharing_usage_unavailable','rate_limit_exceeded','insufficient_quota'}:
        return ConnectionError('usage_limit','ChatGPT usage is unavailable or its limit was reached. Choose another provider or review usage in ChatGPT.',429)
    return ConnectionError('inference_failed','The model did not complete this response. Retry or choose another provider.',502)


def validate_event(event):
    """Check provider state before forwarding bytes or caching reasoning."""
    if not isinstance(event, dict):
        raise ConnectionError('invalid_stream', 'The model returned an invalid event.', 502)
    kind = event.get('type')
    if event.get('error') or kind in ('error', 'response.failed', 'response.incomplete',
                                      'response.cancelled', 'response.canceled'):
        raise stream_error(event)
    if not isinstance(kind, str) or not NAME.fullmatch(kind):
        raise ConnectionError('invalid_stream', 'The model returned an invalid event.', 502)
    response = event.get('response')
    if isinstance(response, dict) and (response.get('error') or response.get('status') in
                                      ('failed', 'incomplete', 'cancelled', 'canceled')):
        raise stream_error(event)
    if kind == 'response.completed':
        # Some compatible senders omit status but include the final output.
        if not isinstance(response, dict) or not response or response.get('status', 'completed') != 'completed':
            raise ConnectionError('interrupted_stream', 'The response ended before completion.', 502)


class Completion:
    def __init__(self,model):
        self.model=model;self.id='chatcmpl-'+uuid.uuid4().hex;self.created=int(time.time())
        self.text='';self.calls={};self.usage={};self.completed=False

    def chunk(self,delta=None,finish=None,usage=None):
        value={'id':self.id,'object':'chat.completion.chunk','created':self.created,'model':self.model,
               'choices':[] if usage is not None else [{'index':0,'delta':delta or {},'finish_reason':finish}]}
        if usage is not None:value['usage']=usage
        return value

    def feed(self,event):
        type=event.get('type');chunks=[]
        if type=='response.output_text.delta':
            delta=event.get('delta','');self.text+=delta;chunks.append(self.chunk({'content':delta}))
        elif type=='response.output_item.added' and event.get('item',{}).get('type')=='function_call':
            item=event['item'];index=len(self.calls)
            call={'index':index,'id':item['call_id'],'type':'function','function':{'name':item['name'],'arguments':''}}
            self.calls[event['output_index']]=call
            chunks.append(self.chunk({'tool_calls':[copy.deepcopy(call)]}))
        elif type=='response.function_call_arguments.delta':
            call=self.calls.get(event.get('output_index'))
            if call is None:raise ConnectionError('invalid_stream','The model returned an invalid tool stream.',502)
            delta=event.get('delta','');call['function']['arguments']+=delta
            chunks.append(self.chunk({'tool_calls':[{'index':call['index'],'function':{'arguments':delta}}]}))
        elif type=='response.completed':
            response=event.get('response',{})
            if response.get('status','completed')!='completed':raise stream_error(event)
            usage=response.get('usage') or {}
            self.usage={'prompt_tokens':usage.get('input_tokens',0),'completion_tokens':usage.get('output_tokens',0),'total_tokens':usage.get('total_tokens',usage.get('input_tokens',0)+usage.get('output_tokens',0))}
            for index,item in enumerate(response.get('output',[])):
                if item.get('type')=='function_call':
                    call=self.calls.get(index)
                    if call is None:
                        call={'index':len(self.calls),'id':item['call_id'],'type':'function','function':{'name':item['name'],'arguments':item.get('arguments','')}}
                        self.calls[index]=call;chunks.append(self.chunk({'tool_calls':[copy.deepcopy(call)]}))
                    elif item.get('arguments') and item['arguments']!=call['function']['arguments']:
                        previous=call['function']['arguments']
                        if not item['arguments'].startswith(previous):raise ConnectionError('invalid_stream','The final tool arguments did not match the response stream.',502)
                        tail=item['arguments'][len(previous):];call['function']['arguments']=item['arguments']
                        chunks.append(self.chunk({'tool_calls':[{'index':call['index'],'function':{'arguments':tail}}]}))
            # Some compliant transports include the final text without deltas.
            if not self.text:
                self.text=''.join(p.get('text','') for item in response.get('output',[]) if item.get('type')=='message' for p in item.get('content',[]) if p.get('type')=='output_text')
                if self.text:chunks.append(self.chunk({'content':self.text}))
            self.completed=True
            chunks.append(self.chunk(finish='tool_calls' if self.calls else 'stop'))
        elif type in {'response.failed','response.incomplete','error'}:
            raise stream_error(event)
        return chunks

    def result(self):
        if not self.completed:
            raise ConnectionError('interrupted_stream','The model response was interrupted before completion.',502)
        message={'role':'assistant','content':self.text or None}
        if self.calls:message['tool_calls']=[{k:v for k,v in call.items() if k!='index'} for call in self.calls.values()]
        return {'id':self.id,'object':'chat.completion','created':self.created,'model':self.model,
                'choices':[{'index':0,'message':message,'finish_reason':'tool_calls' if self.calls else 'stop'}],'usage':self.usage}


async def events(response):
    lines=[];size=0
    async for line in response.aiter_lines():
        if not line:
            if lines:
                value='\n'.join(lines);lines=[];size=0
                if value=='[DONE]':continue
                try:yield json.loads(value)
                except ValueError:raise ConnectionError('invalid_stream','The model returned an invalid event.',502) from None
        elif line.startswith('data:'):
            value=line[5:].lstrip();size+=len(value)
            if size>8*1024*1024:raise ConnectionError('invalid_stream','The model event exceeds the supported size.',502)
            lines.append(value)
    if lines:
        try:yield json.loads('\n'.join(lines))
        except ValueError:raise ConnectionError('invalid_stream','The model returned an invalid event.',502) from None
