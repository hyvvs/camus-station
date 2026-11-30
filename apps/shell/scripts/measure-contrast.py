"""Measure text contrast against screenshot-sampled glass/background pixels.
Run with the repository Python venv (Pillow already used for visual evidence).
This is a focused text-contrast check, not a full WCAG accessibility audit.
"""
import json
import re
import sys
from pathlib import Path
from PIL import Image
folder = Path(sys.argv[1]).resolve()
prefix = sys.argv[2] if len(sys.argv) > 2 else "home"
im = Image.open(folder / (prefix + '-contrast-background.png')).convert('RGB')
def lum(rgb):
    rgb = [v/255 for v in rgb]
    return sum(w * (v/12.92 if v <= .04045 else ((v+.055)/1.055)**2.4) for v,w in zip(rgb,(.2126,.7152,.0722)))
results = []
for row in json.loads((folder/(prefix+'-contrast-runs.json')).read_text(encoding='utf-8')):
    nums = [float(v) for v in re.findall(r'[0-9.]+',row['color'])]
    if len(nums) < 3: continue
    alpha = nums[3] if len(nums) > 3 else 1
    if alpha == 0: continue
    ratios=[]
    for rect in row['rects']:
        for fx in (.1,.3,.5,.7,.9):
            for fy in (.2,.5,.8):
                x=min(im.width-1,max(0,round(rect['x']+rect['width']*fx)))
                y=min(im.height-1,max(0,round(rect['y']+rect['height']*fy)))
                bg=im.getpixel((x,y))
                fg=[alpha*c+(1-alpha)*b for c,b in zip(nums[:3],bg)]
                a,b=sorted([lum(fg),lum(bg)])
                ratios.append((b+.05)/(a+.05))
    large=row['fontSize']>=24 or (row['fontSize']>=18.66 and int(row['fontWeight'])>=700)
    threshold=3 if large else 4.5
    results.append({'text':row['text'],'minimumRatio':round(min(ratios),2),'required':threshold,'pass':min(ratios)>=threshold})
report={'method':'Computed foreground vs 15 screenshot background samples per visible text rectangle','textRuns':len(results),'minimumRatio':min(r['minimumRatio'] for r in results),'failures':[r for r in results if not r['pass']],'results':results}
(folder/(prefix+'-contrast-report.json')).write_text(json.dumps(report,indent=2),encoding='utf-8')
print(json.dumps({k:v for k,v in report.items() if k!='results'}))
raise SystemExit(1 if report['failures'] else 0)
