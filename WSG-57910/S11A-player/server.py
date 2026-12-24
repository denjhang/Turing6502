"""Loopback-only MIDI library and S11D R2 transport."""
import socket
from http.client import HTTPConnection, HTTPException
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlsplit, parse_qs
from pathlib import Path
from threading import Lock, Event, Thread
import time, json, os, re, traceback, sys, webbrowser
from contextlib import contextmanager
import r2 as hw
import envelopes
import opll
import live
import dynamics
from collections import deque

HERE=Path(__file__).resolve().parent
HOST='127.0.0.1'
PORT=18308
URL=f'http://{HOST}:{PORT}'
INSTANCE=b'WSG-S11D-R2-Player'
INST16=json.loads((hw.BOARD/'11D/R2/YM2163/waves.json').read_text(encoding='ascii'))
INST16_V3=json.loads((hw.BOARD/'11D/R2/YM2163/Inst16_v3/waves.json').read_text(encoding='ascii'))
def library():
    if os.environ.get('WSG_MIDI_ROOT'):return Path(os.environ['WSG_MIDI_ROOT']).resolve()
    doc=hw.BOARD.parent/'docs'/'本地MIDI曲库.md'
    if doc.exists():
        path=re.search(r'^([A-Za-z]:\\.+)$',doc.read_text(encoding='utf-8-sig'),re.M)
        if path:return Path(path[1]).resolve()
    return (Path.home()/'Music').resolve()
ROOT=library()
def resolve(name):
    if not isinstance(name,str) or ':' in name or '\\' in name or name.startswith('/'):
        raise ValueError('曲库路径错误')
    path=(ROOT/name).resolve(strict=True)
    if not path.is_relative_to(ROOT):raise ValueError('仅可浏览 MIDI 曲库')
    return path
def browse(name):
    path=resolve(name)
    result=[]
    with os.scandir(path) as entries:
        for e in entries:
            if e.name.startswith('.') or e.is_symlink():continue
            folder=e.is_dir(follow_symlinks=False)
            if folder or e.name.lower().endswith(('.mid','.midi','.kar')):
                result.append([folder,e.name])
    return sorted(result,key=lambda x:(not x[0],x[1].casefold()))
def initial():
    try:
        p=Path((hw.RUN/'source.txt').read_text('utf-8-sig').strip()).resolve(strict=True)
        return p.relative_to(ROOT).as_posix()
    except (ValueError,OSError):return ''

def config(c):
    cfg={'clockHz':hw.clock_hz(c)}
    if 'instrument' in c:
        name=c['instrument']
        if not isinstance(name,str) or not 1<=len(name.strip())<=48:raise ValueError('Invalid instrument name')
        cfg['instrument']=name.strip()
    if c.get('ymRom') is True:cfg['ymRom']=True
    if c.get('pianoRom') is True:
        cfg.update(ymRom=True,pianoRom=True)
    slots=16 if cfg.get('ymRom') else 8
    if 'env' in c:cfg['env']=envelopes.validate(c['env'],slots)
    for key,lo,hi in [('wave',0,slots-1),('tail',-1,slots-1),('volume',1,15),('decay',.25,3),('speed',.5,2)]:
        x=c[key]
        if type(x) not in (int,float) or not lo<=x<=hi:raise ValueError('参数超出范围')
        if key in ('wave','tail','volume') and type(x)!=int:raise ValueError('无效的波形或音量')
        cfg[key]=x
    return dict(cfg,drums=c.get('drums') is True,calibrated=c.get('calibrated',True) is not False,
                pianoPriority=c.get('pianoPriority',True) is True)

