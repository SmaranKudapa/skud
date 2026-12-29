"""Asks the practice account and its price feed, places nothing."""
import json, subprocess, sys
from skud import lives as L
b=L.Broker(); c=b.get('clock'); a=b.get('account'); print('REHEARSE clock',c['is_open'],c['next_open'],'account',a['status'],round(float(a['equity'])),'positions',len(b.get('positions')),'open orders',len(b.get('orders',status='open')))
print('REHEARSE trade blocked',a.get('trading_blocked'),a.get('account_blocked'))
s,rows,picks,shown,top=L.research(); p=L.plan(s,rows,picks,shown,top,c['next_open'][:10],2); names={n for w in p.values() for n in w}|{'SPY','VSCO','MMC','BRK.A','AES'}
got=b.last(names); print('REHEARSE prices',len(got),'of',len(names),'missing',sorted(names-set(got))); print('REHEARSE plan',{k:(len(v),round(sum(v.values()),2)) for k,v in p.items()})
