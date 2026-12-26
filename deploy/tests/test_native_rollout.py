"""Safety boundary for a full native rollout; no Docker, account or model calls."""
from copy import deepcopy
import sys
from pathlib import Path
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from native_rollout import API_IMAGE,WORKER_IMAGE,RolloutRejected,validate_plan

class RolloutTests(unittest.TestCase):
    def fixture(self):
        before={"name":"test","services":{"gateway":{"image":"keep","environment":{"OWNER":"synthetic-private"}},"tutor-core-api":{"build":{"context":"native"},"environment":{"SAVED":"keep"},"volumes":[{"source":"native-data","target":"/app/data"}],"command":["python","native"],"networks":{"edge":{},"native":None},"depends_on":{"redis":{}}}},"networks":{"edge":{},"native":{"internal":True}},"volumes":{"native-data":{}}}
        after=deepcopy(before);api=after['services']['tutor-core-api'];api.pop('build');api.update(image=API_IMAGE,init=True);api['environment']['CAMUS_MANIM_WORKER_URL']='http://manim-worker:8086';api['networks']['manim-private']=None;api['depends_on']['manim-worker']={}
        after['networks']['manim-private']={'internal':True}
        after['services']['manim-worker']={'image':WORKER_IMAGE,'restart':'unless-stopped','ulimits':{'core':{},'nofile':{'soft':1024,'hard':1024}},'command':None,'entrypoint':None,'init':True,'user':'1000:1000','read_only':True,'cap_drop':['ALL'],'security_opt':['no-new-privileges:true'],'networks':{'manim-private':None},'mem_limit':2147483648,'cpus':2,'pids_limit':256,'tmpfs':['/job:rw,nosuid,nodev,size=1073741824,uid=1000,gid=1000,mode=0700','/tmp:rw,noexec,nosuid,nodev,size=268435456,mode=1777']}
        return before,after
    def test_exact_native_change_preserves_unknown_settings(self):
        before,after=self.fixture();original=deepcopy(after);self.assertTrue(validate_plan(before,after)['workerContained']);self.assertEqual(after,original)
    def test_host_or_credentials_cannot_be_added_to_worker(self):
        for field,value in [('volumes',['host:/host']),('environment',{'TOKEN':'synthetic'}),('ports',['8086:8086']),('privileged',True),('command',['other']),('entrypoint',['other']),('ulimits',{'core':{'soft':1,'hard':1}}),('network_mode','host')]:
            with self.subTest(field=field):
                before,after=self.fixture();after['services']['manim-worker'][field]=value
                with self.assertRaises(RolloutRejected):validate_plan(before,after)
    def test_original_data_and_identity_changes_are_rejected(self):
        for change in ['mount','setting','command','gateway','image','network','limit']:
            with self.subTest(change=change):
                before,after=self.fixture();api=after['services']['tutor-core-api']
                if change=='mount':api['volumes']=[]
                if change=='setting':api['environment']['SAVED']='changed'
                if change=='command':api['command']=['other']
                if change=='gateway':after['services']['gateway']['environment']['OWNER']='other'
                if change=='image':api['image']='unreviewed'
                if change=='network':after['networks']['manim-private']['internal']=False
                if change=='limit':after['services']['manim-worker']['pids_limit']=999
                with self.assertRaises(RolloutRejected):validate_plan(before,after)
if __name__=='__main__':unittest.main()
