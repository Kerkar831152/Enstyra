
import torch
import torch.nn as nn


class ItemEncoder(nn.Module):

    def __init__(
        self,
        embedding_dim=1024,
        color_dim=20,
        category_count=13,
        d_model=256,
        dropout=0.1
    ):
        super().__init__()

        self.embedding_norm = nn.LayerNorm(embedding_dim)

        self.embedding_projection = nn.Linear(
            embedding_dim,
            d_model
        )

        self.color_projection = nn.Sequential(
            nn.Linear(color_dim, 64),
            nn.GELU(),
            nn.Linear(64, d_model)
        )

        self.category_embedding = nn.Embedding(
            category_count,
            d_model,
            padding_idx=0
        )

        self.norm = nn.LayerNorm(d_model)
        self.dropout = nn.Dropout(dropout)

    def forward(
        self,
        embeddings,
        colors,
        categories
    ):

        visual = self.embedding_projection(
            self.embedding_norm(embeddings.float())
        )

        color = self.color_projection(colors.float())

        category = self.category_embedding(categories)

        combined = visual + color + category

        return self.dropout(self.norm(combined))


class ContextEncoder(nn.Module):

    def __init__(
        self,
        d_model=256,
        dropout=0.1
    ):
        super().__init__()

        self.context_vocab_sizes = (
            4,   # Gender preference
            16,  # Aesthetic
            12,  # Occasion
            8    # Season
        )

        self.embeddings = nn.ModuleList([
            nn.Embedding(size, d_model)
            for size in self.context_vocab_sizes
        ])

        self.trend_projection = nn.Sequential(
            nn.Linear(8, d_model),
            nn.GELU(),
            nn.Linear(d_model, d_model)
        )

        self.norm = nn.LayerNorm(d_model)
        self.dropout = nn.Dropout(dropout)

    def forward(self, context_ids, trend_features):

        context = torch.zeros(
            context_ids.shape[0],
            self.embeddings[0].embedding_dim,
            device=context_ids.device
        )

        for index, embedding in enumerate(self.embeddings):
            context = context + embedding(
                context_ids[:, index]
            )

        trends = self.trend_projection(
            trend_features.float()
        )

        return self.dropout(
            self.norm(context + trends)
        )


class TransformerBlock(nn.Module):

    def __init__(
        self,
        d_model=256,
        n_heads=8,
        d_ff=512,
        dropout=0.1
    ):
        super().__init__()

        self.norm1 = nn.LayerNorm(d_model)

        self.attention = nn.MultiheadAttention(
            d_model,
            n_heads,
            dropout=dropout,
            batch_first=True
        )

        self.norm2 = nn.LayerNorm(d_model)

        self.feed_forward = nn.Sequential(
            nn.Linear(d_model, d_ff),
            nn.GELU(),
            nn.Dropout(dropout),
            nn.Linear(d_ff, d_model)
        )

        self.dropout = nn.Dropout(dropout)

    def forward(self, x, padding_mask):

        normalized = self.norm1(x)

        attended, weights = self.attention(
            normalized,
            normalized,
            normalized,
            key_padding_mask=padding_mask,
            need_weights=True
        )

        x = x + self.dropout(attended)

        x = x + self.dropout(
            self.feed_forward(self.norm2(x))
        )

        return x, weights


class TrendOutfitRanker(nn.Module):

    def __init__(
        self,
        embedding_dim=1024,
        color_dim=20,
        category_count=13,
        d_model=256,
        n_heads=8,
        n_layers=2,
        d_ff=512,
        dropout=0.1
    ):
        super().__init__()

        self.item_encoder = ItemEncoder(
            embedding_dim=embedding_dim,
            color_dim=color_dim,
            category_count=category_count,
            d_model=d_model,
            dropout=dropout
        )

        self.context_encoder = ContextEncoder(
            d_model=d_model,
            dropout=dropout
        )

        self.outfit_token = nn.Parameter(
            torch.randn(1, 1, d_model) * 0.02
        )

        self.layers = nn.ModuleList([
            TransformerBlock(
                d_model=d_model,
                n_heads=n_heads,
                d_ff=d_ff,
                dropout=dropout
            )
            for _ in range(n_layers)
        ])

        self.norm = nn.LayerNorm(d_model)

        self.scoring_head = nn.Sequential(
            nn.Linear(d_model, 128),
            nn.GELU(),
            nn.Dropout(dropout),
            nn.Linear(128, 1)
        )

    def forward(
        self,
        embeddings,
        colors,
        categories,
        mask,
        context_ids,
        trend_features,
        return_attention=False
    ):

        items = self.item_encoder(
            embeddings,
            colors,
            categories
        )

        context = self.context_encoder(
            context_ids,
            trend_features
        )

        outfit_token = (
            self.outfit_token.expand(
                embeddings.shape[0], -1, -1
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

        for layer in self.layers:

            x, attention_weights = layer(
                x,
                padding_mask
            )

        outfit_representation = self.norm(
            x[:, 0]
        )

        logits = self.scoring_head(
            outfit_representation
        ).squeeze(-1)

        if return_attention:
            return (
                logits,
                attention_weights[:, 0, 1:]
            )

        return logits
