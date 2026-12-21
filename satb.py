"""Build four independent monophonic timelines from the two vocal staves."""
from collections import defaultdict
from pathlib import Path
from xml.etree import ElementTree as ET
import zipfile
import numpy as np
from crop_staff import melody

def markings(folder):
    result=set()
    for path in Path(folder).glob('*/*.omr'):
        with zipfile.ZipFile(path) as z:
            r=ET.fromstring(z.read('sheet#1/sheet#1.xml'))
        scale=float(r.find('picture').get('width'))/390
        for tag in ('head','alter'):
            for v in r.findall('.//inters/'+tag):
                b=v.find('bounds')
                if b is None or v.get('pitch') is None:continue
                x=(float(b.get('x'))+float(b.get('w'))/2)/scale
                y=(float(b.get('y'))+float(b.get('h'))/2)/scale
                result.add((x,y,round(float(v.get('pitch'))),v.get('shape')))
    return result

def staff_pitch(step,key):
    d=34-step
    p='CDEFGAB'[d%7]
    sharp=key>0 and p in 'FCGDAEB'[:key]
    flat=key<0 and p in 'BEADGCF'[:-key]
    return p+('#' if sharp else 'b' if flat else '')+str(d//7)

def arc(ink,x1,x2,head_y,g,side):
    # Detect a short arch between adjacent equal-pitch heads. Its vertex
    # must protrude into whitespace beyond the straight staff line.
    for offset in np.arange(.60,1.15,.08):
        xs=np.linspace(x1+.23*(x2-x1),x2-.17*(x2-x1),13)
        ys=np.rint(head_y+side*g*(offset+.35*np.sin(np.linspace(0,np.pi,13)))).astype(int)
        xx=np.rint(xs).astype(int)
        if min(ys)<4 or max(ys)+4>=len(ink):continue
        if ink[ys,xx].mean()>.77 and ink[ys+side*3,xx].mean()<.4:return True
    return False

def crop_parts(b,flat,marks,key):
    scale=flat.width/390;unit=b['gap'];g=unit*scale
    left=round(b['left']*scale);top=round((b['sy']-6.8*unit)*scale)
    end=round(left+(max(e['x'] for e in b['events'])/10+3)*g)
    crop=np.asarray(flat.crop((left,top,end,round((b['sy']+5*unit)*scale))).convert('L'))
    cols=melody(crop,g,b['sy']*scale-top,True)
    if len(cols)!=len(b['events']):return None
    upper=[];lower=[]
    for e,(x,_,hi,lo,mid,local) in zip(b['events'],cols):
        xp=(left+x-.6*g)/scale
        near=[k for cx,cy,k,shape in marks if shape=='NOTEHEAD_BLACK' and
              abs(cx-xp)<unit*.8 and abs(cy-(top+mid+k*local/2)/scale)<unit*.85 and hi<k<=hi+9]
        if near:lo=max(lo,max(near))
        upper.append([e['p'],round(e['t']*12),round(e['d']*12)])
        if lo>hi:
            p=staff_pitch(lo,key)
            if any(shape=='NATURAL' and k==lo and 0<xp-cx<2*unit and abs(cy-(top+mid+k*local/2)/scale)<unit for cx,cy,k,shape in marks):p=p[0]+p[-1]
            lower.append([p,upper[-1][1],upper[-1][2]])
    if not lower:return None
    for stream,side in ((upper,-1),(lower,1)):
        for j in range(len(stream)-1,0,-1):
            a,c=stream[j-1:j+1]
            if a[0]!=c[0] or a[1]+a[2]!=c[1]:continue
            i=next(k for k,v in enumerate(b['events']) if round(v['t']*12)==a[1])
            h=cols[i];q=cols[i+1];y=h[4]+(h[2] if side==-1 else h[3])*h[5]/2
            if any(arc(crop<155,h[0]+off*g,q[0]+off*g,y,g,side) for off in (-.6,-.3,0)):
                a[2]+=c[2];stream.pop(j)
    # An independently down-stemmed lower head may sustain across subsequent
    # upper beamed notes until the next beat boundary.
    for e in lower:
        i=next(k for k,v in enumerate(b['events']) if round(v['t']*12)==e[1])
        x,_,hi,lo,mid,local=cols[i]
        if e[2]==6 and e[1]%12==0 and i+1<len(cols) and not any(v[1]==e[1]+6 for v in lower):
            step=34-(int(e[0][-1])*7+'CDEFGAB'.index(e[0][0]))
            y=round(mid+step*local/2)
            patch=crop[y+round(.8*g):y+round(2.4*g),max(0,round(x-1.5*g)):round(x-.65*g)]
            if patch.size and (patch<155).mean(axis=0).max()>.85:e[2]=12
    return upper,lower

def split_staff(b):
    groups=defaultdict(list)
    for e in b['events']:groups[round(e['t']*12)].append(e)
    voices=[[],[]]
    def height(e):
        p=e['p'];return 12*int(p[-1])+[0,2,4,5,7,9,11]['CDEFGAB'.index(p[0])]+p.count('#')-p.count('b')
    for t,group in sorted(groups.items()):
        for voice,e in zip(voices,(max(group,key=height),min(group,key=height))):
            if voice and t<voice[-1][1]+voice[-1][2]:continue
            voice.append([e['p'],t,max(1,round(e['d']*12))])
    return voices

def sequences(lanes,flat,marks,key,meter):
    a=lanes[0]
    parts=(crop_parts(a,flat,marks,key) if a.get('source')=='crop' and key is not None else None) or split_staff(a)
    parts=list(parts)+split_staff(lanes[1])
    span=max([round(12*meter) if meter else 0]+[t+d for part in parts for _,t,d in part])
    output=[]
    for part in parts:
        seq=[];cursor=0
        for p,t,d in part:
            if t>cursor:seq.append(['쉼',t-cursor])
            seq.append([p,d]);cursor=t+d
        if span>cursor:seq.append(['쉼',span-cursor])
        output.append(seq)
    return output
