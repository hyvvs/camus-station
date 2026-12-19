import json
import unittest
import httpx
from chatgpt import ConnectionError
from response_bridge import response_body, Completion, events

class BodyTests(unittest.TestCase):
    def test_full_history_and_native_function_names_are_preserved(self):
        raw={'model':'account-model','store':True,'stream':False,'temperature':.7,'max_tokens':300,'previous_response_id':'unused',
             'messages':[{'role':'system','content':'Be a tutor'},{'role':'user','content':'Use the lookup'},
                         {'role':'assistant','content':None,'tool_calls':[{'id':'call_1','type':'function','function':{'name':'kb.lookup','arguments':'{"key":"a"}'}}]},
                         {'role':'tool','tool_call_id':'call_1','content':'Evidence'}],
             'tools':[{'type':'function','function':{'name':'kb.lookup','parameters':{'type':'object','properties':{'key':{'type':'string'}}}}}]}
        result=response_body(raw)
        self.assertFalse(result['store']);self.assertTrue(result['stream'])
        self.assertNotIn('temperature',result);self.assertNotIn('max_tokens',result);self.assertNotIn('previous_response_id',result)
        self.assertEqual(result['instructions'],'Be a tutor')
        self.assertEqual(result['input'][1]['name'],'kb.lookup');self.assertEqual(result['input'][1]['arguments'],'{"key":"a"}')
        self.assertEqual(result['input'][2],{'type':'function_call_output','call_id':'call_1','output':'Evidence'})
        self.assertEqual(result['tools'][0]['type'],'namespace');self.assertEqual(result['tools'][0]['tools'][0]['name'],'kb.lookup')
        self.assertFalse(result['tools'][0]['tools'][0]['strict'])

    def test_direct_native_cache_markers_removed_without_touching_conversation_or_schema(self):
        raw={'model':'m','input':[{'role':'user','content':[{'type':'input_text','text':'prompt_cache_breakpoint is literal study text','prompt_cache_breakpoint':{'mode':'explicit'}}]},
            {'type':'reasoning','id':'r','encrypted_content':'unchanged'},
            {'type':'function_call','call_id':'call-1','name':'read_skill','arguments':'{"prompt_cache_breakpoint":"literal argument"}'}],
            'prompt_cache_options':{'mode':'explicit'},'tools':[{'type':'function','name':'read_skill','parameters':{'type':'object','properties':{'prompt_cache_breakpoint':{'type':'string'}}}}]}
        before=json.loads(json.dumps(raw));result=response_body(raw)
        self.assertNotIn('prompt_cache_options',result);self.assertNotIn('prompt_cache_breakpoint',result['input'][0]['content'][0])
        self.assertEqual(raw,before)
        self.assertEqual(result['input'][0]['content'][0]['text'],raw['input'][0]['content'][0]['text'])
        self.assertEqual(result['input'][1],raw['input'][1]);self.assertEqual(result['input'][2]['arguments'],raw['input'][2]['arguments'])
        self.assertIn('prompt_cache_breakpoint',result['tools'][0]['tools'][0]['parameters']['properties'])

    def test_inline_images_files_and_structured_output(self):
        result=response_body({'model':'m','messages':[{'role':'user','content':[{'type':'text','text':'Read this'},
            {'type':'image_url','image_url':{'url':'data:image/png;base64,AA=='}},
            {'type':'file','file':{'file_data':'data:application/pdf;base64,AA==','filename':'study.pdf'}}]}],
            'response_format':{'type':'json_schema','json_schema':{'name':'outline','schema':{'type':'object'},'strict':True}}})
        self.assertEqual([x['type'] for x in result['input'][0]['content']],['input_text','input_image','input_file'])
        self.assertEqual(result['text']['format']['name'],'outline')

    def test_unsupported_capabilities_fail_explicitly(self):
        for type in ['image_generation','file_search','code_interpreter','computer','mcp','tool_search']:
            with self.assertRaises(ConnectionError) as error:
                response_body({'model':'m','input':'hello','tools':[{'type':type}]})
            self.assertEqual(error.exception.code,'unsupported_capability')
        with self.assertRaises(ConnectionError):
            response_body({'model':'m','messages':[{'role':'user','content':[{'type':'input_audio','data':'AA=='}]}]})

    def test_tool_choice_and_direct_responses(self):
        result=response_body({'model':'m','input':'hello','store':True,'stream':False,
                             'tools':[{'type':'function','name':'lookup','parameters':{}}],
                             'tool_choice':{'type':'function','name':'lookup'}})
        self.assertEqual(result['tool_choice'],{'type':'function','name':'lookup','namespace':'camus'})
        self.assertEqual(result['input'],'hello')
        with self.assertRaises(ConnectionError):
            response_body({'model':'m','input':'x','tool_choice':{'type':'function','name':'not_in_tools'}})


