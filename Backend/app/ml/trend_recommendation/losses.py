
import torch
import torch.nn.functional as F


def pairwise_ranking_loss(
    positive_scores: torch.Tensor,
    negative_scores: torch.Tensor
) -> torch.Tensor:

    if positive_scores.shape != negative_scores.shape:
        raise ValueError(
            "Positive and negative scores must have matching shapes."
        )

    if positive_scores.ndim != 1:
        raise ValueError(
            "Scores must be one-dimensional tensors."
        )

    if positive_scores.numel() == 0:
        raise ValueError(
            "Ranking loss requires at least one training example."
        )

    loss = F.softplus(
        negative_scores - positive_scores
    )

    return loss.mean()
