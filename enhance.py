from PIL import Image,ImageDraw
import numpy as np
from scipy.ndimage import median_filter
from grid import detect_grid
def enhance(im):
 im=im.convert('L');a=np.asarray(im);k=im.width/390;grids=detect_grid(im);out=im.copy();d=ImageDraw.Draw(out)
 for grid in grids:
  curves=[]
  for cy in grid['ys']:
   yc=round(cy*k);crop=a[max(0,yc-round(15*k)):min(im.height,yc+round(15*k))]
   spans=np.where((crop<155).sum(axis=0)>=6)[0]
   if not len(spans):break
   # Determine extent by a sustained presence of staff ink.
   dense=np.convolve(((crop<165).sum(axis=0)>=5).astype(float),np.ones(30)/30,'same')>.80
   xs=np.where(dense)[0]
   if not len(xs):break
   L,R=xs[0],xs[-1]
   xcoords=np.arange(L+8,R,16)
   if len(xcoords)<3:break
   linepos=[]
   for x in xcoords:
    v=(a[:,max(0,x-10):x+11]<170).mean(axis=1)
    opts=[]
    for gap in np.arange(2.75*k,4*k+.2,.45):
     y=np.arange(max(0,yc-int(k*6)),min(im.height-1,yc+int(k*6)),.5)
     lines=np.rint(y[:,None]+np.arange(-2,3)*gap).astype(int);ss=v[lines].mean(axis=1)-.002*np.abs(y-yc);j=ss.argmax()
     opts.append((ss[j],y[j],gap))
    _,best,gap=max(opts);linepos.append((best,gap))
   curve=median_filter(np.array(linepos),size=(5,1));curves.append((L,R,xcoords,curve))
  if len(curves)!=4:continue
  left=int(np.median([c[0] for c in curves]));right=int(np.median([c[1] for c in curves]))
  for L,R,xx,curve in curves:
   for j in range(-2,3):
    yy=curve[:,0]+j*curve[:,1];d.line([(left,float(yy[0]))]+list(zip(xx.tolist(),yy.tolist()))+[(right,float(yy[-1]))],fill=0,width=2)
  d.line((left,curves[0][3][0,0]-2*curves[0][3][0,1],left,curves[-1][3][0,0]+2*curves[-1][3][0,1]),fill=0,width=3)
 return out
if __name__=='__main__':
 import sys
 enhance(Image.open(sys.argv[1])).save(sys.argv[2])
