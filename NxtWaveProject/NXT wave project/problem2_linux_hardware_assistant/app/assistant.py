import os
from dotenv import load_dotenv
from . import hardware
load_dotenv()
def choose(q,previous=None):
 q=q.lower()
 if any(x in q for x in ['ram','memory','swap']): return 'memory'
 if any(x in q for x in ['ssd','disk','storage','drive','nvme']): return 'storage'
 if any(x in q for x in ['gpu','graphics','graphic card','display']): return 'gpu'
 if any(x in q for x in ['cpu','processor','core','thread']): return 'cpu'
 if any(x in q for x in ['system','linux version','kernel','hostname','computer']): return 'system'
 if previous and any(x in q for x in ['and what','what about','how about','more details','maximum','max']): return previous
 return None
def collect(topic): return {'cpu':hardware.cpu,'memory':hardware.memory,'storage':hardware.storage,'gpu':hardware.gpu,'system':hardware.system}[topic]()
def facts(topic,d):
 if topic=='cpu': return f"CPU model: {d.get('model','Not reported')}; architecture: {d.get('architecture')}; logical CPUs: {d.get('logical_cpus')}; cores per socket: {d.get('cores_per_socket','Not reported')}."
 if topic=='memory': return f"Memory usage (free -h): {d.get('memory_line') or d.get('error','Not reported')}. Swap: {d.get('swap_line','Not reported')}. This command does not identify motherboard maximum RAM or free physical slots."
 if topic=='storage':
  if not d.get('available'): return 'Storage inspection unavailable: '+d.get('error','unknown error')
  return 'Block devices: '+'; '.join(f"{x.get('name')} {x.get('size')} type={x.get('type')} model={x.get('model') or 'unknown'} transport={x.get('tran') or 'unknown'} rotational={x.get('rota')}" for x in d.get('devices',[]))
 if topic=='gpu': return 'GPU information: '+('; '.join(d.get('gpus',[])) if d.get('available') else d.get('error','unavailable'))
 return 'System information: '+str(d)
def rephrase(question,text):
 if not os.getenv('OPENAI_API_KEY'): return text
 try:
  from openai import OpenAI
  r=OpenAI().chat.completions.create(model=os.getenv('OPENAI_MODEL','gpt-4o-mini'),messages=[{'role':'system','content':'Explain supplied machine inspection facts simply. Never invent hardware facts. Do not claim NVMe unless transport says nvme. State when information is missing.'},{'role':'user','content':f'Question: {question}\nVerified facts: {text}'}],temperature=.1,max_tokens=220)
  return r.choices[0].message.content.strip()
 except Exception: return text
def answer(question,previous=None):
 topic=choose(question,previous)
 if not topic: return {'answer':'I can inspect CPU, RAM usage, SSD/storage, GPU and basic Linux system details. Ask about one of these.','topic':None,'tool_data':None}
 data=collect(topic); text=facts(topic,data)
 return {'answer':rephrase(question,text),'topic':topic,'tool_data':data}
