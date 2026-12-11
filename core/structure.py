from dataclasses import dataclass
from pathlib import Path
from urllib.request import urlopen
import re


AA3_TO_1 = dict(zip(
    "ALA CYS ASP GLU PHE GLY HIS ILE LYS LEU MET ASN PRO GLN ARG SER THR VAL TRP TYR".split(),
    "ACDEFGHIKLMNPQRSTVWY"
))


@dataclass(frozen=True)
class Residue:
    chain_id: str
    residue_number: int
    insertion_code: str
    name: str
    amino_acid: str
    position: int


@dataclass(frozen=True)
class Chain:
    chain_id: str
    residues: tuple[Residue, ...]

    @property
    def sequence(self) -> str:
        return "".join(r.amino_acid for r in self.residues)

    @property
    def length(self) -> int:
        return len(self.residues)


@dataclass(frozen=True)
class Structure:
    source: str
    pdb_text: str
    chains: tuple[Chain, ...]

    @property
    def residue_count(self) -> int:
        return sum(chain.length for chain in self.chains)


def parse_pdb(text: str, source: str = "unknown") -> Structure:
    chains = {}
    seen = {}

    for line in text.splitlines():
        if line.startswith("ENDMDL"):
            break

        if not line.startswith("ATOM  "):
            continue

        if len(line) < 54:
            raise ValueError("Malformed ATOM record")

        name = line[17:20].strip()

        if name not in AA3_TO_1:
            raise ValueError(f"Unsupported residue: {name}")

        chain_id = line[21].strip()
        number = int(line[22:26])
        insertion = line[26].strip()

        key = (chain_id, number, insertion)

        if key in seen:
            if seen[key] != name:
                raise ValueError(f"Conflicting residue: {key}")
            continue

        seen[key] = name
        residues = chains.setdefault(chain_id, [])

        residues.append(
            Residue(
                chain_id=chain_id,
                residue_number=number,
                insertion_code=insertion,
                name=name,
                amino_acid=AA3_TO_1[name],
                position=len(residues) + 1,
            )
        )

    if not chains:
        raise ValueError("No supported protein residues found")

    return Structure(
        source=source,
        pdb_text=text,
        chains=tuple(
            Chain(chain_id, tuple(residues))
            for chain_id, residues in chains.items()
        ),
    )


def load_pdb(path: str | Path) -> Structure:
    path = Path(path)

    if not path.is_file():
        raise FileNotFoundError(path)

    text = path.read_text(encoding="utf-8")

    return parse_pdb(text, str(path.resolve()))


def fetch_pdb(pdb_id: str) -> Structure:
    pdb_id = pdb_id.strip().upper()

    if not re.fullmatch(r"[0-9][A-Z0-9]{3}", pdb_id):
        raise ValueError("Invalid PDB ID")

    url = f"https://files.rcsb.org/download/{pdb_id}.pdb"

    with urlopen(url, timeout=30) as response:
        text = response.read().decode("utf-8")

    return parse_pdb(text, pdb_id)
