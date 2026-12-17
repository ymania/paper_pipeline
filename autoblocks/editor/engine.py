from pathlib import Path
import ast,json,math,struct,sys
base=Path(__file__).resolve().parent.parent
sys.path.insert(0,str(base))
from blocks import blocks
defaults=json.loads((base/'models.json').read_text('utf-8-sig'))
def num(n):
 if isinstance(n,ast.Constant) and type(n.value) in (int,float):v=n.value
 elif isinstance(n,ast.UnaryOp) and isinstance(n.op,ast.USub):v=-num(n.operand)
 elif isinstance(n,ast.BinOp):
  a,b=num(n.left),num(n.right)
  v={ast.Add:lambda:a+b,ast.Sub:lambda:a-b,ast.Mult:lambda:a*b,ast.Div:lambda:a/b}[type(n.op)]()
 else:raise ValueError('numbers and + - * / only')
 if not math.isfinite(v) or abs(v)>1000:raise ValueError('numeric range')
 return v
def generate(code):
 if len(code)>4096:raise ValueError('code too long')
 call=ast.parse(code.strip(),mode='eval').body
 if not isinstance(call,ast.Call) or not isinstance(call.func,ast.Name) or call.args:raise ValueError('use Block(name=value)')
 key=next((k for k,f in blocks.items() if f.__name__==call.func.id),None)
 if not key:raise ValueError('unknown block')
 kw=dict(defaults[key],A=0,B=0,C=0,x=0,y=0,z=0);seen=set()
 for a in call.keywords:
  if a.arg not in kw or a.arg in seen:raise ValueError('unknown or duplicate: '+str(a.arg))
  seen.add(a.arg);kw[a.arg]=num(a.value)
 offset=[kw.pop(k) for k in 'xyz']
 for k,v in kw.items():
  if k in ('A','B','C'):ok=-.5<=v<=1
  elif k in ('floors','bays'):ok=type(v)==int and 1<=v<=30
  else:ok=.05<=v<=100
  if not ok:raise ValueError('out of range: '+k)
 if 'plinth' in kw and not .17<kw['plinth']<kw['height']*.8:raise ValueError('plinth must be >0.17 and <80% height')
 if key=='sculpture2' and kw['height']<=.54:raise ValueError('height must exceed 0.54')
 m=blocks[key](**kw)
 v=[tuple(x+d for x,d in zip(pt,offset)) for pt in m.v]
 for i,j,k in m.f:
  a,b,c=v[i],v[j],v[k];u=[x-y for x,y in zip(b,a)];w=[x-y for x,y in zip(c,a)]
  if sum((u[t]*w[t-1]-u[t-1]*w[t])**2 for t in range(3))<1e-14:raise ValueError('degenerate face')
 return struct.pack('<ii',len(v),len(m.f))+b''.join(struct.pack('<3d',*p) for p in v)+b''.join(struct.pack('<3i',*f) for f in m.f)
if __name__=='__main__':
 try:Path(sys.argv[2]).write_bytes(generate(Path(sys.argv[1]).read_text('utf-8-sig')))
 except Exception as e:print(str(e)[:300],file=sys.stderr);sys.exit(1)
