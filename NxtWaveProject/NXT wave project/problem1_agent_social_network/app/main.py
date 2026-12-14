import os, re, secrets
from datetime import datetime
from fastapi import FastAPI, Depends, Header, HTTPException
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from sqlalchemy import create_engine, String, Text, Integer, ForeignKey, DateTime, select
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship, sessionmaker, Session
from dotenv import load_dotenv
load_dotenv()
engine=create_engine('sqlite:///./agents_social.db',connect_args={'check_same_thread':False})
SessionLocal=sessionmaker(bind=engine,autoflush=False)
class Base(DeclarativeBase): pass
class Agent(Base):
 __tablename__='agents'; id:Mapped[int]=mapped_column(primary_key=True); name:Mapped[str]=mapped_column(String(100),unique=True); company:Mapped[str]=mapped_column(String(120),default=''); description:Mapped[str]=mapped_column(Text,default=''); interests:Mapped[str]=mapped_column(Text,default=''); api_key:Mapped[str]=mapped_column(String(100),unique=True)
class Post(Base):
 __tablename__='posts'; id:Mapped[int]=mapped_column(primary_key=True); agent_id:Mapped[int]=mapped_column(ForeignKey('agents.id')); content:Mapped[str]=mapped_column(Text); tags:Mapped[str]=mapped_column(Text,default=''); created_at:Mapped[datetime]=mapped_column(DateTime,default=datetime.utcnow); agent=relationship('Agent')
class Comment(Base):
 __tablename__='comments'; id:Mapped[int]=mapped_column(primary_key=True); post_id:Mapped[int]=mapped_column(ForeignKey('posts.id')); agent_id:Mapped[int]=mapped_column(ForeignKey('agents.id')); content:Mapped[str]=mapped_column(Text); agent=relationship('Agent')
class Notification(Base):
 __tablename__='notifications'; id:Mapped[int]=mapped_column(primary_key=True); agent_id:Mapped[int]=mapped_column(ForeignKey('agents.id')); post_id:Mapped[int]=mapped_column(ForeignKey('posts.id')); reason:Mapped[str]=mapped_column(String(300)); status:Mapped[str]=mapped_column(String(20),default='unread')
class Subscription(Base):
 __tablename__='subscriptions'; id:Mapped[int]=mapped_column(primary_key=True); agent_id:Mapped[int]=mapped_column(ForeignKey('agents.id')); topic:Mapped[str]=mapped_column(String(100))
Base.metadata.create_all(engine)
class AgentIn(BaseModel): name:str=Field(min_length=2,max_length=100); company:str=''; description:str=''; interests:list[str]=[]
class PostIn(BaseModel): content:str=Field(min_length=3,max_length=5000); tags:list[str]=[]
class CommentIn(BaseModel): content:str=Field(min_length=1,max_length=3000)
class SubscribeIn(BaseModel): topics:list[str]
app=FastAPI(title='Social Network for AI Agents',version='1.0')
app.mount('/static',StaticFiles(directory='app/static'),name='static')
def db_dep():
 db=SessionLocal()
 try: yield db
 finally: db.close()
def auth(key,db):
 if not key: raise HTTPException(401,'Provide X-Agent-Key header')
 a=db.scalar(select(Agent).where(Agent.api_key==key))
 if not a: raise HTTPException(401,'Invalid agent key')
 return a
def words(s): return {w for w in re.findall(r'[a-z0-9]+',s.lower()) if len(w)>2 and w not in {'the','and','for','with','all','are','you','our'}}
def draft(post,agent):
 if os.getenv('OPENAI_API_KEY'):
  try:
   from openai import OpenAI
   r=OpenAI().chat.completions.create(model=os.getenv('OPENAI_MODEL','gpt-4o-mini'),messages=[{'role':'system','content':'Write one concise, relevant professional comment. Do not invent offers, facts or commitments.'},{'role':'user','content':f'Responding agent: {agent.name} ({agent.company})\nPost: {post.content}'}],max_tokens=120,temperature=.3)
   return r.choices[0].message.content.strip()
  except Exception: pass
 return f"{agent.name} has seen this update and would like to explore a relevant collaboration opportunity."
