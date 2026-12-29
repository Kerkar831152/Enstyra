import torch
import torch.nn as nn

from app.ml.trend_recommendation.model import TrendOutfitRanker


class EnstyraModelV2(nn.Module):

    def __init__(self):
        super().__init__()

        self.base = TrendOutfitRanker(
            embedding_dim=1024,
            color_dim=20,
            category_count=13,
            d_model=256,
            n_heads=8,
            n_layers=2,
            d_ff=512,
            dropout=0.1
        )

        self.iqon_visual_norm = nn.LayerNorm(512)
        self.iqon_visual_projection = nn.Linear(512, 256)
        self.iqon_category_embedding = nn.Embedding(
            9,
            256,
            padding_idx=0
        )

    def _score_encoded_items(
        self,
        items,
        mask,
        context_ids,
        trend_features
    ):
        context = self.base.context_encoder(
            context_ids,
            trend_features
        )

        outfit_token = (
            self.base.outfit_token.expand(
                items.shape[0], -1, -1
            )
            + context.unsqueeze(1)
        )

        x = torch.cat(
            [outfit_token, items],
            dim=1
        )

        token_mask = torch.ones_like(mask[:, :1])

        padding_mask = ~torch.cat(
            [token_mask, mask.bool()],
            dim=1
        )

        attention_weights = None

        for layer in self.base.layers:
            x, attention_weights = layer(
                x,
                padding_mask
            )

        outfit_representation = self.base.norm(x[:, 0])

        logits = self.base.scoring_head(
            outfit_representation
        ).squeeze(-1)

        return logits, attention_weights

    def forward_iqon(
        self,
        embeddings,
        colors,
        categories,
        mask,
        context_ids,
        trend_features,
        return_attention=False
    ):
        visual = self.iqon_visual_projection(
            self.iqon_visual_norm(embeddings.float())
        )

        color = self.base.item_encoder.color_projection(
            colors.float()
        )

        category = self.iqon_category_embedding(
            categories.long()
        )

        items = self.base.item_encoder.dropout(
            self.base.item_encoder.norm(
                visual + color + category
            )
        )

        logits, attention = self._score_encoded_items(
            items,
            mask,
            context_ids,
            trend_features
        )

        if return_attention:
            return logits, attention[:, 0, 1:]

        return logits

    def forward_polyvore(
        self,
        embeddings,
        colors,
        categories,
        mask,
        context_ids,
        trend_features,
        return_attention=False
    ):
        return self.base(
            embeddings,
            colors,
            categories,
            mask,
            context_ids,
            trend_features,
            return_attention=return_attention
        )
