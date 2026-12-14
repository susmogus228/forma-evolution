"""Local FORMA service. Pause and resume only at committed generation boundaries."""
import os
os.environ['OPENBLAS_NUM_THREADS']='1'
from concurrent.futures import ProcessPoolExecutor
import argparse,json,threading,traceback,webbrowser
from http.server import ThreadingHTTPServer,SimpleHTTPRequestHandler
from urllib.parse import parse_qs,urlsplit
from pathlib import Path
from growth import HOME
from rig import MAPS,SURF
from selection import next_step,GOAL
from archive import Archive
WEB=HOME/'web'

class Manager:
    def __init__(self,folder,workers):
        self.db=Archive(folder)
        self.workers=workers
        self.lock=threading.RLock()
        self.stop=threading.Event()
        previous=self.db.sessions()
        self.run=next((s['run'] for s in previous if s['distance']==GOAL),None)
        self.phase='paused' if self.run else 'idle'
        self.thread=None;self.error=None
    def busy(self):return self.phase in ('starting','running','pausing')
    def status(self):
        with self.lock:
            info=self.db.current(self.run) if self.run else dict(run=None,seed=None,generation=0,recent=[],first=1,population=32)
            return dict(info,goal=GOAL,continuous=True,phase=self.phase,busy=self.busy(),error=self.error)
    def command(self,op,body):
        with self.lock:
            if op=='pause':
                if self.busy():
                    self.phase='pausing';self.stop.set()
                return
            if self.busy():raise RuntimeError('Поставьте текущий отбор на паузу.')
            if op=='run':
                t,s=body['terrain'],body['surface']
                if t not in MAPS or s not in SURF:raise ValueError('Unknown world')
                run=self.db.create(t,s)
            else:
                run=body.get('run',self.run)
                if not isinstance(run,str):raise KeyError('run')
                self.db.current(run)
            if op=='select':
                self.db.select(run)
                self.run=run;self.phase='paused';self.error=None
                return
            self.run=run;self.phase='starting';self.error=None;self.stop.clear()
            self.thread=threading.Thread(target=self.calculate,args=(run,))
            self.thread.start()
    def calculate(self,run):
        try:
            meta=self.db.current(run);state=self.db.checkpoint(run)
            if state['generation']!=meta['generation']:raise ValueError('Invalid checkpoint')
            with ProcessPoolExecutor(max_workers=self.workers) as pool:
                with self.lock:
                    if not self.stop.is_set():self.phase='running'
                while not self.stop.is_set():
                    nxt,row,top=next_step(state,meta['terrain'],meta['surface'],pool)
                    self.db.commit(run,nxt,row,top)
                    state=nxt
            with self.lock:self.phase='paused'
        except Exception as exc:
            traceback.print_exc()
            with self.lock:
                self.error='Мало места на диске.' if isinstance(exc,OSError) and '512 MiB' in str(exc) else 'Расчёт прерван. Сохранено последнее полное поколение.'
                self.phase='error'
    def close(self):
        self.stop.set()
        if self.thread:self.thread.join()

class Local(SimpleHTTPRequestHandler):
    def __init__(self,*args,**kwargs):super().__init__(*args,directory=str(WEB),**kwargs)
    def log_message(self,fmt,*args):
        if args and len(args)>1 and str(args[1]).startswith('2'):return
        super().log_message(fmt,*args)
    def end_headers(self):
        self.send_header('Cache-Control','no-store')
        self.send_header('X-Content-Type-Options','nosniff')
        super().end_headers()
    def send_buffer(self,data,typ,code=200):
        self.send_response(code);self.send_header('Content-Type',typ)
        self.send_header('Content-Length',str(len(data)));self.end_headers()
        try:self.wfile.write(data)
        except (BrokenPipeError,ConnectionResetError,ConnectionAbortedError):pass
    def reply(self,obj,code=200):self.send_buffer(json.dumps(obj).encode(),'application/json',code)
    def local(self):
        return self.headers.get('Host') in {f'127.0.0.1:{self.server.server_port}',f'localhost:{self.server.server_port}'}
    def do_GET(self):
        if not self.local():return self.send_error(403)
        m=self.server.manager;url=urlsplit(self.path)
        if url.path=='/status':return self.reply(m.status())
        if url.path=='/sessions':return self.reply(dict(sessions=m.db.sessions()))
        if url.path=='/result':
            try:
                q=parse_qs(url.query);run=q.get('run',[m.run])[0]
                n=int(q['generation'][0]) if 'generation' in q else m.db.current(run)['generation']
                if not 1<=n<2**63:raise KeyError(n)
                with self.server.render_lock:buf=m.db.result(run,n)
                return self.send_buffer(buf,'application/octet-stream')
            except (ValueError,KeyError,TypeError):return self.reply({'error':'Нет проверенной записи этого поколения.'},404)
            except Exception:
                traceback.print_exc();return self.reply({'error':'Проверка повтора не пройдена.'},500)
        return super().do_GET()
    def do_POST(self):
        if not self.local() or self.headers.get('Origin')!='http://'+self.headers['Host']:return self.send_error(403)
        if self.path not in ('/run','/resume','/pause','/select') or self.headers.get_content_type()!='application/json':
            return self.send_error(400)
        try:
            length=int(self.headers.get('Content-Length',0))
            if not 0<length<300:raise ValueError()
            body=json.loads(self.rfile.read(length))
            if not isinstance(body,dict):raise TypeError()
            self.server.manager.command(self.path[1:],body)
        except (ValueError,KeyError,TypeError):return self.reply({'error':'Проверьте карту и сохранённую серию.'},400)
        except RuntimeError as exc:return self.reply({'error':str(exc)},409)
        return self.reply({'accepted':True})
def serve():
    parser=argparse.ArgumentParser()
    parser.add_argument('--port',type=int,default=8778)
    parser.add_argument('--open',action='store_true')
    parser.add_argument('--workers',type=int,default=min(7,max(1,(os.cpu_count() or 2)-2)))
    parser.add_argument('--data',type=Path,default=HOME/'sessions-adaptive')
    a=parser.parse_args()
    if not 1<=a.workers<=32:parser.error('workers: 1..32')
    with ThreadingHTTPServer(('127.0.0.1',a.port),Local) as http:
        http.manager=Manager(a.data,a.workers);http.render_lock=threading.Lock()
        url=f'http://127.0.0.1:{http.server_port}/'
        print(url,flush=True)
        if a.open:webbrowser.open(url)
        try:http.serve_forever()
        except KeyboardInterrupt:pass
        finally:http.manager.close()
if __name__=='__main__':serve()