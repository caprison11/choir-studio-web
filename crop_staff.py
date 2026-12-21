"""Retry an empty treble staff using its detected bar edges and printed stems."""
import numpy as np
from scipy.ndimage import binary_opening,label,find_objects
from PIL import Image
from image_triplets import normalized,numeral

def melody(crop,g,center,details=False):
    ink=crop<155
    v=binary_opening(ink,structure=np.ones((round(2.4*g),1)))
    boxes=find_objects(label(v)[0]); notes=[]
    for yy,xx in sorted(boxes,key=lambda b:b[1].start):
        # The leftmost top pixel follows the stem rather than the joined head.
        top=yy.start
        pixels=np.flatnonzero(v[top,xx])+xx.start
        x=round(pixels.mean())
        if x<g or x>ink.shape[1]-g:continue
        # Fit the local five staff lines to the ink on both sides of the stem.
        cols=np.arange(max(0,x-round(g*2.8)),min(ink.shape[1],x+round(g*2.8)))
        candidates=[]
        for gap in np.arange(g*.88,g*1.12,.25):
            for mid in np.arange(center-g*1.5,center+g*1.5,.5):
                rows=np.rint(mid+np.arange(-2,3)*gap).astype(int)
                if min(rows)<0 or max(rows)>=len(ink):continue
                score=ink[rows[:,None],cols].mean()
                candidates.append((score,-abs(mid-center)*.0001,mid,gap))
        if not candidates:continue
        _,_,mid,gap=max(candidates)
        if top>mid-gap*1.35:continue
        pitches=[]
        for k in range(-7,9):
            y=round(mid+k*gap/2);left=x-round(.66*g)
            if y-top<2*g or y>yy.stop+g*.3:continue
            off=round(.26*g);w=round(g*.29)
            if y+off>=len(ink) or y-off<0:continue
            density=ink[y-off:y+off+1,left-w:left+w+1].mean()
            if density>.88:pitches.append(k)
        if pitches:notes.append((x,top,min(pitches),max(pitches),mid,gap) if details else (x,top,min(pitches)))
    return notes

def read_crop(flat,left,right,sy,gap,meter,fifths):
    s=flat.width/390;g=gap*s
    lo=max(0,round((sy-6.8*gap)*s));x0=max(0,round(left*s))
    img=np.asarray(flat.crop((x0,lo,round(right*s),round((sy+5*gap)*s))).convert('L'))
    notes=melody(img,g,sy*s-lo)
    ink=img<155
    def beam(a,b):
        x,t,_=a;z,u,_=b
        cols=np.arange(x+2,z-1)
        if not len(cols):return False
        rows=np.rint(t+(u-t)*(cols-x)/(z-x)).astype(int)
        return any(all(ink[(rows+dy).clip(0,len(ink)-1),cols].mean()>.88 for dy in (h,h+round(.22*g))) for h in range(-1,round(.35*g)+1))
    groups=[]
    for note in notes:
        if groups and beam(groups[-1][-1],note):groups[-1].append(note)
        else:groups.append([note])
    durations=[]
    for group in groups:
        if len(group)==1:durations.append(1)
        elif len(group)==2:durations.extend([.5,.5])
        elif len(group)==3:
            x=(group[0][0]+group[-1][0])//2;y=group[1][1]
            roi=ink[max(0,y-round(3*g)):y,max(0,x-round(1.6*g)):x+round(1.6*g)]
            labs,_=label(roi);ok=False
            for idx,(ys,xs) in enumerate(find_objects(labs),1):
                if .75*g<ys.stop-ys.start<1.9*g and .4*g<xs.stop-xs.start<1.4*g:
                    m=normalized(labs[ys,xs]==idx);r=numeral()
                    if (m&r).sum()/(m|r).sum()>.62:ok=True
            if not ok:return []
            durations.extend([1/3]*3)
        else:return []
    if not notes or not any(len(a)==3 for a in groups) or abs(sum(durations)-meter)>.001:return []
    events=[];t=0
    for (x,_,k),d in zip(notes,durations):
        degree=34-k;p='CDEFGAB'[degree%7];alter='#' if fifths>0 and p in 'FCGDAEB'[:fifths] else 'b' if fifths<0 and p in 'BEADGCF'[:-fifths] else ''
        events.append(dict(p=p+alter+str(degree//7),t=t,d=d,x=(x/g-1.15)*10,chord=False,tuplet=d==1/3));t+=d
    return events

def retry_upper(lanes,flat,left,right,centers,context):
    from collections import Counter
    lane=lanes[0]
    if lane.get('source') or lane['events']:return
    clef,key,time=context
    peers=[b for b in lanes[1:] if b.get('gap')]
    if clef!='G' or key is None or not peers:return
    if time:meter=time[0]*4/time[1]
    else:
        ends=Counter()
        for peer in peers:
            spans={round(max(e['t']+e['d'] for e in alt),4) for alt in peer.get('alternatives',{}).values() if alt}
            if len(spans)==1:ends.update(spans)
        if not ends or ends.most_common(1)[0][1]<2:return
        meter=ends.most_common(1)[0][0]
    gap=float(np.median([b['gap'] for b in peers]))
    events=read_crop(flat,left,right,centers[0],gap,meter,key)
    if events:
        lane.update(events=events,source='crop',gap=gap,left=left,sy=centers[0],clef=['G','2','0'],flags=['윗선율만 복원 · 아래 화음 검토'])
        lane['changes'].append('마디선 안쪽 여성 보표를 잘라 윗선율 재판독')
