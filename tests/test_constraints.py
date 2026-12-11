import unittest
import tempfile
from pathlib import Path

from core.structure import parse_pdb
from core.constraints import DesignConstraints, ResidueKey
from test_structure import atom


PDB = "\n".join([
    atom(1, "ALA", "A", 10),
    atom(2, "GLY", "A", 12),
    atom(3, "HIS", "A", 12, "A"),
    atom(4, "ALA", "B", 20),
    atom(5, "GLY", "B", 22),
    "END",
])


class TestConstraints(unittest.TestCase):

    def setUp(self):
        self.structure = parse_pdb(PDB)
        self.c = DesignConstraints(self.structure)
        self.c.set_design_chain("A")
        self.c.set_design_chain("B")

    def test_initial_all_fixed(self):
        self.assertEqual(len(self.c.variable), 0)
        self.assertEqual(
            self.c.fixed_positions(),
            {"A": [1, 2, 3], "B": [1, 2]}
        )

    def test_single_variable(self):
        self.c.set_variable([ResidueKey("A", 12, "A")])
        self.assertEqual(
            self.c.fixed_positions()["A"], [1, 2]
        )

    def test_chain_variable(self):
        self.c.set_chain_variable("A")
        self.assertEqual(len(self.c.variable), 3)

    def test_range(self):
        self.c.set_range("A", 12, 12)
        self.assertEqual(len(self.c.variable), 2)

    def test_unknown_residue(self):
        with self.assertRaises(ValueError):
            self.c.set_variable([ResidueKey("A", 999)])

    def test_chain_deselection(self):
        self.c.set_chain_variable("A")
        self.c.set_design_chain("A", False)
        self.assertEqual(len(self.c.variable), 0)

    def test_tied_positions(self):
        self.c.add_tied_group([
            ResidueKey("A", 12),
            ResidueKey("B", 22)
        ])
        self.assertEqual(
            self.c.tied_positions(),
            [{"A": [2], "B": [2]}]
        )

    def test_tied_edit_propagation(self):
        a = ResidueKey("A", 10)
        b = ResidueKey("B", 20)
        self.c.add_tied_group([a, b])
        self.c.set_variable([a])
        self.assertEqual(self.c.variable, {a, b})
        self.c.set_variable([b], False)
        self.assertEqual(len(self.c.variable), 0)

    def test_tied_amino_acid_mismatch(self):
        with self.assertRaises(ValueError):
            self.c.add_tied_group([
                ResidueKey("A", 10),
                ResidueKey("B", 22)
            ])

    def test_no_variable_validation(self):
        with self.assertRaises(ValueError):
            self.c.validate()

    def test_save_and_load(self):
        self.c.set_chain_variable("A")

        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "constraints.json"
            self.c.save(path)

            restored = DesignConstraints.load(
                self.structure, path
            )
            self.assertEqual(
                restored.to_dict(), self.c.to_dict()
            )

    def test_structure_mismatch(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "constraints.json"
            self.c.save(path)

            other = parse_pdb(
                atom(1, "VAL", "C", 1)
            )

            with self.assertRaises(ValueError):
                DesignConstraints.load(other, path)


if __name__ == "__main__":
    unittest.main()
