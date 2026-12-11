"""Validated immutable defaults, separate from immutable research run inputs."""
from dataclasses import dataclass, asdict
from pathlib import Path
from math import isfinite
from core.storage import read_json, write_json


def integer(name, value, low, high):
    if type(value) is not int or not low <= value <= high:
        raise ValueError(f'{name}: expected integer {low}..{high}')


def number(name, value, low, high):
    if type(value) not in (int, float) or not isfinite(value) or not low <= value <= high:
        raise ValueError(f'{name}: expected number {low}..{high}')


def choice(name, value, options):
    if value not in options:
        raise ValueError(f'{name}: unsupported value')


@dataclass(frozen=True)
class MPNNDefaults:
    count: int = 2000
    temperatures: tuple = (0.1,)
    seed: int = 42
    model: str = 'vanilla'
    weight: str = 'v_48_020'
    batch: int = 1
    noise: float = 0.0

    def __post_init__(self):
        integer('count', self.count, 1, 100000)
        integer('seed', self.seed, 1, 2147483647)
        integer('batch', self.batch, 1, self.count)
        if self.count % self.batch:
            raise ValueError('count must be divisible by batch')
        if not isinstance(self.temperatures, (list, tuple)) or not self.temperatures:
            raise ValueError('temperatures must be nonempty')
        for t in self.temperatures:
            number('temperature', t, 0.000001, 10)
        object.__setattr__(self, 'temperatures', tuple(self.temperatures))
        choice('model', self.model, ('vanilla', 'soluble', 'ca_only'))
        if not isinstance(self.weight, str) or not self.weight or not self.weight.isascii() or not all(c.isalnum() or c == '_' for c in self.weight):
            raise ValueError('invalid weight name')
        number('noise', self.noise, 0, 10)

    @property
    def total(self):
        return self.count * len(self.temperatures)


@dataclass(frozen=True)
class AFDefaults:
    model: str = 'auto'
    msa: str = 'uniref_env'
    templates: bool = False
    models: int = 1
    recycles: int = 3
    seed: int = 0
    seeds: int = 1
    relax: int = 0
    pair: str = 'both'
    chunk: int = 10
    rank: str = 'auto'

    def __post_init__(self):
        choice('model', self.model, ('auto', 'monomer', 'multimer'))
        choice('msa', self.msa, ('uniref_env', 'uniref', 'single_sequence'))
        choice('pair', self.pair, ('both', 'paired', 'unpaired'))
        choice('rank', self.rank, ('auto', 'plddt', 'ptm', 'iptm', 'multimer'))
        if type(self.templates) is not bool:
            raise ValueError('templates must be boolean')
        for name, low, high in [('models',1,5), ('recycles',0,100), ('seed',0,2147483647), ('seeds',1,100), ('relax',0,self.models*self.seeds), ('chunk',1,10000)]:
            integer(name, getattr(self,name), low, high)


@dataclass(frozen=True)
class Settings:
    language: str = 'ja'
    project_root: str = str(Path.home() / 'ResearchStudio' / 'projects')
    distro: str = 'Ubuntu'
    mpnn_root: str = '/home/kyokugen/protein-work/ProteinMPNN'
    mpnn_python: str = '/home/kyokugen/protein-work/.venv/bin/python'
    threads: int = 0
    retention: str = 'standard'
    selection_count: int = 200
    mpnn: MPNNDefaults = MPNNDefaults()
    af: AFDefaults = AFDefaults()

    def __post_init__(self):
        choice('language', self.language, ('ja','en'))
        choice('retention', self.retention, ('light','standard','full'))
        integer('threads', self.threads, 0, 1024)
        integer('selection_count', self.selection_count, 1, 100000)
        for name in ('project_root','distro','mpnn_root','mpnn_python'):
            value = getattr(self,name)
            if not isinstance(value,str) or not value.strip() or '\x00' in value:
                raise ValueError(f'{name}: invalid text')
        if not isinstance(self.mpnn, MPNNDefaults) or not isinstance(self.af, AFDefaults):
            raise ValueError('invalid engine defaults')

    def save(self, path):
        write_json(path, {'schema_version':1, **asdict(self)})

    @classmethod
    def load(cls, path):
        if not Path(path).exists():
            return cls()
        data = read_json(path)
        if not isinstance(data,dict) or type(data.get('schema_version')) is not int or data.pop('schema_version') != 1:
            raise ValueError('Unsupported settings schema')
        for key, kind in [('mpnn',MPNNDefaults),('af',AFDefaults)]:
            if key in data:
                data[key] = kind(**data[key])
        return cls(**data)
