import unittest
from tempfile import TemporaryDirectory
from core.project import Project
from core.constraints import DesignConstraints
from core.structure import parse_pdb
from core.storage import read_json, write_json
from test_structure import atom

class FinalTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.project = Project.create(tmp.name, 'test')
        c = DesignConstraints(parse_pdb(atom(1, 'ALA', 'A', 10)))
        c.set_design_chain('A')
        c.set_chain_variable('A')
        self.run_obj = self.project.create_run(c, {'count': 2}, {})

    def test_input_integrity(self):
        for name in ('constraints.json', 'parameters.json', 'residue_mapping.csv'):
            with self.subTest(name=name):
                p = self.run_obj.path / 'input' / name
                old = p.read_bytes()
                p.write_bytes(b'changed')
                with self.assertRaises(ValueError):
                    self.project.open_run(self.run_obj.manifest['run_id'])
                p.write_bytes(old)

    def test_start_checks_inputs(self):
        write_json(self.run_obj.path / 'input/parameters.json', {'count': 3})
        with self.assertRaises(ValueError):
            self.run_obj.update('running')
        self.assertEqual(self.run_obj.status['state'], 'pending')

    def test_legacy_run(self):
        p = self.run_obj.path / 'manifest.json'
        data = read_json(p)
        del data['input_hashes']
        write_json(p, data)
        self.project.open_run(data['run_id'])

    def test_project_id(self):
        p = self.project.path / 'project.json'
        data = read_json(p)
        data['project_id'] = '0' * 32
        write_json(p, data)
        with self.assertRaises(ValueError):
            Project(self.project.path)
