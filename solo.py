import numpy as np
from PIL import Image,ImageDraw
from grid import detect_grid
from barlines import boundaries
def solos(raw,flat):
 k=flat.width/390;outputs=[Image.new('L',flat.size,255) for _ in range(4)]
 for s in detect_grid(flat):
  edges=[x for x,_ in boundaries(raw,flat,s)]
  if len(edges)<2:continue
  for idx,(y,im) in enumerate(zip(s['ys'],outputs)):
   lo=max(0,round((y-17)*k));hi=min(im.height,round((y+17)*k))
   src=flat.crop((0,lo,flat.width,hi));im.paste(src,(0,lo));d=ImageDraw.Draw(im)
   for x in edges:
    d.line((x*k,(y-5.5)*k,x*k,(y+5.5)*k),fill=0,width=2)
 return outputs
if __name__=='__main__':
 from pathlib import Path
 import sys
 n=int(sys.argv[1]);path=Path('/tmp/score7')
 for tag,im in zip('fghi',solos(Image.open(path/f'p{n}a.png'),Image.open(path/f'p{n}c.png'))):im.save(path/f'p{n}{tag}.png')
