"""One isolated resident child; serialized by the caller, cancellable by request ID."""
import json
import queue
import subprocess
import threading
import time


class CandidateWorker:
    def __init__(self,idle_timeout=270):
        self.process=None
        self.signature=None
        self.messages=None
        self.log=None
        self.active_id=None
        self.stage='idle'
        self.last_used=0
        self.cancelled={}
        self.idle_timeout=idle_timeout
        self.idle_timer=None
        self.lock=threading.Lock()

    @staticmethod
    def _read(process,messages):
        try:
            for line in process.stdout:
                try:messages.put(json.loads(line))
                except (ValueError,TypeError):messages.put({'event':'protocol_error'})
        finally:messages.put(None)

    def _stop(self):
        if self.idle_timer is not None:self.idle_timer.cancel();self.idle_timer=None
        process=self.process
        self.process=None;self.signature=None;self.active_id=None;self.stage='idle'
        if process is not None:
            if process.poll() is None:
                process.terminate()
                try:process.wait(timeout=2)
                except subprocess.TimeoutExpired:process.kill();process.wait(timeout=2)
            for pipe in (process.stdin,process.stdout):
                if pipe is not None:
                    try:pipe.close()
                    except OSError:pass
        if self.log is not None:self.log.close();self.log=None

    def close(self):
        with self.lock:self._stop()

    def _idle_close(self,process):
        with self.lock:
            if self.process is process and self.active_id is None and time.monotonic()-self.last_used>=self.idle_timeout:self._stop()

    def status(self,ident):
        with self.lock:return dict(active=self.active_id==ident,stage=self.stage if self.active_id==ident else 'idle')

    def cancel(self,ident):
        with self.lock:
            # A cancel may arrive while the request is still decoding/writing its input.
            self.cancelled[ident]=time.monotonic()
            while len(self.cancelled)>64:self.cancelled.pop(next(iter(self.cancelled)))
            if self.active_id!=ident:return False
            self._stop();return True

    def execute(self,command,signature,payload,*,env,cwd,log_path,timeout=90):
        deadline=time.monotonic()+timeout
        with self.lock:
            self.cancelled={key:stamp for key,stamp in self.cancelled.items() if time.monotonic()-stamp<90}
            if payload['id'] in self.cancelled:
                self.cancelled.pop(payload['id']);raise RuntimeError('该候选请求已取消')
            if self.idle_timer is not None:self.idle_timer.cancel();self.idle_timer=None
            # Restart before the child's 300s idle exit to avoid an idle-boundary pipe race.
            reuse=self.process is not None and self.process.poll() is None and self.signature==signature and time.monotonic()-self.last_used<self.idle_timeout
            if not reuse:
                self._stop()
                log_path.parent.mkdir(parents=True,exist_ok=True)
                if log_path.exists() and log_path.stat().st_size>2_000_000:
                    log_path.write_bytes(log_path.read_bytes()[-1_000_000:])
                self.log=log_path.open('ab')
                try:
                    self.process=subprocess.Popen(command,cwd=cwd,env=env,stdin=subprocess.PIPE,stdout=subprocess.PIPE,
                                                  stderr=self.log,text=True,encoding='utf-8',errors='replace',bufsize=1,
                                                  creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
                except Exception:self._stop();raise
                self.signature=signature;self.messages=queue.Queue()
                threading.Thread(target=self._read,args=(self.process,self.messages),daemon=True).start()
            process,messages=self.process,self.messages
            self.active_id=payload['id'];self.stage='preparing'
            try:
                process.stdin.write(json.dumps(payload)+'\n');process.stdin.flush()
            except (OSError,ValueError) as error:
                self._stop();raise RuntimeError('本地模型进程已退出，请重试') from error
        try:
            while True:
                remaining=deadline-time.monotonic()
                if remaining<=0:raise queue.Empty
                message=messages.get(timeout=remaining)
                if message is None:raise RuntimeError('本地模型已停止或取消，请重试')
                if message.get('event')=='protocol_error':raise RuntimeError('本地模型通信输出无效')
                if message.get('id') not in (None,payload['id']):continue
                if message.get('event')=='stage':
                    with self.lock:
                        if self.process is process:self.stage=message['stage']
                    continue
                if message.get('event')=='result':
                    if not message.get('ok'):raise RuntimeError(message.get('error','模型未完成'))
                    message['process_reused']=bool(reuse)
                    return message
        except queue.Empty as error:
            with self.lock:
                if self.process is process:self._stop()
            raise TimeoutError('候选识别超过时限，模型已停止；原选区未修改') from error
        except Exception:
            with self.lock:
                if self.process is process:self._stop()
            raise
        finally:
            with self.lock:
                if self.process is process and self.active_id==payload['id']:
                    self.active_id=None;self.stage='idle';self.last_used=time.monotonic()
                    self.idle_timer=threading.Timer(self.idle_timeout,self._idle_close,args=(process,))
                    self.idle_timer.daemon=True;self.idle_timer.start()
