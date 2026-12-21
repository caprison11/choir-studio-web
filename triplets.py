"""Recover three-note tuplets corroborated at the same three printed columns."""
def repair_triplets(lanes):
    def column(lane,event):
        return lane['left'] + event['x'] * lane['gap'] / 10
    patterns = []
    for peer in lanes:
        for alt in peer.get('alternatives', {}).values():
            ticks = {}
            for e in alt:
                tick = round(e['t'] * 3)
                if abs(e['t'] * 3 - tick) < .001 and abs(e['d'] - 1/3) < .001:
                    ticks.setdefault(tick, []).append(column(peer,e))
            for t in ticks:
                if t%3 or t+1 not in ticks or t+2 not in ticks:
                    continue
                cols = [ticks[t+j] for j in range(3)]
                if all(max(c)-min(c)<peer['gap'] for c in cols):
                    patterns.append((t/3,[sum(c)/len(c) for c in cols]))
    for b in lanes:
        if not b.get('source'):continue
        for start,cols in patterns:
            if b.get('beats') and b.get('unit') and start+1>b['beats']*4/b['unit']+.001:continue
            groups=[[e for e in b['events'] if abs(column(b,e)-x)<b['gap']*.76] for x in cols]
            for duration in (.5,1.):
                eligible=[[e for e in group if abs(e['d']-duration)<.001] for group in groups]
                if not all(eligible):continue
                for old in set(e['t'] for e in eligible[0]):
                    if abs(old-start)>.51:continue
                    seq=[[e for e in group if abs(e['t']-(old+j*duration))<.001] for j,group in enumerate(eligible)]
                    if not all(seq):continue
                    for j,group in enumerate(seq):
                        for e in group:e.update(t=start+j/3,d=1/3,tuplet=True)
                    b['changes'].append(f'{start+1:g}박 셋잇단음표 세 위치 대조')
