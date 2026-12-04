"""Saved native local-video fixture in the disposable UI stack; no transcription."""
import hashlib,json,os,subprocess,tempfile
from pathlib import Path
from deeptutor.reading.store import ReadingStore
from deeptutor.reading.catalog_store import ReadingCatalogStore
from deeptutor.reading.catalog_models import SourceKind,IngestionStatus
from deeptutor.reading.models import OutlineEntry,UnitReference
assert os.environ.get('CAMUS_SAVED_VIDEO_FIXTURE')=='isolated-native-ui'
with tempfile.TemporaryDirectory(prefix='camus-video-ui-') as folder:
    clip=Path(folder)/'recorded-seminar.webm'
    subprocess.run(['ffmpeg','-hide_banner','-loglevel','error','-f','lavfi','-i','testsrc2=size=320x180:rate=10','-t','24','-an','-c:v','libvpx','-b:v','120k','-threads','1',str(clip)],check=True,timeout=60,capture_output=True)
    raw=clip.read_bytes()
store=ReadingStore();mid=hashlib.sha256(raw).hexdigest()[:16];assert not store.exists(mid)
texts=['Begin with a question and identify the claim.','Compare the explanation with its evidence.','Return to the evidence and write a question for review.']
store.ingest_units(mid,filename='recorded-seminar.webm',title='A recorded seminar',units=texts,unit='segment',mime='video/webm',render_mode='video',extractor='pre-extracted',raw_data=raw,outline=[OutlineEntry(locator=i,title='00:'+str((i-1)*8).zfill(2)) for i in range(1,4)],unit_refs=[UnitReference(locator=i,source_href='#t='+str((i-1)*8),title='00:'+str((i-1)*8).zfill(2)) for i in range(1,4)])
catalog=ReadingCatalogStore(store.root);catalog.upsert_material(content_id=mid,material_id=mid,filename='recorded-seminar.webm',title='A recorded seminar',source_kind=SourceKind.VIDEO,mime='video/webm',render_mode='video',duration_seconds=24,status=IngestionStatus.READY)
print(json.dumps({'materialId':mid,'nativeStorage':True,'realGeneratedClip':True,'duration':24,'savedTranscript':True,'transcriptionPerformed':False,'modelCalls':False}))
