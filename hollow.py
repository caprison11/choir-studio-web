"""Repair a single under-read half note in a continuous monophonic phrase."""
from pathlib import Path
import numpy as np
from numpy.lib.stride_tricks import sliding_window_view
from PIL import Image

def x_pos(lane,note):
 return lane['left']+note['x']*lane['gap']/10

def hollow_strength(img,lane,note):
 clef=lane.get('clef')
 if not clef or tuple(clef) not in [('G','2','0'),('F','4','0')]:return 0
 scale=img.shape[1]/390;gap=lane['gap']*scale
 center=34 if clef[0]=='G' else 22
 degree=int(note['p'][-1])*7+'CDEFGAB'.index(note['p'][0])
 x=x_pos(lane,note)*scale+.6*gap;y=lane['sy']*scale-(degree-center)*gap/2
 sample=img[max(0,round(y-2.5*gap)):round(y+2.5*gap),max(0,round(x-1.6*gap)):round(x+1.6*gap)]
 template=Image.open(Path(__file__).with_name('hollow-head.png')).convert('L')
 best=0
 for factor in (.9,1,1.1):
  t=np.asarray(template.resize((round(21*gap/13*factor),round(15*gap/13*factor))),dtype=float)
  if min(t.shape)<3 or any(a<b for a,b in zip(sample.shape,t.shape)):continue
  t-=t.mean();v=sliding_window_view(sample,t.shape).astype(float);v-=v.mean(axis=(-1,-2),keepdims=True)
  scores=(v*t).sum(axis=(-1,-2))/(np.linalg.norm(t)*np.maximum(1,np.linalg.norm(v,axis=(-1,-2))))
  best=max(best,float(scores.max()))
 return best

def repair_half_notes(lanes,img):
 # Use the original readings as witnesses so no repair can corroborate itself.
 pending=[]
 for lane in lanes:
  ev=sorted(lane['events'],key=lambda e:e['t'])
  if len(ev)<2 or lane.get('rests') or any(e.get('chord') for e in ev):continue
  if any(abs(a['t']+a['d']-b['t'])>.001 for a,b in zip(ev,ev[1:])):continue
  for i,e in enumerate(ev[:-1]):
   if e['d']!=1 or e.get('tuplet'):continue
   after=ev[i+1:]
   end=ev[-1]['t']+ev[-1]['d']+1
   if lane.get('beats') and abs(end-lane['beats']*4/lane['unit'])>.001:continue
   def seen(peer,n,t,d=None):
    return any(abs(v['t']-t)<.001 and (d is None or abs(v['d']-d)<.001) and abs(x_pos(peer,v)-x_pos(lane,n))<lane['gap']*.9 for v in peer['events'])
   witness=any(peer is not lane and peer.get('source') and seen(peer,e,e['t'],2) and all(seen(peer,n,n['t']+1) for n in after) for peer in lanes)
   if witness and hollow_strength(img,lane,e)>=.73:
    pending.append((lane,e,after));break
 for lane,note,after in pending:
  note['d']=2
  for n in after:n['t']+=1
  lane['changes'].append('빈 음표 머리와 다른 보표의 시작 박으로 2분음표 복원')
