"""Real original parser/render/video operations on synthetic files; no provider turn."""
import argparse
import asyncio
import contextlib
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory


def fixtures(root):
    from reportlab.pdfgen.canvas import Canvas
    from docx import Document
    from openpyxl import Workbook
    from pptx import Presentation
    from pptx.util import Inches
    from PIL import Image, ImageDraw, ImageFont
    pdf = root/'source.pdf'
    canvas = Canvas(str(pdf))
    canvas.drawString(40, 740, 'Synthetic learning connects evidence and understanding.')
    canvas.drawString(40, 710, 'Compare observations and explain the relationship between ideas.')
    for y, values in [(630, ['Topic','Practice']), (600,['Evidence','Explain']), (570,['Reasoning','Compare'])]:
        canvas.rect(40,y-10,440,30)
        for x,text in zip([50,270],values):
            canvas.drawString(x,y,text)
    canvas.line(250,560,250,650)
    canvas.showPage()
    canvas.drawString(40,740,'Practice transfers understanding to a new learning problem.')
    canvas.drawString(40,710,'Independent evidence helps us distinguish an explanation from a guess.')
    canvas.save()
    docx = root/'source.docx';document=Document();document.add_paragraph('Synthetic learning document');document.save(docx)
    xlsx = root/'source.xlsx';workbook=Workbook();workbook.active['A1']='Synthetic learning table';workbook.save(xlsx)
    pptx=root/'source.pptx';presentation=Presentation();slide=presentation.slides.add_slide(presentation.slide_layouts[6]);slide.shapes.add_textbox(Inches(1),Inches(1),Inches(6),Inches(1)).text='Synthetic learning slide';presentation.save(pptx)
    html=root/'source.html';html.write_text('<!doctype html><html><body><h1>Synthetic learning</h1><p>Evidence supports understanding.</p></body></html>',encoding='utf-8')
    image=Image.new('RGB',(1400,900),'white');draw=ImageDraw.Draw(image);font=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',48);draw.text((80,300),'Learning connects ideas and evidence.',font=font,fill='black');draw.text((80,390),'Practice makes understanding stronger.',font=font,fill='black');raster=root/'scan.png';image.save(raster)
    scanned=root/'scanned.pdf';canvas=Canvas(str(scanned),pagesize=(700,450));canvas.drawImage(str(raster),0,0,width=700,height=450);canvas.showPage();canvas.save()
    return [pdf,docx,xlsx,pptx,html],raster,scanned


def parsers(root):
    from deeptutor.services.parsing.engines.docling.engine import DoclingParser
    from deeptutor.services.parsing.engines.docling.config import DoclingConfig
    from deeptutor.services.parsing.engines.markitdown.engine import MarkItDownParser
    from deeptutor.services.parsing.engines.markitdown.config import MarkItDownConfig
    from deeptutor.services.parsing.engines.pymupdf4llm.engine import PyMuPDF4LLMParser
    from deeptutor.services.parsing.engines.pymupdf4llm.config import PyMuPDF4LLMConfig
    sources,raster,scanned=fixtures(root);receipt={}
    for name,parser,config,selected in [('docling',DoclingParser(),DoclingConfig(),sources),('markitdown',MarkItDownParser(),MarkItDownConfig(),sources),('pymupdf4llm',PyMuPDF4LLMParser(),PyMuPDF4LLMConfig(),sources[:1])]:
        assert parser.is_ready(config).ready,name+' readiness'
        completed=[]
        for source in selected:
            output=root/(name+'-'+source.suffix[1:]);output.mkdir()
            parser.parse(source,output,config=config)
            text=(output/(source.stem+'.md')).read_text(encoding='utf-8')
            assert 'synthetic learning' in text.lower(),name+' '+source.suffix+' actual text missing'
            if name=='docling' and source.suffix=='.pdf':
                blocks=json.loads((output/'source_content_list.json').read_text(encoding='utf-8'))
                assert {b['page_idx'] for b in blocks}=={0,1},'Physical PDF references lost'
                assert any(b['type']=='table' for b in blocks),'Original structured table missing'
            completed.append(source.suffix)
        receipt[name]={'actualOriginalFormats':completed}
    # Original Docling OCR is opt-in. A scanned PDF forces actual OCR, not a text layer.
    output=root/'docling-ocr';output.mkdir();DoclingParser().parse(scanned,output,config=DoclingConfig(do_ocr=True))
    assert 'learning connects ideas' in (output/'scanned.md').read_text(encoding='utf-8').lower()
    receipt['docling']['actualScannedPdfOcr']=True
    receipt['docling']['physicalPdfPagesAndStructuredTable']=True
    return receipt


