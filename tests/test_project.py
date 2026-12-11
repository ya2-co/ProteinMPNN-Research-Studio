import tempfile
import unittest
from pathlib import Path
from core.project import Project
from core.constraints import DesignConstraints, ResidueKey
from core.structure import parse_pdb
from core.storage import read_json, write_json
from test_structure import atom


class TestProject(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.project = Project.create(self.tmp.name, '研究')
        self.c = DesignConstraints(parse_pdb(atom(1, 'ALA', 'A', 10)))
        self.c.set_design_chain('A')
        self.c.set_chain_variable('A')

    def run_new(self):
        return self.project.create_run(self.c, {'count': 2}, {'name': 'ProteinMPNN'})

    def test_snapshot(self):
        run = self.run_new()
        self.c.set_chain_variable('A', False)
        self.assertEqual(len(read_json(run.path/'input/constraints.json')['variable_residues']), 1)
        self.assertEqual(self.project.open_run(run.manifest['run_id']).status['state'], 'pending')

    def test_state(self):
        run = self.run_new()
        run.update('running', total=2, completed=1)
        run.update('interrupted')
        run.update('running')
        run.update('completed', completed=2)
        self.assertEqual(run.status['state'], 'completed')
        with self.assertRaises(ValueError): run.update('running')

    def test_invalid_progress(self):
        run = self.run_new()
        run.update('running', total=2)
        with self.assertRaises(ValueError): run.update('completed', completed=1)
        with self.assertRaises(ValueError): run.update('running', completed=3)
        self.assertEqual(run.status['completed'], 0)

    def test_records(self):
        run = self.run_new()
        a = run.save_record('selections', {'ids': [run.candidate_id(1)]})
        b = run.save_record('selections', {})
        self.assertNotEqual(a,b)
        self.assertTrue((run.path/'selections'/(a+'.json')).exists())

    def test_invalid_id(self):
        with self.assertRaises(ValueError): self.project.open_run('../other')

    def test_reference_integrity(self):
        run = self.run_new()
        (run.path/'input/reference.pdb').write_text('changed')
        with self.assertRaises(ValueError): self.project.open_run(run.manifest['run_id'])

    def test_atomic_json(self):
        p = Path(self.tmp.name)/'test.json'
        write_json(p, {'a': 1})
        with self.assertRaises(ValueError): write_json(p, {'a': float('nan')})
        self.assertEqual(read_json(p), {'a': 1})

    def test_cache(self):
        self.assertIs(self.c.residues, self.c.residues)
        with self.assertRaises(TypeError): self.c.residues[ResidueKey('A',10)] = None

    def test_failed_creation_cleanup(self):
        with self.assertRaises(ValueError):
            self.project.create_run(self.c, {'bad': float('nan')}, {})
        self.assertEqual(list((self.project.path/'runs').iterdir()), [])