class CompletionTests(unittest.TestCase):
    def test_aggregated_answer_requires_terminal_completion(self):
        value=Completion('m');value.feed({'type':'response.output_text.delta','delta':'Hello'})
        with self.assertRaises(ConnectionError):value.result()
        chunks=value.feed({'type':'response.completed','response':{'status':'completed','usage':{'input_tokens':7,'output_tokens':3}}})
        self.assertEqual(value.result()['choices'][0]['message']['content'],'Hello')
        self.assertEqual(value.result()['usage']['total_tokens'],10)
        self.assertEqual(chunks[-1]['choices'][0]['finish_reason'],'stop')

    def test_streamed_tool_arguments_and_call_ids(self):
        value=Completion('m')
        start=value.feed({'type':'response.output_item.added','output_index':1,'item':{'type':'function_call','call_id':'call_x','name':'lookup'}})
        encoded=json.dumps(start)
        pieces=[]
        for delta in ['{"id":','"42"}']:
            pieces+=value.feed({'type':'response.function_call_arguments.delta','output_index':1,'delta':delta})
        value.feed({'type':'response.completed','response':{'output':[{'type':'reasoning'},{'type':'function_call','call_id':'call_x','name':'lookup','arguments':'{"id":"42"}'}]}})
        call=value.result()['choices'][0]['message']['tool_calls'][0]
        self.assertEqual(call['id'],'call_x');self.assertEqual(call['function']['name'],'lookup');self.assertEqual(call['function']['arguments'],'{"id":"42"}')
        self.assertEqual(''.join(x['choices'][0]['delta']['tool_calls'][0]['function']['arguments'] for x in pieces),'{"id":"42"}')
        self.assertIn('call_x',encoded)
        self.assertEqual(value.result()['choices'][0]['finish_reason'],'tool_calls')

    def test_late_quota_failure_is_not_success(self):
        value=Completion('m');value.feed({'type':'response.output_text.delta','delta':'Partial'})
        with self.assertRaises(ConnectionError) as error:
            value.feed({'type':'response.failed','response':{'error':{'code':'subscription_sharing_usage_limit_exceeded','message':'private upstream details'}}})
        self.assertEqual(error.exception.code,'usage_limit');self.assertNotIn('private',str(error.exception))
        with self.assertRaises(ConnectionError):value.result()

    def test_terminal_only_text_and_incomplete_stream(self):
        value=Completion('m');value.feed({'type':'response.completed','response':{'output':[{'type':'message','content':[{'type':'output_text','text':'Final'}]}]}})
        self.assertEqual(value.result()['choices'][0]['message']['content'],'Final')
        with self.assertRaises(ConnectionError):Completion('m').feed({'type':'response.incomplete'})

class EventTests(unittest.IsolatedAsyncioTestCase):
    async def test_multiline_sse_and_trailing_event(self):
        response=httpx.Response(200,content=b'event: response.output_text.delta\ndata: {"type":"response.output_text.delta",\ndata: "delta":"hello"}\n\ndata: {"type":"response.completed"}')
        values=[x async for x in events(response)]
        self.assertEqual(values[0]['delta'],'hello');self.assertEqual(values[1]['type'],'response.completed')

if __name__=='__main__':unittest.main()
