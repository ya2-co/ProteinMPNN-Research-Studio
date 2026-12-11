import unittest
from tempfile import TemporaryDirectory
from pathlib import Path
from core.config import Settings, MPNNDefaults, AFDefaults
from core.i18n import tr, _MESSAGES
from core.storage import write_json

class ConfigTests(unittest.TestCase):
    def test_defaults(self):
        s = Settings()
        self.assertEqual(s.mpnn.total, 2000)
        self.assertEqual(s.selection_count, 200)
    def test_roundtrip(self):
        with TemporaryDirectory() as d:
            p = Path(d)/'settings.json'
            s = Settings(language='en', project_root='研究', mpnn=MPNNDefaults(temperatures=(0.1,0.2)))
            s.save(p)
            self.assertEqual(Settings.load(p), s)
            self.assertEqual(s.mpnn.total,4000)
    def test_missing(self):
        with TemporaryDirectory() as d:
            self.assertEqual(Settings.load(Path(d)/'missing'), Settings())
    def test_schema(self):
        with TemporaryDirectory() as d:
            p = Path(d)/'settings.json'
            write_json(p, {'schema_version':2})
            with self.assertRaises(ValueError): Settings.load(p)
    def test_mpnn_invalid(self):
        for kwargs in ({'count':True},{'count':5,'batch':2},{'temperatures':[]},{'temperatures':[float('nan')]},{'weight':'../bad'},{'seed':0}):
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError): MPNNDefaults(**kwargs)
    def test_af_invalid(self):
        for kwargs in ({'models':6},{'chunk':0},{'templates':1},{'relax':2},{'model':'bad'}):
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError): AFDefaults(**kwargs)
    def test_settings_invalid(self):
        for kwargs in ({'language':'xx'},{'threads':-1},{'project_root':''},{'retention':'bad'}):
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError): Settings(**kwargs)
    def test_translation(self):
        for key in _MESSAGES:
            for lang in ('ja','en'):
                self.assertTrue(tr(key,lang,done=1,total=2))
        self.assertEqual(tr('status.progress','en',done=1,total=2),'1/2 completed')
        with self.assertRaises(KeyError): tr('missing')
        with self.assertRaises(ValueError): tr('page.home','xx')
