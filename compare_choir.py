"""Align independent Audiveris readings using printed staff and bar coordinates."""
import json,zipfile
from collections import Counter
from pathlib import Path
from fractions import Fraction as F
from xml.etree import ElementTree as ET
import statistics as st
def extract(folder):
 folder=Path(folder);result=[]
 omrs=list(folder.glob('*.omr'))
 if not omrs:return []
 with zipfile.ZipFile(omrs[0]) as z:
  geom=ET.fromstring(z.read('sheet#1/sheet#1.xml'));book=ET.fromstring(z.read('book.xml'))
 units=float(geom.find('picture').get('width'))/390
 gap=float(geom.find('scale/interline').get('main'))/units
 xmlfiles=sorted(folder.glob('*.mxl'))
 for si,score in enumerate(book.findall('score')):
  if si>=len(xmlfiles):continue
  with zipfile.ZipFile(xmlfiles[si]) as z:
   path=ET.fromstring(z.read('META-INF/container.xml')).find('.//{*}rootfile').get('full-path')
   xml=ET.fromstring(z.read(path))
  parsed={}
  for part in xml.findall('part'):
   div=1;beats=unit=None;bars=[];clefs={};fifths=None
   for m in part.findall('measure'):
    notes={};rests={};cursor=last=F(0)
    for n in m:
     if n.tag=='attributes':
      div=int(n.findtext('divisions',div))
      if n.find('key/fifths') is not None:fifths=int(n.findtext('key/fifths'))
      for cl in n.findall('clef'):clefs[int(cl.get('number','1'))]=(cl.findtext('sign'),cl.findtext('line'),cl.findtext('clef-octave-change','0'))
      if n.find('time') is not None:
       try:beats=int(n.findtext('time/beats'));unit=int(n.findtext('time/beat-type'))
       except (ValueError,TypeError):beats=unit=None
     if div<=0:continue
     d=F(int(n.findtext('duration','0')),div)
     if n.tag=='backup':cursor-=d
     elif n.tag=='forward':cursor+=d
     elif n.tag=='note':
      chord=n.find('chord') is not None;t=last if chord else cursor
      if not chord:last=cursor;cursor+=d
      if n.find('rest') is not None:
       rests.setdefault(int(n.findtext('staff','1')),[]).append((float(t),float(d),n.find('rest').get('measure')=='yes' or n.findtext('type')=='whole'))
      p=n.find('pitch')
      if p is None or d<=0:continue
      alter=int(float(p.findtext('alter','0')));pitch=p.findtext('step')+('#' if alter>0 else 'b')*abs(alter)+p.findtext('octave')
      notes.setdefault(int(n.findtext('staff','1')),[]).append(dict(p=pitch,t=float(t),d=float(d),x=float(n.get('default-x','0')),chord=chord,tuplet=n.find('time-modification') is not None))
    bars.append((notes,beats,unit,dict(clefs),fifths,rests))
   parsed[part.get('id')]=bars
  offset=0
  for page in score.findall('page'):
   idx=int(page.get('sheet-page-id','1'))-1
   for sys,sysinfo in zip(geom.findall('page')[idx].findall('system'),book.findall('sheet/page')[idx].findall('system')):
    stacks=sys.findall('stack')
    for part,info in zip(sys.findall('part'),sysinfo.findall('part')):
     bars=parsed.get('P'+str(info.get('logical-id')),[])
     for ss,staff in enumerate(part.findall('staff'),1):
      lines=staff.findall('lines/line')
      if len(lines)!=5:continue
      y=st.median(float(p.get('y')) for p in lines[2].findall('point'))/units
      for j,stack in enumerate(stacks):
       if offset+j>=len(bars):continue
       notes,beats,unit,clefs,fifths,rests=bars[offset+j];l=float(stack.get('left'))/units;r=float(stack.get('right'))/units
       result.append(dict(y=y,l=l,r=r,ev=notes.get(ss,[]),beats=beats,unit=unit,gap=gap,clef=clefs.get(ss),fifths=fifths,rests=rests.get(ss,[])))
    offset+=len(stacks)
 return result
def key(e):return e['p'],round(e['t'],5),round(e['d'],5)
def sig(es):return tuple(sorted(map(key,es)))
def rhythm(es,beats,unit):
 if (beats,unit)!=(3,4) or len(es)!=9 or any(e['chord'] for e in es):return es
 a=sorted(es,key=lambda e:e['x']);spacing=(a[-1]['x']-a[0]['x'])/8
 if spacing<=0 or not any(e['tuplet'] for e in a) or any(abs(q['x']-p['x']-spacing)>.28*spacing for p,q in zip(a,a[1:])):return es
 return [dict(e,t=i/3,d=1/3) for i,e in enumerate(a)]
def match(records,y,l,r):
 candidates=[b for b in records if abs(b['y']-y)<8 and abs(b['l']-l)<max(4,.1*(r-l)) and abs(b['r']-r)<max(4,.1*(r-l))]
 return min(candidates,key=lambda b:abs(b['y']-y)+abs(b['l']-l)+abs(b['r']-r),default=None)
