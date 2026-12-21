import os
import secrets
import tempfile
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from fastapi import FastAPI, Request, HTTPException
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse
import logging
import pymupdf
from auto_page import auto_page

root = Path(__file__).resolve().parent
app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
MAX_SIZE = 32 * 1024 * 1024
pool = ThreadPoolExecutor(max_workers=1)
slots = threading.BoundedSemaphore(3)
lock = threading.Lock()
jobs = {}

def expire():
    with lock:
        for token, job in list(jobs.items()):
            if job.get('expires', float('inf')) < time.monotonic():
                del jobs[token]

def cleanup():
    while True:
        time.sleep(60)
        expire()

threading.Thread(target=cleanup, daemon=True).start()

def update(token, **values):
    with lock:
        jobs[token].update(values)

def recognize(token, data):
    try:
        with pymupdf.open(stream=data, filetype='pdf') as doc:
            pages=len(doc)
            if doc.needs_pass or not 1 <= pages <= 40:
                raise ValueError('암호가 없는 1~40쪽 PDF를 선택하세요.')
            bars=[]
            for i,page in enumerate(doc):
                update(token, state='reading', page=i+1, pages=pages)
                with tempfile.TemporaryDirectory() as tmp:
                    result=auto_page(page,os.environ.get('AUDIVERIS','/opt/audiveris/bin/Audiveris'),Path(tmp))
                    for m in result['bars']:
                        meter=next(([b['beats'],b['unit']] for b in m['lanes'] if b.get('beats') and b.get('unit')),None)
                        bars.append(dict(parts=m['satb'],time=meter))
            update(token,state='done',bars=bars)
    except Exception:
        logging.exception('Score processing failed')
        update(token,state='failed',message='악보를 인식하지 못했습니다. 암호가 없는 합창 악보 PDF인지 확인하세요.')
    finally:
        update(token,expires=time.monotonic()+900)
        slots.release()

@app.get('/')
def index():
    return FileResponse(root/'choir-studio.html')

@app.get('/health')
def health():
    return {'status':'ok'}

@app.post('/jobs')
async def submit(request: Request):
    if request.headers.get('X-Choir-Review')!='1' or request.headers.get('content-type','').split(';')[0]!='application/pdf':
        raise HTTPException(400)
    if not slots.acquire(blocking=False):
        return PlainTextResponse('다른 악보를 판독 중입니다. 잠시 후 다시 시도하세요.',429)
    try:
        data=bytearray()
        async for chunk in request.stream():
            if len(data)+len(chunk)>MAX_SIZE:raise HTTPException(413)
            data.extend(chunk)
        if b'%PDF-' not in data[:1024]:
            raise HTTPException(400)
        token=secrets.token_urlsafe(32)
        with lock:
            jobs[token]={'state':'queued'}
        pool.submit(recognize,token,data)
    except BaseException:
        slots.release()
        raise
    return JSONResponse({"id":token},202)

@app.get('/jobs/{token}')
def status(token):
    with lock:
        if token not in jobs:raise HTTPException(404)
        payload={k:v for k,v in jobs[token].items() if k!='expires'}
    response=JSONResponse(payload)
    response.headers['Cache-Control']='no-store'
    return response
