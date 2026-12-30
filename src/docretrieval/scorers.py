"""One interface for decision models: scorer(text, {key: yes/no question}) -> {key: probability of yes}.

Another decision model, such as OpenAI's, needs only a class with the same __call__.
"""
from __future__ import annotations


class Strands:
    """Strands Decider 2B, local. Reads at most 4,096 tokens, question included."""

    def __init__(self, model="StrandsAgents/strands-decider-2B-hobson-v21"):
        import torch
        from strands_decider.infer import EngineConfig, SystemOneEngine
        from strands_decider.modeling import StrandsDeciderModel
        self.torch, self.engine = torch, SystemOneEngine(StrandsDeciderModel.load(model), EngineConfig(device="cpu", max_batch=16))

    def __call__(self, text, questions):
        from strands_decider.schema import NoulQuestion
        with self.torch.autocast("cpu", dtype=self.torch.bfloat16):
            answers = self.engine.ask(text, {k: NoulQuestion(instructions=q) for k, q in questions.items()}).answers
        return {k: a.noul for k, a in answers.items()}
