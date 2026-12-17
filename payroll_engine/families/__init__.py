"""Scenario families. Each family exposes sample(rng) -> Row; every number comes from the engine."""
from __future__ import annotations

from dataclasses import dataclass, field

from ..render import Answer


@dataclass
class Row:
    family: str
    scope: str                      # switch | exit | ask
    prompt: str
    answer: Answer
    facts: dict                     # what the prompt states, for parse-back
    values: dict                    # headline engine values
    flags: list[str] = field(default_factory=list)      # flag codes raised
    dropped: list[str] = field(default_factory=list)    # facts deliberately left out (ask-don't-guess)
    template: str = ""
    calc: list[str] = field(default_factory=list)      # granular arithmetic trace (payroll_engine/trace.py)

    def to_json(self, seed: int, idx: int, fmt: str = "base") -> dict:
        """fmt: base (house style) | steps (granular trace as the numbered steps) | think (trace as reasoning) |
        working (trace first as **Working**, then **Answer** with the rest of the house style; CLAUDE.md §6)."""
        if fmt == "working" and self.calc:
            saved, self.answer.steps = self.answer.steps, []
            completion = ("**Working**\n" + "\n".join(f"{i}. {l}" for i, l in enumerate(self.calc, 1))
                          + "\n\n**Answer**\n" + self.answer.render())
            self.answer.steps = saved
        elif fmt == "steps" and self.calc:
            saved, self.answer.steps = self.answer.steps, self.calc
            completion = self.answer.render()
            self.answer.steps = saved
        else:
            completion = self.answer.render()
        out = {"prompt": self.prompt, "completion": completion}
        if fmt == "think":
            out["reasoning"] = "\n".join(self.calc)
        return {**out,
                "meta": {"family": self.family, "scope": self.scope, "facts": self.facts, "values": self.values,
                         "flags": self.flags, "dropped": self.dropped, "template": self.template,
                         "engine_numbers": sorted(self.answer.numbers), "seed": seed, "idx": idx, "format": fmt}}
