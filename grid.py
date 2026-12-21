import numpy as np
from PIL import Image
from scipy.signal import find_peaks
from scipy.ndimage import maximum_filter1d
def detect_grid(im):
 a=np.asarray(im.convert('L'));h,w=a.shape;scale=w/390
 v=(a[:,int(w*.17):int(w*.86)]<165).mean(axis=1)
 peaks=find_peaks(v,distance=max(3,round(scale*1.8)),height=.28)[0];groups=[]
 for y in peaks:
  if not groups or y-groups[-1][-1]>scale*6.4:groups.append([])
  groups[-1].append(y)
 groups=[g for g in groups if 4<=len(g)<=9]
 if len(groups)%4:return []
 grids=[]
 for i in range(0,len(groups),4):
  gs=groups[i:i+4];centers=[np.median(g) for g in gs]
  # Dense vertical strokes on several staves and inside the piano brace.
  def support(t,b):
   profile=(a[round(t):round(b)]<168).mean(axis=0)
   return maximum_filter1d(profile,max(3,round(scale*1.6)))
  cols=[support(c-scale*5.8,c+scale*5.8) for c in centers]
  between=support(centers[2]+scale*5,centers[3]-scale*5)
  score=(np.sort(cols,axis=0)[1:].mean(axis=0)*.66+between*.34)
  xs=find_peaks(score,height=.79,distance=round(scale*7))[0]
  grids.append({'ys':[float(n/scale) for n in centers],'xs':[round(x/scale,1) for x in xs]})
 return grids
if __name__=='__main__':
 for i in range(1,8):print(i,[s['xs'] for s in detect_grid(Image.open(f'/tmp/score7/p{i}c.png'))])
