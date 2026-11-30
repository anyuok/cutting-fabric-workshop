import tempfile,unittest,zipfile
from pathlib import Path
from tools.make_delivery import archive

class DeliveryTests(unittest.TestCase):
    def test_framework_reference_module_is_kept_but_user_data_is_rejected(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t);source=root/'code.py';source.write_text('pass')
            target=root/'good.zip'
            result=archive(target,[(source,Path('_internal/torch/reference/code.py'))],'App')
            self.assertEqual(result['files'],1)
            with zipfile.ZipFile(target) as z:self.assertIsNone(z.testzip())
            for relative in ('reference/photo.png','local_data/sample.png','_internal/local_data/sample.png'):
                with self.assertRaises(ValueError):archive(root/'bad.zip',[(source,Path(relative))],'App')
            self.assertFalse((root/'bad.zip').exists())