async def manim(root):
    import os
    import psutil
    from deeptutor.agents.math_animator.renderer import ManimRenderService
    events=[]
    async def progress(message,raw):
        events.append(message)
    code='from manim import *\nclass NativeEvidence(Scene):\n def construct(self):\n  title=Text("Learning",font="DejaVu Sans")\n  equation=MathTex(r"x^2+1")\n  label=Text("学习",font="Noto Sans CJK SC")\n  self.add(VGroup(title,equation,label).arrange(DOWN))\n  self.wait(0.2)\n'
    qualities={}
    for quality,height in [('low',480),('medium',720),('high',1080)]:
        result=await ManimRenderService('native-'+quality,progress,output_dir=root/quality,workspace_root=root).render(code=code,output_mode='video',quality=quality)
        movies=list((root/quality/'artifacts').glob('*.mp4'));assert len(movies)==1 and movies[0].stat().st_size>1000
        probe=json.loads(subprocess.check_output(['ffprobe','-v','error','-show_streams','-of','json',str(movies[0])]))
        assert probe['streams'][0]['height']==height and result.source_code_path
        qualities[quality]={'height':height,'framesPerSecond':probe['streams'][0]['r_frame_rate']}
    image=await ManimRenderService('native-image',progress,output_dir=root/'image',workspace_root=root).render(code='### YON_IMAGE_1_START ###\n'+code+'### YON_IMAGE_1_END ###\n### YON_IMAGE_2_START ###\n'+code+'### YON_IMAGE_2_END ###',output_mode='image',quality='low')
    from PIL import Image
    pictures=list((root/'image/artifacts').glob('*.png'));assert len(pictures)==2
    for path in pictures:
        with Image.open(path) as picture:
            assert picture.width>0 and picture.height>0
    assert events and image.source_code_path
    # Trusted fixture launches an actual descendant; native cancellation must
    # terminate both processes. No provider/owner secret exists in this container.
    ready=asyncio.Event();pidfile=root/'cancel-pids.json'
    async def cancel_progress(message,raw):
        if 'CAMUS_RENDER_CANCELLATION_READY' in message:
            ready.set()
    slow='from manim import *\nimport os,sys,json,time,subprocess\nfrom pathlib import Path\nclass SlowEvidence(Scene):\n def construct(self):\n  child=subprocess.Popen([sys.executable,"-c","import time;time.sleep(60)"])\n  Path('+json.dumps(str(pidfile))+').write_text(json.dumps([os.getpid(),child.pid]))\n  print("CAMUS_RENDER_CANCELLATION_READY",flush=True)\n  time.sleep(60)\n'
    task=asyncio.create_task(ManimRenderService('native-cancel',cancel_progress,output_dir=root/'cancel').render(code=slow,output_mode='video',quality='low'))
    try:
        await asyncio.wait_for(ready.wait(),timeout=30)
        pids=json.loads(pidfile.read_text(encoding='utf-8'))
        assert all(psutil.pid_exists(pid) for pid in pids)
    finally:
        task.cancel()
        try:
            await task
        except asyncio.CancelledError:
            pass
    def alive(pid):
        try:
            return psutil.Process(pid).status()!=psutil.STATUS_ZOMBIE
        except psutil.NoSuchProcess:
            return False
    deadline=asyncio.get_running_loop().time()+5
    while any(alive(pid) for pid in pids):
        assert asyncio.get_running_loop().time()<deadline,'Native render descendant survived cancellation'
        await asyncio.sleep(0.05)
    from deeptutor.agents.math_animator.layout_probe import geometry_review
    review=await geometry_review('from manim import *\nclass NativeGeometry(Scene):\n def construct(self):\n  t=ValueTracker(1)\n  n=always_redraw(lambda: DecimalNumber(t.get_value()).to_edge(UP))\n  self.add(n)\n  self.play(t.animate.set_value(3))\n')
    assert review is not None and review.passed,'Packaged original geometry probe failed'
    return {'actualOriginalGeometryProbe':True,'actualOriginalMp4Qualities':qualities,'actualOriginalAnchoredPngCount':2,'actualTextCjkAndLatex':True,'nativeProgressEvents':len(events),'actualNativeProcessTreeCancellation':True,'securityScope':'Trusted synthetic source in an isolated secret-free test container only; contained untrusted worker remains required before owner activation.'}


async def video(root):
    from deeptutor.agents.video_lesson import runtime
    code='export const LESSON = {durationInFrames:60,fps:30,width:1920,height:1080};\nexport const Lesson = () => <div>{"A safe learning lesson. ".repeat(50)}</div>;'
    lesson=runtime.prepare_workdir(root/'lesson',code);bundle=root/'player.js';result=await runtime.build_lesson(lesson,bundle)
    assert result.ok and len(result.frames)==25,result.errors
    page=runtime.write_page(bundle,root/'lesson.html',title='Native learning evidence',language='en')
    assert page.stat().st_size>1000 and 'Native learning evidence' in page.read_text(encoding='utf-8')
    return {'actualNativeQuickJsFrames':len(result.frames),'actualSelfContainedPlayerBundle':True,'originalHtmlOutput':True,'providerTurns':0}


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('mode',choices=['parsers','manim','video']);args=parser.parse_args()
    with TemporaryDirectory(prefix='native-final-engines-') as temp, contextlib.redirect_stdout(sys.stderr):
        root=Path(temp)
        result=parsers(root) if args.mode=='parsers' else asyncio.run({'manim':manim,'video':video}[args.mode](root))
    print(json.dumps({'mode':args.mode,'originalEngines':result,'externalNetwork':False,'modelTurns':0,'limit':'Synthetic configured native operations only; complete original formats/modes, full workflows/providers and untrusted Manim containment remain required.'}))


if __name__=='__main__':
    main()
