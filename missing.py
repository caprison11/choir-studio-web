"""Recover omitted half-note onsets from independent readings and scan evidence."""
from hollow import hollow_strength

def repair_missing(lanes,img):
    for b in lanes:
        if not b.get('source'):continue
        notes=b['events'];alts=list(b.get('alternatives',{}).values())
        for alt in alts:
            first=[e for e in alt if e['t']==0 and e['d']==2]
            if not first:continue
            if not notes:
                # An empty selection may encode a genuine rest. Require a scanned
                # hollow head before accepting a competing opening chord.
                if b.get('rests'):continue
                present=[dict(e) for e in first if hollow_strength(img,b,e)>=.77]
                if present:
                    notes.extend(present);b['changes'].append('빈 보표 첫 화음의 흰 음표 복원');break
            tail=[e for e in alt if e['t']>=2]
            if not tail or len(tail)!=len(notes):continue
            def signature(events,shift):
                return sorted((e['p'],round(e['t']-shift,4),e['d']) for e in events)
            if signature(tail,2)!=signature(notes,0):continue
            # Require another reading that agrees on both the leading duration
            # and the rhythm of the suffix, even if it disagrees on the clef.
            timing=lambda events:sorted(set((round(e['t'],4),e['d']) for e in events))
            if sum(timing(v)==timing(alt) for v in alts)<2:continue
            offset=min(e['x'] for e in notes)-min(e['x'] for e in tail)
            present=[]
            for e in first:
                if abs(e['x']-min(v['x'] for v in first))>4:continue
                candidate=dict(e,x=e['x']+offset)
                if hollow_strength(img,b,candidate)>=.72:present.append(candidate)
            if present:
                for e in notes:e['t']+=2
                notes[:0]=present;b['changes'].append('첫 2분음표와 뒤 음들의 시작 박 복원');break
        # Recover a missing chord member only if multiple separate readings
        # also support the existing member at the longer duration.
        for anchor in list(notes):
            if anchor['d']!=1:continue
            votes={}
            for alt in alts:
                group=[v for v in alt if v['t']==anchor['t'] and v['d']==2 and abs(v['x']-anchor['x'])<7]
                if not any(v['p']==anchor['p'] for v in group):continue
                for p in {v['p'] for v in group}:votes.setdefault(p,[]).append(next(v for v in group if v['p']==p))
            for p,group in votes.items():
                if len(group)<3 or any(e['p']==p and e['t']==anchor['t'] for e in notes):continue
                if any(anchor['t']<e['t']<anchor['t']+2 for e in notes):continue
                if min(hollow_strength(img,b,e) for e in (anchor,group[0]))<.72:continue
                notes.append(dict(group[0]));anchor['d']=2;b['changes'].append('복수 판독과 흰 음표 대조로 누락 화음음 복원')
