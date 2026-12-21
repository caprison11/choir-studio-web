"""Verify an upper tuplet numeral, beam and stems at three OMR columns."""
from pathlib import Path
from functools import lru_cache
import numpy as np
from PIL import Image
from scipy import ndimage

def normalized(mask):
    yy,xx=np.nonzero(mask)
    tile=mask[yy.min():yy.max()+1,xx.min():xx.max()+1]
    return np.asarray(Image.fromarray(tile.astype('uint8')*255).resize((16,24),Image.Resampling.BILINEAR))>120

@lru_cache(maxsize=1)
def numeral():
    return normalized(np.asarray(Image.open(Path(__file__).with_name('triplet-three.png')).convert('L'))<160)

def printed_triplet(img,b,notes):
    scale=img.shape[1]/390
    gap=b['gap']*scale
    xs=np.array([(b['left']+e['x']*b['gap']/10)*scale for e in notes])
    center=b['sy']*scale
    x0=max(0,int(xs[1]-2*gap));y0=max(0,int(center-12*gap))
    roi=img[y0:int(center+4*gap),x0:int(xs[1]+2.5*gap)]<160
    components,count=ndimage.label(roi,np.ones((3,3)))
    for idx,box in enumerate(ndimage.find_objects(components),1):
        y,x=box;h=y.stop-y.start;w=x.stop-x.start
        if not (.85*gap<h<1.85*gap and .42*gap<w<1.35*gap):continue
        mask=normalized(components[box]==idx);ref=numeral()
        if (mask&ref).sum()/(mask|ref).sum()<.67:continue
        mid=x0+(x.start+x.stop)/2
        if abs(mid-(xs[0]+xs[-1])/2)>1.55*gap:continue
        # Test beam thickness along its slope, then trace all three stems below it.
        for offset in (.45,.7,.95,1.2,1.45):
            stems=np.rint(xs+offset*gap).astype(int)
            xx=np.arange(stems[0]+2,stems[-1]-1)
            if not len(xx) or stems[0]<2 or stems[-1]+2>=img.shape[1]:continue
            for slope in (0,-.06,.06,-.12,.12):
                for cy in range(int(y0+y.stop+.15*gap),int(y0+y.stop+1.5*gap)):
                    yy=np.rint(cy+(xx-mid)*slope).astype(int)
                    if yy.min()<0 or yy.max()+3*gap>=img.shape[0]:continue
                    if any((img[yy+dy,xx]<160).mean()<.88 for dy in (0,max(1,round(.21*gap)))):continue
                    def stem(x):
                        top=int(cy+(x-mid)*slope+.45*gap)
                        return (img[top:top+round(1.5*gap),x-2:x+3]<160).any(axis=1).mean()>.84
                    if all(stem(x) for x in stems):return True
    return False

def repair_image_triplets(lanes,img):
    for b in lanes:
        groups=[]
        for e in sorted(b.get('events',[]),key=lambda e:e['x']):
            if not groups or e['x']-groups[-1][0]['x']>4:groups.append([])
            groups[-1].append(e)
        for i in range(len(groups)-2):
            notes=[max(group,key=lambda e:(int(e['p'][-1]),'CDEFGAB'.index(e['p'][0]))) for group in groups[i:i+3]]
            start=notes[0]['t']
            if abs(start-round(start))>.001 or any(e['d']!=.5 or abs(e['t']-start-j*.5)>.001 for j,e in enumerate(notes)):continue
            if i+3<len(groups) and not any(abs(e['t']-start-1)<.001 for e in groups[i+3]):continue
            if not printed_triplet(img,b,notes):continue
            for j,e in enumerate(notes):e.update(t=start+j/3,d=1/3,tuplet=True)
            b['changes'].append(f'{start+1:g}박 원본 숫자 3·빔·음표 기둥 확인')