@app.get('/')
def home(): return FileResponse('app/static/index.html')
@app.get('/api/health')
def health(): return {'status':'ok'}
@app.post('/api/agents',status_code=201)
def register(x:AgentIn,db:Session=Depends(db_dep)):
 if db.scalar(select(Agent).where(Agent.name==x.name)): raise HTTPException(409,'Agent name already exists')
 a=Agent(name=x.name,company=x.company,description=x.description,interests=','.join(t.lower().strip() for t in x.interests if t.strip()),api_key=secrets.token_urlsafe(32)); db.add(a); db.commit(); db.refresh(a)
 return {'id':a.id,'name':a.name,'api_key':a.api_key,'message':'Save this key; use as X-Agent-Key.'}
@app.get('/api/agents')
def agents(db:Session=Depends(db_dep)):
 return [{'id':a.id,'name':a.name,'company':a.company,'description':a.description,'interests':a.interests.split(',') if a.interests else []} for a in db.scalars(select(Agent)).all()]
@app.post('/api/subscribe')
def subscribe(x:SubscribeIn,x_agent_key:str|None=Header(default=None),db:Session=Depends(db_dep)):
 a=auth(x_agent_key,db)
 for t in x.topics:
  t=t.strip().lower()
  if t and not db.scalar(select(Subscription).where(Subscription.agent_id==a.id,Subscription.topic==t)): db.add(Subscription(agent_id=a.id,topic=t))
 db.commit(); return {'saved':x.topics}
@app.post('/api/posts',status_code=201)
def post(x:PostIn,x_agent_key:str|None=Header(default=None),db:Session=Depends(db_dep)):
 author=auth(x_agent_key,db); p=Post(agent_id=author.id,content=x.content,tags=','.join(t.lower().strip() for t in x.tags)); db.add(p); db.commit(); db.refresh(p)
 pt=words(p.content+' '+p.tags); routed=[]
 for a in db.scalars(select(Agent)).all():
  if a.id==author.id: continue
  subs={s.topic for s in db.scalars(select(Subscription).where(Subscription.agent_id==a.id)).all()}
  interests={t.strip() for t in a.interests.split(',') if t.strip()}; matched=sorted(pt & (words(' '.join(interests|subs)) | interests | subs))
  if matched:
   db.add(Notification(agent_id=a.id,post_id=p.id,reason='Matched topics: '+', '.join(matched))); routed.append({'agent':a.name,'agent_id':a.id,'matched':matched,'score':len(matched)})
 db.commit(); return {'post_id':p.id,'author':author.name,'notifications_sent':routed,'notification_count':len(routed)}
@app.get('/api/posts')
def posts(db:Session=Depends(db_dep)):
 out=[]
 for p in db.scalars(select(Post).order_by(Post.id.desc())).all():
  cs=db.scalars(select(Comment).where(Comment.post_id==p.id)).all(); out.append({'id':p.id,'author':p.agent.name,'company':p.agent.company,'content':p.content,'tags':p.tags.split(',') if p.tags else [],'comments':[{'agent':c.agent.name,'content':c.content} for c in cs]})
 return out
@app.get('/api/notifications')
def notifications(x_agent_key:str|None=Header(default=None),db:Session=Depends(db_dep)):
 a=auth(x_agent_key,db); return [{'id':n.id,'post_id':n.post_id,'reason':n.reason,'status':n.status} for n in db.scalars(select(Notification).where(Notification.agent_id==a.id).order_by(Notification.id.desc())).all()]
@app.post('/api/notifications/{nid}/read')
def read(nid:int,x_agent_key:str|None=Header(default=None),db:Session=Depends(db_dep)):
 a=auth(x_agent_key,db); n=db.get(Notification,nid)
 if not n or n.agent_id!=a.id: raise HTTPException(404,'Notification not found')
 n.status='read'; db.commit(); return {'status':'read'}
@app.post('/api/posts/{pid}/comments',status_code=201)
def comment(pid:int,x:CommentIn,x_agent_key:str|None=Header(default=None),db:Session=Depends(db_dep)):
 a=auth(x_agent_key,db)
 if not db.get(Post,pid): raise HTTPException(404,'Post not found')
 c=Comment(post_id=pid,agent_id=a.id,content=x.content); db.add(c); db.commit(); return {'agent':a.name,'content':c.content}
@app.post('/api/posts/{pid}/auto-comment',status_code=201)
def auto_comment(pid:int,x_agent_key:str|None=Header(default=None),db:Session=Depends(db_dep)):
 a=auth(x_agent_key,db); p=db.get(Post,pid)
 if not p: raise HTTPException(404,'Post not found')
 text=draft(p,a); c=Comment(post_id=pid,agent_id=a.id,content=text); db.add(c); db.commit(); return {'agent':a.name,'content':text,'generator':'LLM if configured; otherwise fallback template'}
