"""Search the expected accidental slot for a two-diagonal double-sharp glyph."""
from pathlib import Path
from PIL import Image
import numpy as np
from numpy.lib.stride_tricks import sliding_window_view
def apply_sharps(b,img):
 clef=b.get('clef');scale=img.shape[1]/390
 if not clef or tuple(clef[:2]) not in [('G','2'),('F','4')] or clef[2]!='0':return
 center=34 if clef[0]=='G' else 22 # B4 or D3
 gap=b['gap']*scale
 ref=Image.open(Path(__file__).with_name('double-sharp.png')).convert('L')
 t=np.array(ref.resize((max(8,round(21*gap/13)),max(5,round(11*gap/13)))),dtype=float);t-=t.mean()
 norm=(t*t).sum()**.5
 for e in b['events']:
  p=e['p']
  if '##' in p or 'b' in p:continue
  degree=int(p[-1])*7+'CDEFGAB'.index(p[0]);x=(b['left']+e['x']*b['gap']/10)*scale;y=b['sy']*scale-(degree-center)*gap/2
  x0=max(0,round(x-gap*2.6));x1=min(img.shape[1],round(x+gap*.5));y0=max(0,round(y-gap*1.45));y1=min(img.shape[0],round(y+gap*1.45))
  region=img[y0:y1,x0:x1]
  if region.shape[0]<t.shape[0] or region.shape[1]<t.shape[1]:continue
  windows=sliding_window_view(region,t.shape).astype(float);windows-=windows.mean(axis=(-1,-2),keepdims=True)
  score=(windows*t).sum(axis=(-1,-2))/(norm*np.maximum(1,(windows**2).sum(axis=(-1,-2))**.5))
  if score.max()>.91:
   b['changes'].append('원본 겹올림표 기호 대조');e['p']=p[0]+'##'+p[-1]
