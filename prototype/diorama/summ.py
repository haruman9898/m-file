import json,sys
from collections import Counter
d=json.load(open(sys.argv[1]))
f=d['fin'];print(f['win'],round(f['gameTime'],1),f['wallSec'],f['units'],f['stats'].get('moves'),f['stats'].get('shoots'),f['stats'].get('swaps'),f['errors'])
print(dict(Counter(l['ev'] for l in d['log'])))
if len(sys.argv)>2:
    for l in d['log']:
        if l['ev'] not in('cast_end',): print(l)
