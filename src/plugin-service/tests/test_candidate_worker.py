import json
import os
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path

from app.candidate_worker import CandidateWorker


FAKE = '''import json,os,sys,time
key=None
for line in sys.stdin:
 d=json.loads(line)
 print(json.dumps({'event':'stage','id':d['id'],'stage':'decode'}),flush=True)
 if d.get('sleep'):time.sleep(4)
 if d.get('die'):sys.exit(3)
 hit=key==d['key'];key=d['key']
 print(json.dumps({'event':'result','id':d['id'],'ok':True,'cache_hit':hit,'pid':os.getpid()}),flush=True)
'''


class CandidateWorkerTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.root=Path(self.temp.name)
        self.script=self.root/'fake.py';self.script.write_text(FAKE)
        self.worker=CandidateWorker()

    def tearDown(self):
        self.worker.close();self.temp.cleanup()

    def request(self,key='a',ident='a'*32,signature='v1',timeout=3,**extra):
        return self.worker.execute([sys.executable,'-u',str(self.script)],signature,
                                   dict(id=ident,key=key,**extra),env=os.environ.copy(),cwd=self.root,
                                   log_path=self.root/'worker.log',timeout=timeout)

    def test_process_and_cache_reuse_new_image_and_signature_invalidate(self):
        a=self.request();b=self.request(ident='b'*32)
        self.assertFalse(a['cache_hit']);self.assertTrue(b['cache_hit']);self.assertEqual(a['pid'],b['pid'])
        c=self.request(key='other');self.assertFalse(c['cache_hit']);self.assertEqual(a['pid'],c['pid'])
        d=self.request(signature='v2');self.assertNotEqual(d['pid'],a['pid']);self.assertFalse(d['cache_hit'])

    def test_timeout_stops_worker_and_next_request_recovers(self):
        with self.assertRaises(TimeoutError):self.request(sleep=True,timeout=.1)
        self.assertIsNone(self.worker.process)
        self.assertFalse(self.request()['cache_hit'])

    def test_child_death_does_not_lock_future_requests(self):
        with self.assertRaises(RuntimeError):self.request(die=True)
        self.assertFalse(self.request()['cache_hit'])

    def test_cancel_matches_only_current_request_and_unblocks(self):
        errors=[]
        def run():
            try:self.request(sleep=True)
            except Exception as error:errors.append(error)
        thread=threading.Thread(target=run);thread.start()
        deadline=time.monotonic()+2
        while not self.worker.status('a'*32)['active'] and time.monotonic()<deadline:time.sleep(.01)
        self.assertFalse(self.worker.cancel('b'*32))
        self.assertTrue(self.worker.cancel('a'*32));thread.join(2)
        self.assertFalse(thread.is_alive());self.assertTrue(errors)
        self.assertFalse(self.request(ident='c'*32)['cache_hit'])

    def test_cancel_before_dispatch_prevents_late_model_start(self):
        self.assertFalse(self.worker.cancel('a'*32))
        with self.assertRaises(RuntimeError):self.request()
        self.assertIsNone(self.worker.process)
        self.assertFalse(self.request(ident='c'*32)['cache_hit'])

    def test_idle_worker_releases_memory_and_can_restart(self):
        self.worker.close();self.worker=CandidateWorker(idle_timeout=.1)
        first=self.request()
        deadline=time.monotonic()+2
        while self.worker.process is not None and time.monotonic()<deadline:time.sleep(.01)
        self.assertIsNone(self.worker.process)
        second=self.request(ident='d'*32)
        self.assertNotEqual(first['pid'],second['pid'])

    def test_late_old_idle_callback_cannot_stop_recently_reused_process(self):
        self.request();process=self.worker.process
        self.request(ident='b'*32)
        self.worker._idle_close(process)
        self.assertIs(self.worker.process,process)

    def test_unrelated_cancel_keeps_idle_cleanup_and_activity_resets_timer(self):
        self.worker.close();self.worker=CandidateWorker(idle_timeout=.3)
        self.request();time.sleep(.18)
        self.request(ident='b'*32);self.assertFalse(self.worker.cancel('e'*32))
        time.sleep(.18)
        self.assertIsNotNone(self.worker.process,'old idle timer must not stop recently reused worker')
        deadline=time.monotonic()+2
        while self.worker.process is not None and time.monotonic()<deadline:time.sleep(.01)
        self.assertIsNone(self.worker.process,'unrelated cancellation must not disable cleanup')


if __name__=='__main__':unittest.main()
