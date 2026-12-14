from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from pydantic import BaseModel,Field
from .assistant import answer
from .hardware import system
app=FastAPI(title='Linux Hardware Q&A Assistant',version='1.0')
app.mount('/static',StaticFiles(directory='app/static'),name='static')
class ChatIn(BaseModel): message:str=Field(min_length=1,max_length=1000); previous_topic:str|None=None
@app.get('/')
def home(): return FileResponse('app/static/index.html')
@app.get('/api/health')
def health(): return {'status':'ok'}
@app.get('/api/system')
def sysinfo(): return system()
@app.get('/api/tools')
def tools(): return {'allow_list':['lscpu','free -h','lsblk -J -o NAME,SIZE,TYPE,MODEL,ROTA,TRAN','lspci'],'policy':'Fixed read-only commands; no arbitrary shell execution.'}
@app.post('/api/chat')
def chat(x:ChatIn): return answer(x.message,x.previous_topic)
