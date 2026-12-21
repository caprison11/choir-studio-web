"""Detect a full beam and a short secondary beam at the right stem."""
import numpy as np

def beam_hook(img,lane,first,second):
 g=lane['gap']*img.shape[1]/390;scale=img.shape[1]/390
 clef=lane.get('clef')
 if not clef or tuple(clef) not in [('G','2','0'),('F','4','0')]:return False
 center=34 if clef[0]=='G' else 22
 pitch=lambda p:7*int(p[-1])+'CDEFGAB'.index(p[0])
 def pos(e):
  return (lane['left']+e['x']*lane['gap']/10)*scale+.65*g,lane['sy']*scale-(pitch(e['p'])-center)*g/2
 x1,y1=pos(first);x2,y2=pos(second)
 if not 1.7*g<x2-x1<13*g:return False
 def profile(xs,slope):
  ys=np.arange(max(0,int(min(y1,y2)-9*g)),min(img.shape[0],int(max(y1,y2)+9*g)))
  xx=np.rint(xs).astype(int); yy=ys[:,None]+np.rint((xs-x1)*slope).astype(int)
  return ys, (img[np.clip(yy,0,img.shape[0]-1),np.clip(xx,0,img.shape[1]-1)]<150).mean(axis=1)
 for direction in (-1,1):
  for dx in (-.35,.15,.65):
   stem=x2+(-direction*.60+dx)*g
   for slope in (0,-.06,.06,-.13,.13):
    a=x1+(-direction*.6+dx)*g
    ys,main=profile(np.linspace(a+.22*(stem-a),stem-.4*g,13),slope)
    _,right=profile(np.linspace(stem-.85*g,stem-.28*g,7),slope)
    _,left=profile(np.linspace(a+.12*(stem-a),a+.39*(stem-a),7),slope)
    # Search for thick bars, rejecting thin staff lines and the nearby notehead.
    thick=max(2,round(.32*g));kernel=np.ones(thick)/thick
    main=np.convolve(main,kernel,'same');right=np.convolve(right,kernel,'same');left=np.convolve(left,kernel,'same')
    for offset in (.82,1.05,1.22):
     j=np.arange(len(ys))-direction*round(g*offset);valid=(j>=0)&(j<len(ys));j=j.clip(0,len(ys)-1)
     dist=(ys-(y1+y2)/2)*direction
     if np.any(valid&(dist>g*2)&(dist<g*7)&(main>.89)&(right[j]>.90)&(left[j]<.30)):return True
 return False

def repair_dotted(lanes,img):
 for b in lanes:
  if not b.get('source'):continue
  ev=b['events']
  # Partition the stream by printed chord position. Independent lower voices
  # retain their own duration when only one voice carries the beam.
  groups=[]
  for e in sorted(ev,key=lambda e:e['x']):
   if not groups or e['x']-groups[-1][0]['x']>4:groups.append([])
   groups[-1].append(e)
  changed=False
  for i,(one,two) in enumerate(zip(groups,groups[1:])):
   candidates=[]
   for a in one:
    for c in two:
     if a['tuplet'] or c['tuplet'] or a['d'] not in (.5,.75,1,1.5) or c['d'] not in (.25,.5,1):continue
     if abs(a['t']+a['d']-c['t'])>.001:continue
     if a['d']==.75 and c['d']==.25:continue
     if beam_hook(img,b,a,c):candidates.append((a,c))
   if not candidates:continue
   a,c=candidates[0];t=a['t'];old_next=c['t']+c['d'];shift=t+1-old_next
   # Dotted rhythm evidence: an actual detected augmentation or a compatible
   # alternate reading at this printed position in the same measure.
   matches_dot=a['d'] in (.75,1.5) or any(v['d'] in (.75,1.5) and abs(v['x']-a['x'])<7 for alt in b.get('alternatives',{}).values() for v in alt)
   if not matches_dot:
    # Independent staff: require both onsets, both lengths and the same printed columns.
    x1=b['left']+a['x']*b['gap']/10;x2=b['left']+c['x']*b['gap']/10
    for peer in lanes:
     if peer is b or not peer.get('source'):continue
     for alt in peer.get('alternatives',{}).values():
      def near(v,x,dt,du):
       return abs(peer['left']+v['x']*peer['gap']/10-x)<b['gap'] and abs(v['t']-dt)<.001 and v['d']==du
      if any(near(v,x1,t,.75) for v in alt) and any(near(v,x2,t+.75,.25) for v in alt):matches_dot=True;break
     if matches_dot:break
   if not matches_dot:continue
   alt_groups=b.get('alternatives',{}).values()
   tuplet_conflict=any(v.get('tuplet') and min(abs(v['x']-a['x']),abs(v['x']-c['x']))<5 for alt in alt_groups for v in alt)
   corroborated=any(any(abs(v['x']-a['x'])<6 and v['d']==.75 for v in alt) and any(abs(v['x']-c['x'])<6 and v['d']==.25 for v in alt) for alt in alt_groups)
   if tuplet_conflict and not corroborated:continue
   eligibleA=[e for e in one if abs(e['t']-t)<.001 and e['d']==a['d']]
   eligibleB=[e for e in two if abs(e['t']-c['t'])<.001 and e['d']==c['d']]
   for e in eligibleA:e['d']=.75
   for e in eligibleB:e['t']=t+.75;e['d']=.25
   if abs(shift)>.001 and i+2<len(groups) and all(abs(e['t']-old_next)<.001 for e in groups[i+2]):
    for group in groups[i+2:]:
     for e in group:
      if e['t']>=old_next-.0001:e['t']+=shift
   changed=True
  if changed:b['changes'].append('연결선·짧은 보·부점 대조로 점8분·16분 리듬 교정')
