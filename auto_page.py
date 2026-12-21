"""Three-scale/geometry OMR audit for two vocal staves plus grand piano."""
import base64,io,subprocess
from pathlib import Path
from PIL import Image
import numpy as np
from compare_choir import evaluate,extract,staff_context
from barlines import boundaries
from grid import detect_grid
from straight import flatten
from enhance import enhance
from solo import solos
from connect import connect
from sharpcheck import apply_sharps
from satb import markings,sequences
from crop_staff import retry_upper
from missing import repair_missing
from image_triplets import repair_image_triplets
from triplets import repair_triplets
from dotted import repair_dotted
from hollow import repair_half_notes

def image_uri(im):
 stream=io.BytesIO();im.convert('L').save(stream,'JPEG',quality=82)
 return 'data:image/jpeg;base64,'+base64.b64encode(stream.getvalue()).decode()

def auto_page(page,binary,tmp):
 def raster(width):
  import pymupdf
  s=min(width/page.rect.width,(width*2.2)/page.rect.height)
  pix=page.get_pixmap(matrix=pymupdf.Matrix(s,s),alpha=False)
  return Image.frombytes('RGB',(pix.width,pix.height),pix.samples)
 raw=raster(1500);flat=flatten(raw);passes={};warnings=[]
 for tag,img in [('a',raw),('b',raster(1900)),('c',flat),('d',connect(flat)),('e',enhance(flat)),*zip('fghi',solos(raw,flat))]:
  png=tmp/(tag+'.png');out=tmp/tag;img.save(png)
  try:
   proc=subprocess.run([binary,'-batch','-transcribe','-export','-output',str(out),'--',str(png)],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=240)
   if not proc.returncode and list(out.glob('*.mxl')):passes[tag]=extract(out)
   else:warnings.append(tag+' 판독 실패')
  except subprocess.TimeoutExpired:warnings.append(tag+' 시간 초과')
 if not passes:raise ValueError('모든 판독이 실패했습니다.')
 grid=detect_grid(flat)
 if not grid:raise ValueError('4보표 단위로 구분되지 않았습니다. 개별 페이지 판독을 사용하세요.')
 marks=markings(tmp)
 orig=np.asarray(raw.convert('L'));bars=[]
 for s in grid:
  centers=s['ys'];xs=[x for x,_ in boundaries(raw,flat,s)]
  if len(xs)<2:warnings.append('일부 보표의 마디선 추적 실패');continue
  for left,right in zip(xs,xs[1:]):
   lanes=[evaluate(passes,y,left,right,context=staff_context(passes,centers,i)) for i,y in enumerate(centers)]
   for b in lanes:
    b['events']=[dict(e) for e in b['events']];apply_sharps(b,orig)
   repair_half_notes(lanes,orig)
   repair_dotted(lanes,orig)
   repair_triplets(lanes)
   repair_image_triplets(lanes,orig)
   repair_missing(lanes,orig)
   retry_upper(lanes,flat,left,right,centers,staff_context(passes,centers,0))
   _,key,time=staff_context(passes,centers,0)
   meter=time[0]*4/time[1] if time else max((max((e["t"]+e["d"] for e in b["events"]),default=0) for b in lanes[:2]),default=0)
   if not meter:meter=max((max((e["t"]+e["d"] for e in b["events"]),default=0) for b in lanes[2:]),default=0)
   parts=sequences(lanes,flat,marks,key,meter)
   bars.append(dict(satb=parts,satbAuto=True,left=left,right=right,ys=centers,lanes=lanes))
 if not bars:raise ValueError('마디 경계를 결정하지 못했습니다.')
 return dict(bars=bars,image=image_uri(raw),warnings=warnings)
