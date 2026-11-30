"""Keep installed resources immutable and user training data persistent."""
import os,sys
from pathlib import Path

ASSET_ROOT=Path(getattr(sys,'_MEIPASS',Path(__file__).resolve().parents[1]))


def data_root(*,frozen=None,platform=None,environ=None,home=None):
    env=os.environ if environ is None else environ
    if env.get('GARMENT_DATA_DIR'):return Path(env['GARMENT_DATA_DIR']).expanduser().resolve()
    if frozen is None:frozen=getattr(sys,'frozen',False)
    if not frozen:return Path(__file__).resolve().parents[1]
    platform=platform or sys.platform;home=Path.home() if home is None else home
    if platform=='win32':return Path(env.get('LOCALAPPDATA',home/'AppData/Local'))/'GarmentWorkbench'
    if platform=='darwin':return home/'Library/Application Support/GarmentWorkbench'
    return home/'.local/share/GarmentWorkbench'


def training_command(config,*,frozen=None,executable=None):
    if frozen is None:frozen=getattr(sys,'frozen',False)
    exe=executable or sys.executable
    return [exe,'--train-job',str(config)] if frozen else [exe,str(ASSET_ROOT/'tools/train_decoder.py'),str(config)]