class Transport:
    def __init__(self):
        self.commands=Lock()
        self.io=Lock()
        self.lock=Lock()
        self.cancel=Event()
        self.switching=Event()
        self.connection=self.port=None
        self.worker=None
        self.patches=deque(maxlen=1)
        self.states=dict(board='S11D R2',acks=0,linked=False,mode='idle',file='',position=0,duration=0,error='',device='检测中',
                         calibration=dynamics.CURVES[0]['profile'], dynamics=None,
                         read=None,voices=[None]*4,cfg=None,notes=0,velocity=None)
        self.clock=None
        self.last_probe=0
    def update(self,**args):
        with self.lock:
            if 'duration' in args:self.last_tick=args['duration']*60
            self.states.update(args)
    def release(self):
        # Caller owns io. Never change the pin directions between songs.
        connection=self.connection
        self.connection=self.port=None
        self.update(linked=False)
        self.last_probe=0
        if connection is not None:
            connection.__exit__(None,None,None)
    @contextmanager
    def session(self):
        if self.port is None:
            connection=hw.link()
            self.port=connection.__enter__()
            self.connection=connection
            self.update(linked=True)
        try:
            yield self.port
        except BaseException:
            self.release()
            raise
    def status(self):
        if time.monotonic()-self.last_probe>3 and self.io.acquire(False):
            try:
                self.last_probe=time.monotonic()
                d=hw.device()
                if self.port is not None and (not d or not d['flags']&1):
                    self.release()
                self.update(device='未连接' if not d else ('占用中' if d['flags']&1 and self.port is None else '在线'))
            except Exception:self.update(device='检测失败')
            finally:self.io.release()
        with self.lock:
            out=self.states.copy()
            if self.clock is not None:
                pos=max(0,time.perf_counter()-self.clock)
                at=min(self.offset+pos*60,self.last_tick)
                out.update(position=at/60)
            return out
    def command(self,op,data):
        with self.commands:
            if op=='instrument':
                cfg=config(data['cfg'])
                cfg.setdefault('env',envelopes.validate({'mode':'adsr'}))
                with self.lock:
                    old=self.states['cfg']
                    if self.states['mode'] not in ('loading','playing'):return
                    if any(old.get(k)!=cfg.get(k) for k in ('speed','drums','clockHz','ymRom','pianoRom','pianoPriority')):
                        raise ValueError('Stop before changing playback settings.')
                    self.patches.append(cfg)
                return
            if op in ('read','release'):
                clock=hw.clock_hz(data)
                if not self.io.acquire(False):raise ValueError('演奏中禁止停扫读回')
                try:
                    if op=='release':
                        self.release()
                        return
                    with self.session() as port:self.update(read=dict(hw.snapshot(port),kind='手动',clockHz=clock),error='')
                finally:self.io.release()
                return
            if op not in ('stop','play','pause'):raise ValueError('未知操作')
            if op=='play':
                path=resolve(data['file'])
                if path.suffix.lower() not in ('.mid','.midi','.kar') or not path.is_file():
                    raise ValueError('请选择 MIDI 文件')
                cfg=config(data['cfg'])
                cfg.setdefault('env',envelopes.validate({'mode':'adsr'}))
                start=float(data.get('start',0))
                if not 0<=start<=10801:raise ValueError('时间超出范围')
            if self.worker and self.worker.is_alive():
                if op=='play':self.switching.set()
                self.cancel.set()
                self.worker.join(5)
                if self.worker.is_alive():raise RuntimeError('等待 USB 收尾，请稍后再试')
            if op=='pause':
                if not self.states['error']:self.update(mode='paused')
            elif op=='stop':self.update(mode='idle',position=0)
            else:
                self.cancel=Event()
                self.switching=Event()
                self.patches.clear()
                self.update(mode='loading',acks=0,file=data['file'],cfg=cfg,error='',position=start,duration=0,notes=0,omitted=None,velocity=None,dynamics=None,timing=None)
                self.worker=Thread(target=self.run,args=(path,cfg,start))
                self.worker.start()
    def run(self,path,cfg,start):
        with self.io:
            try:
                notes=hw.parse(path,self.cancel,cfg['drums'])
                if self.cancel.is_set():return
                score=live.Score(notes,cfg,self.cancel)
                if self.cancel.is_set():return
                last=score.finish
                offset=start*60
                if offset>=last:offset=0
                blocks=live.stream(score,offset,self.patches,self.cancel,self.update)
                self.update(notes=len(notes),omitted=len(notes)-sum(map(len,score.lanes)),**score.initial)
                def begin(clock):
                    with self.lock:
                        self.offset=offset
                        self.clock=clock+1/60
                        self.states.update(mode='playing',device='在线')
                def end(read):
                    self.update(read=dict(read,kind='停止时' if self.cancel.is_set() else '曲终',clockHz=cfg['clockHz']))
                timing=dict(maxRequestMs=0,requestsOver5ms=0)
                def sent(voices, count):
                    self.update(voices=voices,acks=count,timing=dict(timing,
                                maxLateMs=score.late_ns/1e6,merged=score.merged,
                                preparedPitches=score.prepared))
                with self.session() as port:
                    hw.perform(port,blocks,self.cancel,begin,end,sent,self.switching,timing)
                if self.clock is not None and not self.cancel.is_set():
                    self.update(position=score.finish/60)
            except Exception as exc:
                traceback.print_exc()
                self.update(error=str(exc) or '实板校验未通过，请检查连接')
            finally:
                with self.lock:
                    if self.clock is not None and self.cancel.is_set():
                        self.states['position']=min(self.states['duration'],max(0,self.offset/60+time.perf_counter()-self.clock))
                    self.clock=None
                    self.states.update(mode='idle',voices=[None]*4)
                    self.last_probe=0

