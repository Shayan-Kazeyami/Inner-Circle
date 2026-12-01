import copy,io,json,struct,hashlib,sys
from pathlib import Path
def load(file):
 b=Path(file).read_bytes();n=struct.unpack_from('<I',b,12)[0];j=json.loads(b[20:20+n]);body=b[28+n:];v=j['bufferViews']
 return j,[body[o.get('byteOffset',0):o.get('byteOffset',0)+o['byteLength']] for o in v]
D,db=load(str(Path(__file__).with_name('r20-surface-donor.glb')))
print('donor',[(n.get('name'),n.get('mesh')) for n in D['nodes']],D.get('extensionsUsed'))
def convert(input,output):
 J,parts=load(input); before=copy.deepcopy(J);origlen=len(parts)
 mapping={k:{} for k in ['meshes','materials','textures','images','bufferViews','accessors','samplers']}
 def setx(k,i,o):
  m=mapping[k]
  if i not in m:m[i]=len(J.setdefault(k,[]));J[k].append(o)
  return m[i]
 def view(i):
  if i not in mapping['bufferViews']:
   v=copy.deepcopy(D['bufferViews'][i]);v['byteOffset']=0
   setx('bufferViews',i,v);parts.append(db[i])
  return mapping['bufferViews'][i]
 def acc(i):
  o=copy.deepcopy(D['accessors'][i])
  if 'bufferView'in o:o['bufferView']=view(o['bufferView'])
  assert 'sparse' not in o
  return setx('accessors',i,o)
 def im(i):
  o=copy.deepcopy(D['images'][i]);old=o['bufferView'];new=view(old);o['bufferView']=new
  assert o["mimeType"] in {"image/jpeg","image/png"}
  return setx('images',i,o)
 def tx(i):
  o=copy.deepcopy(D['textures'][i])
  if 'source' not in o:o['source']=next(iter(o.pop('extensions').values()))['source']
  o['source']=im(o['source'])
  if 'sampler'in o:o['sampler']=setx('samplers',o['sampler'],copy.deepcopy(D['samplers'][o['sampler']]))
  return setx('textures',i,o)
 def ma(i):
  o=copy.deepcopy(D['materials'][i])
  if o.get('name','').startswith('Bar and canopy | baked'):
   return next(k for k,x in enumerate(J['materials']) if x['name']==o['name'])
  assert any(x in o['name'] for x in ['Canopy upper charcoal','localized cue']),o['name']
  def visit(d):
   if isinstance(d,dict):
    for k,v in d.items():
     if k.lower().endswith('texture') and isinstance(v,dict) and 'index'in v:v['index']=tx(v['index'])
     else:visit(v)
   elif isinstance(d,list):
    for v in d:visit(v)
  visit(o);return setx('materials',i,o)
 def mesh(i):
  o=copy.deepcopy(D['meshes'][i])
  for p in o['primitives']:
   p['attributes']={k:acc(v) for k,v in p['attributes'].items()}
   p['indices']=acc(p['indices']);p['material']=ma(p['material'])
   ext=p['extensions']['KHR_draco_mesh_compression'];ext['bufferView']=view(ext['bufferView'])
  return setx('meshes',i,o)
 for dn in D['nodes']:
  if 'mesh'not in dn:continue
  jj=next(k for k,x in enumerate(J['nodes']) if x.get('name')==dn['name'])
  node=J['nodes'][jj]
  for k,v in [('translation',[0,0,0]),('rotation',[0,0,0,1]),('scale',[1,1,1])]:
   a,b=node.get(k,v),dn.get(k,v)
   assert max(abs(av-bv) for av,bv in zip(a,b))<.0002,(node['name'],k,a,b)
  omi=node['mesh']; original=sum(J['accessors'][p['indices']]['count'] for p in J['meshes'][omi]['primitives'])
  revised=sum(D['accessors'][p['indices']]['count'] for p in D['meshes'][dn['mesh']]['primitives'])
  assert original==revised,(node['name'],original,revised)
  node['mesh']=mesh(dn['mesh'])
 assert len(mapping['meshes'])==2
 found={x for o in J['materials'] for x in o.get('extensions',{})};J['extensionsUsed']=sorted(set(J.get('extensionsUsed',[]))|found)
 out=bytearray()
 for v,p in zip(J['bufferViews'],parts):
  out+=bytes((-len(out))%4);v['byteOffset']=len(out);v['byteLength']=len(p);out+=p
 J['buffers'][0]['byteLength']=len(out);out+=bytes((-len(out))%4)
 js=json.dumps(J,ensure_ascii=False,separators=(',',':')).encode();js+=b' '*((-len(js))%4)
 b=struct.pack('<4sIIII',b'glTF',2,28+len(js)+len(out),len(js),0x4e4f534a)+js+struct.pack('<II',len(out),0x004e4942)+out
 Path(output).write_bytes(b);print(output,len(b),hashlib.sha256(b).hexdigest(),len(parts)-origlen)
 assert J.get('extensionsRequired')==before.get('extensionsRequired')
 if 'Optimized' in output:assert len(b)<10000000
convert(sys.argv[1],sys.argv[2])
