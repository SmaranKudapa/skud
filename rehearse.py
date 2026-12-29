"""Takes the newest day away and lets Skud do it again, then compares with what it really wrote. Saves nothing."""
import json, subprocess, sys, time, datetime
P='data/paper.jsonl'; real=[json.loads(x) for x in open(P)]; last=max(r['day'] for r in real)
s=json.load(open('data/state.json')); k=list(s['twins'])[:50]
for i in k: s['twins'].pop(i)
json.dump(s,open('data/state.json','w'))
open(P,'w').write('\n'.join(json.dumps(r,sort_keys=True,separators=(',',':')) for r in real if r['day']<last)+'\n')
for who in ('trader','trader','coach'):
    t=time.time(); r=subprocess.run(['/usr/bin/time','-f','%M',sys.executable,'-m','skud.run',who],capture_output=True,text=True)
    print('REHEARSE',who,round(time.time()-t),'s',r.stdout.strip().splitlines()[-1:],'peak MB',int(r.stderr.strip().splitlines()[-1])//1000 if r.returncode==0 else r.stderr[-1500:],flush=True)
new=[json.loads(x) for x in open(P)]; A={(r['id'],r['day']):r for r in real}; B={(r['id'],r['day']):r for r in new}
print('REHEARSE same keys',A.keys()==B.keys(),len(A),len(B))
bad=[k for k in A.keys()&B.keys() if any(A[k].get(f)!=B[k].get(f) for f in ('w','b','s')) or abs(A[k]['r']-B[k]['r'])>2e-6]
print('REHEARSE different',len(bad),[(A[k],B[k]) for k in bad[:2]])
from skud import tick
d=json.load(open('site/data.json')); d['strategies']+=json.load(open('site/crowd.json'))['rows']
for w in ('2026-12-28T15:10:00+00:00','2026-12-28T20:40:00+00:00'):
    t=time.time(); g=tick.moves(d,when=datetime.datetime.fromisoformat(w)); names={n for x in d['strategies'] if x.get('state') for n in x['held']}
    print('REHEARSE live',w,len(g['moves']),'of',len(names),'missing',sorted(names-set(g['moves']))[:20],'SPY',g['moves']['SPY'],round(time.time()-t,1),'s')
    want={n for x in d['strategies'] if x.get('state') for n in x['next']}; e={'strategies':[{'state':'live','held':dict.fromkeys(want,1)}]}
    g=tick.moves(e,when=datetime.datetime.fromisoformat(w)); print('REHEARSE tomorrow',len(g['moves']),'of',len(want),'missing',sorted(want-set(g['moves']))[:20])
