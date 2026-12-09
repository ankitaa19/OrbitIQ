"""Small explicitly reviewed cosine-triplet objective for Sentence Transformer tuning."""
import torch.nn.functional as F


def cosine_triplet_margin_loss(anchor, positive, negative, margin: float = 0.2):
    positive_similarity = F.cosine_similarity(anchor, positive, dim=-1)
    negative_similarity = F.cosine_similarity(anchor, negative, dim=-1)
    return F.relu(margin + negative_similarity - positive_similarity).mean()
