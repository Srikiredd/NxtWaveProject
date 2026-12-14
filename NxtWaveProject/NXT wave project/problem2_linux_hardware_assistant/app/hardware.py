import os, platform, re, shutil, subprocess, json
# Only these fixed commands may execute. No user text is passed to subprocess.
COMMANDS={'cpu':['lscpu'],'memory':['free','-h'],'storage':['lsblk','-J','-o','NAME,SIZE,TYPE,MODEL,ROTA,TRAN'],'pci':['lspci']}
def run_tool(name):
 if name not in COMMANDS: return {'available':False,'error':'Tool is not allow-listed'}
 cmd=COMMANDS[name]
 if not shutil.which(cmd[0]): return {'available':False,'error':cmd[0]+' is not installed'}
 try:
  r=subprocess.run(cmd,capture_output=True,text=True,timeout=8,check=False,shell=False)
  if r.returncode: return {'available':False,'error':r.stderr.strip() or 'Command failed'}
  return {'available':True,'output':r.stdout.strip()}
 except subprocess.TimeoutExpired: return {'available':False,'error':'Inspection timed out'}
def cpu():
 r=run_tool('cpu')
 if not r['available']: return {'available':True,'model':platform.processor() or 'Not reported','architecture':platform.machine(),'logical_cpus':os.cpu_count(),'note':r['error']}
 f={}
 for line in r['output'].splitlines():
  if ':' in line: k,v=line.split(':',1); f[k.strip()]=v.strip()
 return {'available':True,'model':f.get('Model name','Not reported'),'architecture':f.get('Architecture'),'logical_cpus':f.get('CPU(s)'),'cores_per_socket':f.get('Core(s) per socket'),'threads_per_core':f.get('Thread(s) per core'),'raw':r['output']}
def memory():
 r=run_tool('memory')
 if not r['available']: return r
 lines=r['output'].splitlines()
 return {'available':True,'memory_line':next((x for x in lines if x.lower().startswith('mem:')),None),'swap_line':next((x for x in lines if x.lower().startswith('swap:')),None),'raw':r['output']}
def storage():
 r=run_tool('storage')
 if not r['available']: return r
 try:
  data=json.loads(r['output']); out=[]
  def walk(nodes):
   for n in nodes:
    out.append({k:n.get(k) for k in ['name','size','type','model','rota','tran']}); walk(n.get('children',[]))
  walk(data.get('blockdevices',[])); return {'available':True,'devices':out}
 except Exception: return {'available':True,'raw':r['output']}
def gpu():
 r=run_tool('pci')
 if not r['available']: return r
 lines=[x for x in r['output'].splitlines() if re.search(r'vga|3d controller|display controller',x,re.I)]
 return {'available':True,'gpus':lines or ['No display-controller entry found']}
def system(): return {'hostname':platform.node(),'platform':platform.platform(),'kernel':platform.release(),'architecture':platform.machine(),'python':platform.python_version()}
