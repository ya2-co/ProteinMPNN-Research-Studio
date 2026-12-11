"""Single-writer run state and versioned downstream records."""
from pathlib import Path
from hashlib import sha256
from core.storage import read_json, write_json
from core.project import checked_id, new_id, now


class Run:
    TRANSITIONS = {'pending': {'running', 'cancelled'},
                   'running': {'completed', 'failed', 'interrupted', 'cancelled'},
                   'failed': {'running'}, 'interrupted': {'running'},
                   'cancelled': {'running'}, 'completed': set()}

    def __init__(self, path):
        self.path = Path(path)
        self.manifest = read_json(self.path / 'manifest.json')
        if self.manifest['schema_version'] != 1:
            raise ValueError('Unsupported run schema')
        if checked_id(self.manifest['run_id']) != self.path.name:
            raise ValueError('Run identifier mismatch')
        checked_id(self.manifest['project_id'])
        self.verify_reference()
        self.verify_inputs()

    def verify_reference(self):
        text = (self.path / 'input' / 'reference.pdb').read_bytes()
        if sha256(text).hexdigest() != self.manifest['structure_sha256']:
            raise ValueError('Reference structure changed')

    def verify_inputs(self):
        hashes = self.manifest.get('input_hashes')
        if hashes is None:
            return  # Legacy runs: only reference integrity was recorded.
        expected = {'reference.pdb', 'constraints.json', 'parameters.json',
                    'residue_mapping.csv'}
        if not isinstance(hashes, dict) or set(hashes) != expected:
            raise ValueError('Invalid input hash manifest')
        for name, digest in hashes.items():
            if sha256((self.path / 'input' / name).read_bytes()).hexdigest() != digest:
                raise ValueError(f'Run input changed: {name}')

    @property
    def status(self):
        return read_json(self.path / 'status.json')

    def update(self, state, *, completed=None, total=None, error=None):
        old = self.status
        if state == 'running' and old['state'] != 'running':
            self.verify_reference()
            self.verify_inputs()
        if state != old['state'] and state not in self.TRANSITIONS[old['state']]:
            raise ValueError('Invalid state transition')
        if state == old['state'] and state != 'running':
            raise ValueError('Only running state accepts progress updates')
        completed = old['completed'] if completed is None else completed
        total = old['total'] if total is None else total
        if type(completed) is not int or completed < old['completed']:
            raise ValueError('Invalid completed count')
        if total is not None and (type(total) is not int or total < completed):
            raise ValueError('Invalid total count')
        if old['total'] is not None and total != old['total']:
            raise ValueError('Total cannot change')
        if state == 'completed' and (total is None or completed != total):
            raise ValueError('Run is not complete')
        if state == 'failed' and not error:
            raise ValueError('Failure reason required')
        write_json(self.path / 'status.json', dict(state=state, completed=completed,
                   total=total, error=error, updated_at=now()))

    def candidate_id(self, index):
        if type(index) is not int or index < 1:
            raise ValueError('Invalid candidate index')
        return f"{self.manifest['run_id']}:{index}"

    def save_record(self, kind, data):
        if kind not in {'selections', 'prediction_jobs', 'evaluations', 'exports'}:
            raise ValueError('Unknown record type')
        if not isinstance(data, dict):
            raise TypeError('Record must be a dictionary')
        rid = new_id()
        write_json(self.path / kind / (rid + '.json'), dict(schema_version=1,
                   record_id=rid, run_id=self.manifest['run_id'], created_at=now(),
                   data=data))
        return rid
