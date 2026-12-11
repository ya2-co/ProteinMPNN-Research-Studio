from dataclasses import dataclass, field
from hashlib import sha256
from functools import cached_property
from types import MappingProxyType
from core.storage import read_json, write_json

from core.structure import Structure


@dataclass(frozen=True, order=True)
class ResidueKey:
    chain_id: str
    residue_number: int
    insertion_code: str = ""


@dataclass
class DesignConstraints:
    structure: Structure
    design_chains: set[str] = field(default_factory=set)
    variable: set[ResidueKey] = field(default_factory=set)
    tied_groups: list[tuple[ResidueKey, ...]] = field(
        default_factory=list
    )

    def __setattr__(self, name, value):
        if name == "structure" and "structure" in self.__dict__:
            raise AttributeError("Create new constraints for a different structure")
        super().__setattr__(name, value)

    @cached_property
    def residues(self):
        return MappingProxyType({
            ResidueKey(
                r.chain_id,
                r.residue_number,
                r.insertion_code
            ): r
            for chain in self.structure.chains
            for r in chain.residues
        })

    @cached_property
    def structure_hash(self):
        return sha256(
            self.structure.pdb_text.encode("utf-8")
        ).hexdigest()

    def set_design_chain(self, chain_id, enabled=True):
        if chain_id not in {
            c.chain_id for c in self.structure.chains
        }:
            raise ValueError("Unknown chain")

        if enabled:
            self.design_chains.add(chain_id)
        else:
            self.design_chains.discard(chain_id)
            self.variable = {
                k for k in self.variable
                if k.chain_id != chain_id
            }
            self.tied_groups = [
                g for g in self.tied_groups
                if all(k.chain_id != chain_id for k in g)
            ]

    def set_variable(self, keys, enabled=True):
        keys = set(keys)
        residues = self.residues

        if not keys.issubset(residues):
            raise ValueError("Unknown residue")

        if enabled and any(
            k.chain_id not in self.design_chains
            for k in keys
        ):
            raise ValueError("Chain is not selected for design")

        for group in self.tied_groups:
            if keys.intersection(group):
                keys.update(group)

        if enabled:
            self.variable.update(keys)
        else:
            self.variable.difference_update(keys)

    def set_chain_variable(self, chain_id, enabled=True):
        if chain_id not in {
            c.chain_id for c in self.structure.chains
        }:
            raise ValueError("Unknown chain")

        keys = [
            k for k in self.residues
            if k.chain_id == chain_id
        ]
        self.set_variable(keys, enabled)

    def set_range(self, chain_id, start, end, enabled=True):
        if start > end:
            raise ValueError("Invalid residue range")

        keys = [
            k for k in self.residues
            if k.chain_id == chain_id
            and start <= k.residue_number <= end
        ]

        if not keys:
            raise ValueError("No residues in range")

        self.set_variable(keys, enabled)

    def add_tied_group(self, keys):
        keys = tuple(sorted(set(keys)))
        residues = self.residues

        if len(keys) < 2:
            raise ValueError("At least two residues required")

        if len({k.chain_id for k in keys}) != len(keys):
            raise ValueError("Use one residue per chain")

        if any(k not in residues for k in keys):
            raise ValueError("Unknown residue")

        if any(
            k.chain_id not in self.design_chains
            for k in keys
        ):
            raise ValueError("Chain is not selected for design")

        if len({residues[k].amino_acid for k in keys}) != 1:
            raise ValueError("Reference amino acids differ")

        if any(
            set(keys).intersection(group)
            for group in self.tied_groups
        ):
            raise ValueError("Overlapping tied groups")

        if len({k in self.variable for k in keys}) != 1:
            raise ValueError("Fixed and variable states differ")

        self.tied_groups.append(keys)

    def clear_tied_groups(self):
        self.tied_groups.clear()

    def fixed_positions(self):
        result = {
            chain: [] for chain in sorted(self.design_chains)
        }

        for key, residue in self.residues.items():
            if (
                key.chain_id in self.design_chains
                and key not in self.variable
            ):
                result[key.chain_id].append(residue.position)

        return {
            chain: sorted(positions)
            for chain, positions in result.items()
        }

    def tied_positions(self):
        residues = self.residues

        return [
            {
                key.chain_id: [residues[key].position]
                for key in group
            }
            for group in self.tied_groups
        ]

    def validate(self):
        if not self.design_chains:
            raise ValueError("No design chains selected")

        if not self.variable:
            raise ValueError("No variable residues selected")

        residues = self.residues

        if not self.variable.issubset(residues):
            raise ValueError("Unknown variable residue")

        if any(
            k.chain_id not in self.design_chains
            for k in self.variable
        ):
            raise ValueError("Invalid design chain")

        if not self.design_chains.issubset({c.chain_id for c in self.structure.chains}):
            raise ValueError("Unknown design chain")
        seen = set()
        for group in self.tied_groups:
            if (len(group) < 2 or len({k.chain_id for k in group}) != len(group)
                    or any(k not in residues or k.chain_id not in self.design_chains for k in group)
                    or seen.intersection(group)):
                raise ValueError("Invalid tied group")
            if len({residues[k].amino_acid for k in group}) != 1:
                raise ValueError("Reference amino acids differ")
            if len({k in self.variable for k in group}) != 1:
                raise ValueError("Inconsistent tied group")
            seen.update(group)

    def to_dict(self):
        def encode(key):
            return {
                "chain_id": key.chain_id,
                "residue_number": key.residue_number,
                "insertion_code": key.insertion_code,
            }

        return {
            "schema_version": 1,
            "structure_source": self.structure.source,
            "structure_sha256": self.structure_hash,
            "design_chains": sorted(self.design_chains),
            "variable_residues": [
                encode(k) for k in sorted(self.variable)
            ],
            "tied_groups": [
                [encode(k) for k in group]
                for group in self.tied_groups
            ],
        }

    def save(self, path):
        write_json(path, self.to_dict())

    @classmethod
    def load(cls, structure, path):
        data = read_json(path)

        result = cls(structure)

        if data["schema_version"] != 1:
            raise ValueError("Unsupported schema version")

        if data["structure_sha256"] != result.structure_hash:
            raise ValueError("Structure does not match")

        for chain in data["design_chains"]:
            result.set_design_chain(chain)

        result.set_variable([
            ResidueKey(**item)
            for item in data["variable_residues"]
        ])

        for group in data["tied_groups"]:
            result.add_tied_group([
                ResidueKey(**item) for item in group
            ])

        return result
