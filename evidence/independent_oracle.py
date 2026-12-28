import json,random,subprocess,sys,pathlib,tempfile,collections,copy
script=pathlib.Path(sys.argv[1]).resolve(); rng=random.Random(330091)
names={0:'PASS',1:'FAIL',2:'REVIEW',3:'INVALID'}
rank={'PASS':0,'REVIEW':1,'FAIL':2}
table={(True,True):'passed',(True,False):'failed',(True,None):'unknown',(False,True):'inactive',(False,False):'inactive',(False,None):'inactive',(None,True):'unknown',(None,False):'unknown',(None,None):'unknown'}
def oracle(p):
 pairs=[(x['antecedent'],x['consequent']) for x in p['samples']]
 c=collections.Counter(table[x] for x in pairs)
 n=sum(a is True for a,b in pairs)
 vac='zero_samples' if not pairs else 'nonvacuous' if n else 'indeterminate' if any(a is None for a,b in pairs) else 'vacuous'
 d={'samples':len(pairs),'opportunities':n,'passed':c['passed'],'failed':c['failed'],'unknown':c['unknown'],'inactive':c['inactive'],'vacuity':vac}
 claims=p.get('claims',{})
 fail=bool(c['failed'] or any(d[k]!=v for k,v in claims.items()) or (p['require_nonvacuous'] and vac in ('zero_samples','vacuous')))
 review=bool(c['unknown'] or set(d)-set(claims) or not pairs or (p['require_nonvacuous'] and vac=='indeterminate'))
 return d,'FAIL' if fail else 'REVIEW' if review else 'PASS'
rows=[]
with tempfile.TemporaryDirectory() as td:
 f=pathlib.Path(td)/'input.json'
 for i in range(40):
  props=[]
  for j in range(1+i%4):
   mode=(i+j)%6
   if mode==0:pairs=[]
   elif mode==1:pairs=[(False,rng.choice([None,True,False])) for _ in range(rng.randint(1,8))]
   elif mode==2:pairs=[(None,True),(False,False)]
   elif mode==3:pairs=[(True,True),(False,None)]*rng.randint(1,4)
   else:pairs=[(rng.choice([None,True,False]),rng.choice([None,True,False])) for _ in range(rng.randint(1,12))]
   p={'id':f'p{i}-{j}','require_nonvacuous':bool((i+j)%2),'samples':[{'antecedent':a,'consequent':b} for a,b in pairs]}
   p['claims']=oracle(p)[0];props.append(p)
  for mode in ('correct','missing','contradiction','toggle','malformed','duplicate'):
   doc={'schema_version':1,'properties':copy.deepcopy(props)}
   p=doc['properties'][0]
   if mode=='missing':p['claims'].pop('opportunities')
   elif mode=='contradiction':p['claims']['passed']+=1
   elif mode=='toggle':p['require_nonvacuous']=not p['require_nonvacuous']
   elif mode=='malformed':p['claims']['samples']=True
   elif mode=='duplicate':doc['properties'].append(p)
   expected=3 if mode in ('malformed','duplicate') else {'PASS':0,'FAIL':1,'REVIEW':2}[max((oracle(x)[1] for x in doc['properties']),key=rank.get)]
   f.write_text(json.dumps(doc))
   r=subprocess.run([sys.executable,str(script),str(f)],capture_output=True)
   s=subprocess.run([sys.executable,str(script),str(f)],capture_output=True)
   assert r.returncode==s.returncode==expected and r.stdout==s.stdout,(i,mode,r.returncode,r.stdout,r.stderr)
   report=json.loads(r.stdout);assert report['status']==names[expected]
   if expected!=3:
    for p,q in zip(doc['properties'],report['properties']):
     d,outcome=oracle(p);assert q['counts']==d and q['status']==outcome and q['id']==p['id']
     assert set(q['missing_claims'])==set(d)-set(p['claims'])
     assert {x['field'] for x in q['contradictions']}=={k for k,v in p['claims'].items() if d[k]!=v}
   rows.append({'case':i,'mode':mode,'expected':expected,'report':report})
print(json.dumps(rows,sort_keys=True,separators=(',',':')))
