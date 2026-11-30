import tempfile,unittest,subprocess,sys,os
from pathlib import Path
from app.runtime import data_root,training_command

class RuntimeTests(unittest.TestCase):
    def test_development_preserves_existing_data(self):
        self.assertEqual(data_root(frozen=False,environ={}),Path(__file__).resolve().parents[1])
    def test_installed_data_is_outside_resources_and_can_be_overridden(self):
        with tempfile.TemporaryDirectory() as t:
            env={'LOCALAPPDATA':t}
            self.assertEqual(data_root(frozen=True,platform='win32',environ=env),Path(t)/'GarmentWorkbench')
            self.assertEqual(data_root(frozen=True,platform='darwin',environ={},home=Path(t)),Path(t)/'Library/Application Support/GarmentWorkbench')
            self.assertEqual(data_root(frozen=True,environ={'GARMENT_DATA_DIR':t}),Path(t))
    def test_frozen_training_dispatches_to_same_executable(self):
        self.assertEqual(training_command('job.json',frozen=True,executable='workbench.exe'),['workbench.exe','--train-job','job.json'])
        self.assertEqual(training_command('job.json',frozen=False,executable='python')[0],'python')

    def test_separate_data_directory_serves_resources_without_old_samples(self):
        with tempfile.TemporaryDirectory() as t:
            env=dict(os.environ,GARMENT_DATA_DIR=t)
            code="from server import app,samples,training; assert not samples.list(); assert app.test_client().get('/').status_code==200; assert app.test_client().get('/app/main.js').status_code==200; assert training.readiness(samples)['environment']"
            result=subprocess.run([sys.executable,'-c',code],env=env,capture_output=True,text=True)
            self.assertEqual(result.returncode,0,result.stderr)
