import unittest
from pathlib import Path
class NoPresetTests(unittest.TestCase):
    def test_interface_uses_user_uploads_without_preset_or_demo(self):
        root=Path(__file__).resolve().parents[1]
        html=(root.parent/'plugin-web'/'app'/'index.html').read_text(encoding='utf-8')
        self.assertNotIn('loadStyle1',html)
        self.assertNotIn('id="demo"',html)
        self.assertIn('操作指南',html)
        self.assertIn('上传图片',html)
