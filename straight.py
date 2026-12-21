import numpy as np
from scipy.signal import find_peaks
from scipy.ndimage import map_coordinates,median_filter
from PIL import Image
def flatten(im):
 a=np.array(im.convert('L'));h,w=a.shape;xs=np.linspace(.12*w,.87*w,45).astype(int)
 def rows(x):
  v=(a[:,max(0,x-17):x+18]<170).mean(axis=1)
  peaks=find_peaks(v,height=.59,distance=5)[0]
  groups=[]
  for y in peaks:
   if groups and y<=groups[-1][-1]+4:continue
   for gap in np.arange(max(5,w*.005),w*.012,.25):
    exp=y+gap*np.arange(5);near=peaks[np.abs(exp[:,None]-peaks).argmin(axis=1)]
    if np.max(abs(exp-near))<=1.55:
     groups.append(near);break
  return groups
 gs=[rows(x) for x in xs];lengths=[len(g) for g in gs]
 from collections import Counter
 count=Counter(lengths).most_common(1)[0][0]; ids=[j for j,g in enumerate(gs) if len(g)==count]
 if count<1 or len(ids)<4:return im.convert('L')
 centers=np.array([[np.mean(line) for line in gs[j]] for j in ids])
 med=np.median(centers,axis=0);ids=[j for j,ys in zip(ids,centers) if np.max(np.abs(ys-med))<w*.04]
 if len(ids)<3:return im.convert('L')
 curves=np.array([np.interp(np.arange(w),xs[ids],[np.mean(gs[j][k]) for j in ids]) for k in range(count)])
 y=np.arange(h);out=np.empty_like(a)
 for x in range(w):
  src=np.interp(y,np.r_[0,med,h-1],np.r_[0,curves[:,x],h-1]);out[:,x]=np.interp(src,y,a[:,x])
 return Image.fromarray(out)
if __name__=='__main__':
 import sys
 im=Image.open(sys.argv[1]);flatten(im).save(sys.argv[2])