def evaluate(passes,y,l,r,beats=None,unit=None,context=None):
 variants={tag:m for tag,records in passes.items() if (m:=match(records,y,l,r)) is not None}
 if not variants:return dict(events=[],flags=['마디 경계 또는 보표 추적 실패'],source='',changes=[],views=0)
 base=next(iter(variants));initial=variants[base]['ev'];tally=Counter(sig(v['ev']) for v in variants.values())
 majority,votes=tally.most_common(1)[0]
 win=next((k for k,v in variants.items() if sig(v['ev'])==majority),base) if votes>=2 and votes>len(variants)/2 else base
 changes=[];flags=[]
 if context:
  expected_clef,common_key,common_meter=context
  def plausibility(item):
   k,v=item;clef=v['clef'];clef_sign=clef[0] if clef else None
   notes=v['ev'];end=max((e['t']+e['d'] for e in notes),default=0)
   # Prefer the corroborated written clef and key. A meter overrun is evidence
   # against one reading, while a short measure may legitimately contain rests.
   score=(2.6 if expected_clef and clef_sign==expected_clef else 0)+(1.2 if common_key is not None and v['fifths']==common_key else 0)
   score+=.45*tally[sig(notes)]
   if common_meter and end:
    span=common_meter[0]*4/common_meter[1]
    if abs(end-span)<.001:score+=.5
    if end>span+.001:score-=min(1,end-span)*.8
   return score
  best=max(variants.items(),key=plausibility)[0]
  if plausibility((best,variants[best]))>plausibility((win,variants[win]))+.75:
   win=best;changes.append('음자리표·조표·박자 교차검사')
 selected=variants[win]; es=selected['ev']
 if not changes and sig(es)!=sig(initial):changes.append('복수 판독 우세값 적용')
 meter=(beats,unit) if beats and unit else (selected['beats'],selected['unit'])
 # Resolve a dotted-quarter overrun only when another raster actually sees the
 # dotted eighth and a second same-pitch sixteenth at distinct printed positions.
 duration=meter[0]*4/meter[1] if all(meter) else 0
 for variant in variants.values():
  other=variant['ev'];before=Counter(sig(es));after=Counter(sig(other))
  lost=list((before-after).elements());added=sorted((after-before).elements(),key=lambda z:z[1])
  if len(lost)==1 and len(added)==2:
   p,t,d=lost[0]
   if duration and t+d>duration+.001 and abs(t+1-duration)<.001 and d==1.5 and added==[(p,t,.75),(p,t+.75,.25)]:
    es=other;selected=variant;changes.append('점8분·16분 분리 복원');break
 # Complete an otherwise silent tail only with an actual second reading, a
 # metrically complete stream and no conflict in any already-read event.
 if es and duration:
  end=max(e['t']+e['d'] for e in es)
  if end<duration-.001 and not any(t+d>end+.001 for t,d,_ in selected.get('rests',[])):
   completions={}
   for v in variants.values():
    alt=v['ev'];extra=Counter(sig(alt))-Counter(sig(es))
    if not extra or (Counter(sig(es))-Counter(sig(alt))):continue
    tail=sorted(extra.elements(),key=lambda z:z[1]);cursor=end
    for _,t,d in tail:
     if abs(t-cursor)>.001:break
     cursor+=d
    else:
     if abs(cursor-duration)<.001:completions[sig(alt)]=v
   if len(completions)==1:
    selected=next(iter(completions.values()));es=selected['ev'];changes.append('별도 판독에서 마디 뒷음 복원')
 es2=rhythm(es,*meter)
 if sig(es2)!=sig(es):changes.append('셋잇단음표 리듬 복원')
 # Accept subsets only where independent complete readings corroborate each replacement.
 if len(tally)>1:flags.append('판독본 불일치')
 if len(variants)<2:flags.append('단일 판독')
 if not all(meter):flags.append('박자표 확인 필요')
 if not es2:flags.append('음 없음·쉼표 확인')
 if all(meter) and any(e['t']+e['d']>meter[0]*4/meter[1]+.001 for e in es2):flags.append('마디 박자 초과')
 return dict(events=es2,raw=initial,flags=flags,source=next((k for k,v in variants.items() if v is selected),win),changes=changes,views=len(variants),alternatives={k:v['ev'] for k,v in variants.items()},beats=meter[0],unit=meter[1],clef=selected['clef'],gap=selected['gap'],left=selected['l'],sy=selected['y'],rests=selected.get('rests',[]))

def staff_context(passes,centers,index):
 key_votes=Counter();clef_votes=Counter();meter_votes=Counter()
 for records in passes.values():
  cluster=[b for b in records if min(abs(b['y']-y) for y in centers)<8]
  if not cluster:continue
  keys=Counter(b['fifths'] for b in cluster if b.get('fifths') is not None)
  meters=Counter((b['beats'],b['unit']) for b in cluster if b['beats'] and b['unit'])
  clefs=Counter(b['clef'][0] for b in cluster if abs(b['y']-centers[index])<8 and b['clef'])
  for votes,pool in [(key_votes,keys),(clef_votes,clefs),(meter_votes,meters)]:
   if pool:votes[pool.most_common(1)[0][0]]+=1
 def reliable(votes):
  if not votes:return None
  value,n=votes.most_common(1)[0];return value if n>=2 and n>sum(votes.values())/2 else None
 return reliable(clef_votes),reliable(key_votes),reliable(meter_votes)
