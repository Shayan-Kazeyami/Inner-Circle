import copy,json,struct,hashlib,sys
from pathlib import Path
def load(file):
 b=Path(file).read_bytes();n=struct.unpack_from('<I',b,12)[0];j=json.loads(b[20:20+n]);body=b[28+n:]
 return j,[body[o.get('byteOffset',0):o.get('byteOffset',0)+o['byteLength']] for o in j['bufferViews']]
D,db=load(sys.argv[1])
def convert(source,output):
 J,parts=load(source); orig=len(parts)
 M={k:{} for k in ['bufferViews','accessors','meshes']}
 def setx(k,i,o):
  m=M[k]
  if i not in m:m[i]=len(J[k]);J[k].append(o)
  return m[i]
 def view(i):
  if i not in M['bufferViews']:
   v=copy.deepcopy(D['bufferViews'][i]);v['byteOffset']=0;setx('bufferViews',i,v);parts.append(db[i])
  return M['bufferViews'][i]
 def acc(i):
  o=copy.deepcopy(D['accessors'][i])
  assert 'sparse' not in o
  if 'bufferView'in o:o['bufferView']=view(o['bufferView'])
  return setx('accessors',i,o)
 def findmat(i):
  name=D['materials'][i]['name']
  js=[k for k,x in enumerate(J['materials']) if x['name']==name]
  assert len(js)==1,(name,js)
  return js[0]
 def mesh(i):
  o=copy.deepcopy(D['meshes'][i])
  for p in o['primitives']:
   p['attributes']={k:acc(v) for k,v in p['attributes'].items()}
   p['indices']=acc(p['indices']);p['material']=findmat(p['material'])
   ext=p['extensions']['KHR_draco_mesh_compression'];ext['bufferView']=view(ext['bufferView'])
  return setx('meshes',i,o)
 replacements={}
 for dn in D['nodes']:
  if 'mesh'not in dn:continue
  jj=[k for k,x in enumerate(J['nodes']) if x.get('name')==dn['name']]
  assert len(jj)==1,(dn['name'],jj)
  node=J['nodes'][jj[0]]
  for k,v in [('translation',[0,0,0]),('rotation',[0,0,0,1]),('scale',[1,1,1])]:
   a,b=node.get(k,v),dn.get(k,v)
   assert max(abs(x-y) for x,y in zip(a,b))<.0002,(node['name'],k,a,b)
  o=sum(J['accessors'][p['indices']]['count'] for p in J['meshes'][node['mesh']]['primitives'])
  r=sum(D['accessors'][p['indices']]['count'] for p in D['meshes'][dn['mesh']]['primitives'])
  delta=(o-r)//3
  if 'utility stand' in node['name']:assert delta==108, (o,r)
  else:assert delta==0, (node['name'],o,r)
  node['mesh']=mesh(dn['mesh']);replacements[node['name']]=delta
 assert len(replacements)==3,replacements
 # Correctly transformed copies use the same plywood back mesh under seven grouped cells.
 roots={i for sc in J['scenes'] for i in sc['nodes']}
 group=[n for n in J['nodes'] if (n.get('name') or '').startswith('Plywood backrests | 5m cell')]
 assert len(group)==7,len(group)
 real=[i for x in group for i in x.get('children',[])]
 inst=[(n,n['extensions']['EXT_mesh_gpu_instancing']['attributes']) for n in group if 'EXT_mesh_gpu_instancing' in n.get('extensions',{})]
 assert len(real)+sum(J['accessors'][a['TRANSLATION']]['count'] for n,a in inst)==43,(len(real),len(inst))
 mon={J['nodes'][i].get('mesh') for i in real}|{n['mesh'] for n,a in inst}
 def unit(n):return 'matrix' not in n and n.get('translation',[0,0,0])==[0,0,0] and n.get('rotation',[0,0,0,1])==[0,0,0,1] and n.get('scale',[1,1,1])==[1,1,1]
 def name(i):return J['nodes'][i].get('name','')
 drop={i for i in roots if name(i).startswith('V14 | Packed | Plywood back | ') and J['nodes'][i].get('mesh') in mon and unit(J['nodes'][i])}
 assert len(drop) in (0,43),len(drop)
 assert all(not J['nodes'][i].get('children') for i in drop)
 assert len([i for i in roots-drop if name(i).startswith('V14 | Packed | Plywood back | ')])==4
 order=[i for i,n in enumerate(J['nodes']) if i not in drop];mp={i:k for k,i in enumerate(order)}
 J['nodes']=[J['nodes'][i] for i in order]
 for o in J['nodes']+J['scenes']:
  for k in ('children','nodes'):
   if k in o:o[k]=[mp[i] for i in o[k] if i not in drop]
 for o in J.get('skins',[]):
  o['joints']=[mp[i] for i in o['joints']]
  if 'skeleton' in o:o['skeleton']=mp[o['skeleton']]
 for a in J.get('animations',[]):
  for c in a['channels']:
   if 'node' in c['target']:c['target']['node']=mp[c['target']['node']]
 out=bytearray()
 for v,p in zip(J['bufferViews'],parts):
  out+=bytes((-len(out))%4);v['byteOffset']=len(out);v['byteLength']=len(p);out+=p
 J['buffers'][0]['byteLength']=len(out);out+=bytes((-len(out))%4)
 js=json.dumps(J,ensure_ascii=False,separators=(',',':')).encode();js+=b' '*((-len(js))%4)
 b=struct.pack('<4sIIII',b'glTF',2,28+len(js)+len(out),len(js),0x4e4f534a)+js+struct.pack('<II',len(out),0x004e4942)+out
 Path(output).write_bytes(b);print(output,len(b),hashlib.sha256(b).hexdigest(),len(parts)-orig,'chairs removed',len(drop),replacements)
 if 'Optimized' in output:assert len(b)<10000000
convert(sys.argv[2],sys.argv[3])
