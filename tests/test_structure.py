import unittest
import tempfile
from pathlib import Path

from core.structure import parse_pdb, load_pdb, fetch_pdb


def atom(serial, name, chain, number, insertion=" "):
    return (
        f"ATOM  {serial:5d}  CA  {name:3s} "
        f"{chain}{number:4d}{insertion}   "
        f"{0.0:8.3f}{0.0:8.3f}{0.0:8.3f}"
        f"{1.0:6.2f}{20.0:6.2f}           C"
    )


PDB = "\n".join([
    atom(1, "ALA", "A", 10),
    atom(2, "ALA", "A", 10),
    atom(3, "GLY", "A", 12),
    atom(4, "HIS", "A", 12, "A"),
    atom(5, "CYS", "B", 1),
    "END",
])


class TestStructure(unittest.TestCase):

    def test_chain_count(self):
        self.assertEqual(len(parse_pdb(PDB).chains), 2)

    def test_sequence(self):
        structure = parse_pdb(PDB)
        self.assertEqual(structure.chains[0].sequence, "AGH")
        self.assertEqual(structure.chains[1].sequence, "C")

    def test_residue_count(self):
        self.assertEqual(parse_pdb(PDB).residue_count, 4)

    def test_residue_mapping(self):
        residues = parse_pdb(PDB).chains[0].residues
        self.assertEqual(residues[1].residue_number, 12)
        self.assertEqual(residues[1].position, 2)
        self.assertEqual(residues[2].insertion_code, "A")
        self.assertEqual(residues[2].position, 3)

    def test_empty_input(self):
        with self.assertRaises(ValueError):
            parse_pdb("")

    def test_invalid_pdb_id(self):
        with self.assertRaises(ValueError):
            fetch_pdb("INVALID")

    def test_local_file(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "test.pdb"
            path.write_text(PDB, encoding="utf-8")
            self.assertEqual(load_pdb(path).residue_count, 4)

    def test_first_model_only(self):
        text = (
            "MODEL        1\n"
            + PDB
            + "\nENDMDL\nMODEL        2\n"
            + atom(6, "VAL", "C", 1)
            + "\nENDMDL"
        )
        self.assertEqual(parse_pdb(text).residue_count, 4)


if __name__ == "__main__":
    unittest.main()
