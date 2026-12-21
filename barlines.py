import numpy as np
from scipy.ndimage import maximum_filter1d
from scipy.signal import find_peaks
def boundaries(original,flat,s):
 a=np.asarray(original.convert('L'));f=np.asarray(flat.convert('L'));k=a.shape[1]/390;c=s['ys']
 def band(arr,t,b,slack):
  raw=(arr[max(0,round(t*k)):min(arr.shape[0],round(b*k))]<174).mean(axis=0)
  return maximum_filter1d(raw,max(1,round(slack*k)))
 # A piano barline crosses the gap between staves; ordinary stems rarely do.
 def profile(arr):
  cross=band(arr,c[2]+2,c[3]-2,1.0)
  mid=band(arr,c[2]+6,c[3]-6,1.0)
  others=[band(arr,y-5.5,y+5.5,3.4) for y in c]
  return cross*.45+mid*.23+np.sort(others,axis=0)[1:].mean(axis=0)*.32
 score=np.maximum(profile(a),profile(f))
 peaks=find_peaks(score,height=.86,distance=round(7*k))[0]
 # A broken opening barline is recoverable when the four staff lines begin
 # together at the left and a separate five-line detector found that edge.
 candidates=list(peaks)
 if candidates and s['xs'] and candidates[0]/k-s['xs'][0]>12:
  x=s['xs'][0];same=0
  for y in c:
   bandimg=f[max(0,round((y-7)*k)):min(f.shape[0],round((y+7)*k))]
   left=max(0,round((x-9)*k));right=round((x+9)*k)
   after=(bandimg[:,round((x+3)*k):right]<170).sum(axis=0).mean()
   before=(bandimg[:,left:round((x-3)*k)]<170).sum(axis=0).mean()
   if after>before+1:same+=1
  if same>=3 or score[max(0,round((x-2)*k)):round((x+2)*k)].max()>.69:candidates.insert(0,round(x*k))
 peaks=candidates
 return [(round(x/k,2),round(float(score[x]),3)) for x in peaks]
if __name__=='__main__':
 from grid import detect_grid
 from benchall import edges
 from PIL import Image
 for i in range(1,8):
  a=Image.open(f'/tmp/score7/p{i}a.png');f=Image.open(f'/tmp/score7/p{i}c.png')
  for s,gt in zip(detect_grid(f),edges[i-1]):
   ps=boundaries(a,f,s);print(i,'missing',[x for x in gt if all(abs(p-x)>4 for p,_ in ps)],'extra',[(p,z) for p,z in ps if all(abs(p-x)>4 for x in gt)])
