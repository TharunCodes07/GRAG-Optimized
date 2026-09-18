"""Shared leakage-safe graph training utilities used by CLI and notebooks."""

from __future__ import annotations
from collections import defaultdict
import numpy as np
import torch
import torch.nn.functional as F


class FilteredTailSampler:
    def __init__(self, triples, num_nodes: int):
        self.num_nodes = num_nodes
        self.known = defaultdict(set)
        self.relation_tails = defaultdict(set)
        for source, target, relation in triples:
            self.known[(source, relation)].add(target)
            self.relation_tails[relation].add(target)
        self.relation_tails = {
            r: np.asarray(sorted(v)) for r, v in self.relation_tails.items()
        }

    def sample(self, source, relation, count, rng, *, typed=False):
        forbidden = self.known.get((int(source), int(relation)), set())
        pool = self.relation_tails.get(int(relation)) if typed else None
        pool_size = len(pool) if pool is not None else self.num_nodes
        available_count = pool_size - (
            sum(int(n) in forbidden for n in pool)
            if pool is not None and pool_size < 64
            else len(forbidden)
        )
        # For typed pools, all forbidden targets belong to this relation's tail set.
        if available_count <= 0:
            if typed:
                return self.sample(source, relation, count, rng, typed=False)
            return []
        count = min(count, available_count)
        if available_count < count * 4:
            candidates = pool if pool is not None else range(self.num_nodes)
            available = [int(n) for n in candidates if int(n) not in forbidden]
            return rng.choice(available, size=count, replace=False).tolist()
        chosen = set()
        result = []
        while len(result) < count:
            indices = rng.integers(0, pool_size, size=max(4, 2 * (count - len(result))))
            draws = pool[indices] if pool is not None else indices
            for draw in draws:
                node = int(draw)
                if node not in forbidden and node not in chosen:
                    chosen.add(node)
                    result.append(node)
                    if len(result) == count:
                        break
        return result

    def training_targets(self, triples, seed):
        rng = np.random.default_rng(seed)
        targets = []
        for source, _, relation in triples:
            candidates = self.sample(source, relation, 1, rng, typed=True)
            targets.append(candidates[0] if candidates else -1)
        return np.asarray(targets, dtype="int64")


def graph_loss(model, embeddings, rows, negatives):
    valid = negatives >= 0
    rows, negatives = rows[valid], negatives[valid]
    if not len(rows):
        raise ValueError("No valid negative facts exist for training")
    left, right, relation = rows.T
    positive = model.score_triples(embeddings, left, relation, right)
    negative = model.score_triples(embeddings, left, relation, negatives)
    return F.binary_cross_entropy_with_logits(
        torch.cat((positive, negative)),
        torch.cat((torch.ones_like(positive), torch.zeros_like(negative))),
    )


@torch.no_grad()
def sampled_tail_metrics(
    model, embeddings, triples, sampler, *, max_examples=1000, negatives=99, seed=43
):
    rng = np.random.default_rng(seed)
    ranks = []
    candidate_counts = []
    for source, target, relation in triples[:max_examples]:
        tails = sampler.sample(source, relation, negatives, rng)
        candidates = torch.tensor([target, *tails], device=embeddings.device)
        scores = model.score_triples(
            embeddings,
            torch.full_like(candidates, source),
            torch.full_like(candidates, relation),
            candidates,
        )
        # Average tie rank; candidates are unique and known true tails filtered.
        rank = (
            1
            + float((scores[1:] > scores[0]).sum())
            + 0.5 * float((scores[1:] == scores[0]).sum())
        )
        ranks.append(rank)
        candidate_counts.append(len(candidates))
    values = np.asarray(ranks)
    return {
        "sampled_tail_mrr": float(np.mean(1 / values)),
        "sampled_tail_hits_at_1": float(np.mean(values <= 1)),
        "sampled_tail_hits_at_3": float(np.mean(values <= 3)),
        "sampled_tail_hits_at_10": float(np.mean(values <= 10)),
        "ranking_examples": len(values),
        "mean_candidates": float(np.mean(candidate_counts)),
    }
