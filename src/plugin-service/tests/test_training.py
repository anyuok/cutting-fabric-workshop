import json,tempfile,unittest,subprocess,sys
from pathlib import Path
from app.training import TrainingJobs

class Store:
    def confirmed(self):return [{'source_hash':'same','split':'train'},{'source_hash':'same','split':'validation'}]

class TrainingTests(unittest.TestCase):
    def test_leaking_sources_block_training(self):
        with tempfile.TemporaryDirectory() as t:
            report=TrainingJobs(t).readiness(Store())
            self.assertFalse(report['ready'])
            self.assertTrue(any('同一原图' in e for e in report['errors']))
    def test_interrupted_job_does_not_stay_running_after_restart(self):
        with tempfile.TemporaryDirectory() as t:
            folder=Path(t)/'local_data/training'/('a'*32);folder.mkdir(parents=True)
            (folder/'state.json').write_text(json.dumps({'status':'running'}))
            job=TrainingJobs(t)
            self.assertEqual(job.status()['status'],'failed')
    def test_running_job_is_recovered_and_can_be_stopped(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t).resolve();folder=root/'local_data/training'/('a'*32);folder.mkdir(parents=True)
            (folder/'state.json').write_text(json.dumps({'status':'running'}))
            process=subprocess.Popen([sys.executable,'-c','import time;time.sleep(20)',str(root/'tools/train_decoder.py'),str(folder/'config.json')])
            try:
                (folder/'pid.json').write_text(json.dumps({'pid':process.pid}))
                job=TrainingJobs(root);self.assertTrue(job.running())
                self.assertEqual(job.stop()['status'],'stopped')
            finally:
                if process.poll() is None:process.terminate()
                process.wait()
    def test_smoke_and_unvalidated_candidates_cannot_activate(self):
        with tempfile.TemporaryDirectory() as t:
            job=TrainingJobs(t);job.job='a'*32
            folder=Path(t)/'local_data/training'/job.job;folder.mkdir(parents=True)
            (folder/'state.json').write_text(json.dumps({'status':'completed','eligible':False,'smoke':True}))
            with self.assertRaises(ValueError):job.activate()
    def test_only_validated_owned_candidate_can_activate_and_revert(self):
        with tempfile.TemporaryDirectory() as t:
            job=TrainingJobs(t);job.job='a'*32
            folder=Path(t)/'local_data/training'/job.job;folder.mkdir(parents=True)
            (folder/'state.json').write_text(json.dumps({'status':'completed','eligible':True,'smoke':False}))
            (folder/'candidate.pt').write_bytes(b'test')
            job.activate()
            self.assertEqual(json.loads((Path(t)/'models/active.json').read_text())['job'],job.job)
            job.revert()
            self.assertIsNone(json.loads((Path(t)/'models/active.json').read_text())['job'])
