import importlib.util,json,os,subprocess,sys,threading,uuid
import psutil
from pathlib import Path
from app.runtime import training_command

class TrainingJobs:
    def __init__(self,root,assets=None):
        self.root=Path(root).resolve();self.process=None;self.job=None;self.lock=threading.Lock()
        self.assets=Path(assets).resolve() if assets else self.root
        jobs=list((self.root/'local_data/training').glob('*/state.json'))
        if jobs:
            folder=max(jobs,key=lambda p:p.stat().st_mtime).parent;self.job=folder.name
            pid=folder/'pid.json'
            if pid.exists():
                try:
                    p=psutil.Process(json.loads(pid.read_text())['pid'])
                    command=p.cmdline()
                    if str(folder/'config.json') in command and (str(self.assets/'tools/train_decoder.py') in command or (command[0]==sys.executable and '--train-job' in command)):self.process=p
                except psutil.Error:pass
    def running(self):
        try:return bool(self.process and self.process.is_running() and self.process.status()!=psutil.STATUS_ZOMBIE)
        except psutil.Error:return False
    def readiness(self,store):
        rows=store.confirmed();groups={r['source_hash'] for r in rows};train={r['source_hash'] for r in rows if r['split']=='train'};val={r['source_hash'] for r in rows if r['split']=='validation'}
        environment=bool(importlib.util.find_spec('torch') and (self.assets/'training_runtime/sam2/sam2/build_sam.py').exists() and (self.assets/'training_runtime/checkpoints/sam2_hiera_tiny.pt').exists())
        errors=[]
        if not environment:errors.append('缺少 PyTorch、官方 SAM2 源码或基础检查点')
        if not train:errors.append('没有已确认训练样本')
        if not val:errors.append('没有已确认独立验证样本')
        if train&val:errors.append('同一原图出现在训练和验证集合，请修正分组')
        return dict(environment=environment,confirmed=len(rows),sources=len(groups),train_sources=len(train),validation_sources=len(val),errors=errors,ready=not errors)
    def start(self,store,epochs=2,smoke=False):
        epochs=int(epochs)
        if not 1<=epochs<=10:raise ValueError('CPU 试验训练轮数应在1～10之间')
        check=self.readiness(store)
        if not check['environment']:raise ValueError('训练环境未准备好')
        if check['errors'] and not smoke:raise ValueError('；'.join(check['errors']))
        rows=store.confirmed()
        if not rows:raise ValueError('没有已确认样本')
        with self.lock:
            if self.running():raise ValueError('已有训练任务运行中')
            ident=uuid.uuid4().hex;folder=self.root/'local_data/training'/ident;folder.mkdir(parents=True)
            def entry(r):return {'image':str((store.root/r['id']/'image.png').resolve()),'mask':str((store.root/r['id']/'mask.png').resolve()),'part':r['part'],'source_hash':r['source_hash']}
            train=[entry(r) for r in rows if r['split']=='train'];validation=[entry(r) for r in rows if r['split']=='validation']
            if smoke:train=[entry(rows[0])];validation=[];epochs=1
            config={'epochs':epochs,'train':train,'validation':validation,'smoke':smoke};(folder/'config.json').write_text(json.dumps(config,ensure_ascii=False),encoding='utf-8');(folder/'state.json').write_text(json.dumps({'status':'starting','stage':'正在启动独立 CPU 训练进程'}),encoding='utf-8')
            log=open(folder/'output.log','w',encoding='utf-8')
            try:
                self.process=psutil.Popen(training_command(folder/'config.json'),stdout=log,stderr=log,cwd=self.root,creationflags=subprocess.CREATE_NO_WINDOW if os.name=='nt' else 0)
                (folder/'pid.json').write_text(json.dumps({'pid':self.process.pid}),encoding='utf-8')
            finally:log.close()
            self.job=ident;return self.status()
    def status(self):
        if not self.job:return {'status':'idle','stage':'尚未启动训练'}
        folder=self.root/'local_data/training'/self.job;state=json.loads((folder/'state.json').read_text(encoding='utf-8'));state['id']=self.job
        if not self.running() and state['status'] in ['running','starting']:state.update(status='failed',error='训练进程已退出或中断，请查看日志后重新启动')
        log=folder/'output.log';state['log']=log.read_text(encoding='utf-8',errors='replace')[-4000:] if log.exists() else '';return state
    def activate(self):
        state=self.status()
        if state['status']!='completed' or not state.get('eligible') or state.get('smoke'):raise ValueError('仅独立验证优于基础模型的正式候选可以启用；试训不可启用')
        if not (self.root/'local_data/training'/self.job/'candidate.pt').exists():raise ValueError('候选模型文件不存在')
        self._active(self.job);return {'active':self.job}
    def _active(self,job):
        folder=self.root/'models';folder.mkdir(exist_ok=True)
        p=folder/'active.tmp';p.write_text(json.dumps({'job':job}),encoding='utf-8');p.replace(folder/'active.json')
    def revert(self):
        self._active(None);return {'active':None}
    def stop(self):
        if self.running():
            self.process.terminate();self.process.wait(timeout=20);folder=self.root/'local_data/training'/self.job;(folder/'state.json').write_text(json.dumps({'status':'stopped','stage':'训练已停止，未替换当前模型'}),encoding='utf-8')
        return self.status()
