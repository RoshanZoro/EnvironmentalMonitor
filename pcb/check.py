import json,collections
d=json.load(open('drc.json',encoding='utf-8'))
c=collections.Counter((v['severity'],v['type']) for v in d['violations'])
print('unconnected',len(d['unconnected_items']),dict(c))
for v in d['violations']+d['unconnected_items']:
    if v['type']!='lib_footprint_issues':
        print(v['type'],'|',[(i['description'],round(i['pos']['x']-60,2),round(i['pos']['y']-60,2)) for i in v['items']])
