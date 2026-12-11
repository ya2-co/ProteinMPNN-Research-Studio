"""Project and immutable run inputs; no GUI or engine dependencies."""
import csv
import io
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4, UUID
from hashlib import sha256
from shutil import rmtree
from core.storage import read_json, write_json, write_text


def now():
    return datetime.now(timezone.utc).isoformat()


def new_id():
    return uuid4().hex


def checked_id(value):
    if not isinstance(value, str) or UUID(value).hex != value:
        raise ValueError('Invalid identifier')
    return value


class Project:
    def __init__(self, path):
        self.path = Path(path)
        self.metadata = read_json(self.path / 'project.json')
        if self.metadata['schema_version'] != 1:
            raise ValueError('Unsupported project schema')
        if checked_id(self.metadata['project_id']) != self.path.name:
            raise ValueError('Project identifier mismatch')

    @classmethod
    def create(cls, root, name):
        if not isinstance(name, str) or not name.strip():
            raise ValueError('Project name is required')
        pid = new_id()
        path = Path(root) / pid
        path.mkdir(parents=True)
        try:
            write_json(path / 'project.json', dict(schema_version=1,
                       project_id=pid, name=name.strip(), created_at=now()))
            (path / 'runs').mkdir()
        except Exception:
            rmtree(path)
            raise
        return cls(path)

    def create_run(self, constraints, parameters, engine_info):
        from core.run_manager import Run
        constraints.validate()
        if not isinstance(parameters, dict) or not isinstance(engine_info, dict):
            raise TypeError('Parameters and engine information must be dictionaries')
        rid = new_id()
        path = self.path / 'runs' / rid
        path.mkdir()
        try:
            write_text(path / 'input' / 'reference.pdb', constraints.structure.pdb_text)
            write_json(path / 'input' / 'constraints.json', constraints.to_dict())
            write_json(path / 'input' / 'parameters.json', parameters)
            buf = io.StringIO(newline='')
            writer = csv.writer(buf, lineterminator='\n')
            writer.writerow(['chain_id', 'residue_number', 'insertion_code',
                             'amino_acid', 'observed_position'])
            for chain in constraints.structure.chains:
                for r in chain.residues:
                    writer.writerow([r.chain_id, r.residue_number, r.insertion_code,
                                     r.amino_acid, r.position])
            write_text(path / 'input' / 'residue_mapping.csv', buf.getvalue())
            input_hashes = {p.name: sha256(p.read_bytes()).hexdigest()
                            for p in (path / 'input').iterdir()}
            write_json(path / 'manifest.json', dict(schema_version=1, run_id=rid,
                       project_id=self.metadata['project_id'], created_at=now(),
                       structure_sha256=constraints.structure_hash, engine=engine_info,
                       input_hashes=input_hashes))
            write_json(path / 'status.json', dict(state='pending', updated_at=now(),
                       completed=0, total=None, error=None))
        except Exception:
            rmtree(path)
            raise
        return Run(path)

    def open_run(self, run_id):
        from core.run_manager import Run
        run = Run(self.path / 'runs' / checked_id(run_id))
        if run.manifest['project_id'] != self.metadata['project_id']:
            raise ValueError('Run belongs to another project')
        return run