player=Transport()
class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args):pass
    def send(self,value,status=200,mime='application/json'):
        body=value if isinstance(value,bytes) else json.dumps(value,ensure_ascii=False).encode()
        self.send_response(status)
        for header,v in [('Content-Type',mime+'; charset=utf-8'),('Content-Length',str(len(body))),
                         ('Cache-Control','no-store'),('X-Frame-Options','DENY'),
                         ('Content-Security-Policy',"default-src 'self'; style-src 'self' 'unsafe-inline'; object-src 'none'; frame-ancestors 'none'")]:
            self.send_header(header,v)
        self.end_headers()
        self.wfile.write(body)
    def do_GET(self):
        if 'http://'+self.headers.get('Host','')!=URL:return self.send({},403)
        u=urlsplit(self.path)
        try:
            if u.path in ('/','/app.js','/style.css'):
                file,mime={'/':('index.html','text/html'),'/app.js':('app.js','text/javascript'),'/style.css':('style.css','text/css')}[u.path]
                return self.send((HERE/file).read_bytes(),mime=mime)
            if u.path=='/S11D-R2-frequency.csv':
                return self.send((HERE/'S11A-frequency.csv').read_bytes(),mime='text/csv')
            if u.path=='/init':return self.send(dict(eg='emu2413',egInit=opll.INIT,root=ROOT.name,waves=hw.WAVES,inst16=INST16,inst16v3=INST16_V3,initial=initial(),
                clocks=hw.CLOCKS,defaultClock=hw.DEFAULT_CLOCK,frameTicks=hw.FRAME_TICKS,phaseMod=1<<20))
            if u.path=='/instance':return self.send(INSTANCE,mime='text/plain')
            if u.path=='/state':return self.send(player.status())
            if u.path=='/folder':return self.send(browse(parse_qs(u.query).get('path',[''])[0]))
            return self.send({},404)
        except (ValueError,OSError) as exc:return self.send(dict(error=str(exc)),400)
    def do_POST(self):
        if self.headers.get('Origin')!=URL or 'http://'+self.headers.get('Host','')!=URL or self.headers.get('Content-Type')!='application/json':
            return self.send({},403)
        try:
            length=int(self.headers.get('Content-Length',0))
            if not 0<length<16384:raise ValueError('请求长度无效')
            data=json.loads(self.rfile.read(length))
            if self.path=='/preview':
                env=envelopes.validate(data['env'],16)
                key,gate = data.get('key',60),data.get('gate',600)
                if type(key)!=int or not 0<=key<=127 or type(gate)!=int or not 1<=gate<=10000:
                    raise ValueError('Invalid preview key or gate')
                prev = {'level':0, 'draw_gain':1.} if data.get('retrigger') is True else {}
                points=envelopes.points(env,key,gate,gate+max(6000,33*env['period']),memory=prev)
                if 'curve' not in data:return self.send(list(points))
                cfg=config(dict(data['curve'],env=env,tail=-1,decay=1,speed=1))
                with player.lock:
                    stats=player.states['dynamics']
                position=data.get('position',2)
                if type(position)!=int or position not in (0,1,2):raise ValueError('Invalid preview level')
                peak=cfg['volume']/15
                if stats:
                    profile=dynamics.Mapping(stats,cfg)
                    peak=profile[stats['effective'][position]]
                previous=cfg['volume']/15 if data.get('retrigger') is True else None
                return self.send(list(dynamics.preview(points,cfg,peak,previous)))
            player.command(self.path[1:],data)
            self.send(dict(ok=True))
        except Exception as exc:self.send(dict(error=str(exc) or '设备访问失败'),400)


class Local(ThreadingHTTPServer):
    allow_reuse_address=False

    def server_bind(self):
        if os.name=='nt':
            self.socket.setsockopt(socket.SOL_SOCKET,socket.SO_EXCLUSIVEADDRUSE,1)
        super().server_bind()


def existing_player():
    # Identity only. Never enumerate FTDI devices from a second launch.
    conn=HTTPConnection(HOST,PORT,timeout=2)
    try:
        conn.request('GET','/instance')
        response=conn.getresponse()
        return response.status==200 and response.read(len(INSTANCE)+1)==INSTANCE
    except (OSError,HTTPException):
        return False
    finally:
        conn.close()


def main(open_page=False):
    try:
        server=Local((HOST,PORT),Handler)
    except OSError as exc:
        if not existing_player():
            print(f'Cannot open {URL} ({exc}). No player started.',file=sys.stderr)
            return 1
        print('Using existing player',URL)
        if open_page:webbrowser.open(URL)
        return 0

    # Hold the exclusive socket until the USB session is released.
    with server:
        paused=os.environ.pop('WSG_S11DR2_PAUSED',None)
        if paused:
            saved=json.loads(paused)
            if saved['mode'] in ('paused','idle') and saved.get('cfg') and 0<=saved['position']<=saved['duration']:
                cfg=config(saved['cfg'])
                meta={}
                try:
                    song=hw.parse(resolve(saved['file']),Event(),cfg['drums'])
                    meta=dynamics.Mapping(dynamics.stats(song),cfg).info
                except (OSError,ValueError,EOFError):pass
                player.update(mode=saved['mode'],file=saved['file'],cfg=cfg,dynamics=meta or None,
                              position=saved['position'],duration=saved['duration'],
                              notes=saved['notes'],velocity=saved['velocity'])
        print(URL,ROOT,flush=True)
        if open_page:webbrowser.open(URL)
        try:server.serve_forever()
        except KeyboardInterrupt:pass
        finally:
            player.command('stop',{})
            player.command('release',{})
    return 0


if __name__=='__main__':
    sys.exit(main('--open' in sys.argv))
