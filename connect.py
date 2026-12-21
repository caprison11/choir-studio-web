from grid import detect_grid
from PIL import Image,ImageDraw
def connect(im):
 im=im.copy().convert('L');draw=ImageDraw.Draw(im);scale=im.width/390
 for s in detect_grid(im):
  if not s['xs']:continue
  x=s['xs'][0]*scale
  draw.line((x,(s['ys'][0]-6)*scale,x,(s['ys'][-1]+6)*scale),fill=0,width=3)
 return im
if __name__=='__main__':
 import sys
 connect(Image.open(sys.argv[1])).save(sys.argv[2])
