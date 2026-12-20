import numpy as np
import torch
from torch import nn


class ResidualGridMLP(nn.Module):
    """Residual feed-forward PyTorch network learning load delta over seasonal lag baseline."""

    def __init__(self, in_features: int):
        super().__init__()
        self.net = nn.Sequential(
            nn.Linear(in_features, 96),
            nn.LayerNorm(96),
            nn.SiLU(),
            nn.Dropout(0.1),
            nn.Linear(96, 48),
            nn.LayerNorm(48),
            nn.SiLU(),
            nn.Linear(48, 1),
        )

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return self.net(x)


class PyTorchResidualForecaster:
    """Sklearn-like wrapper around ResidualGridMLP for clean training and recursive 24h forecasting."""

    def __init__(self, epochs: int = 120, lr: float = 0.008):
        self.epochs = epochs
        self.lr = lr
        self.model: ResidualGridMLP | None = None
        self.x_mean: np.ndarray | None = None
        self.x_std: np.ndarray | None = None
        self.r_mean: float = 0.0
        self.r_std: float = 1.0

    def fit(self, x_train: np.ndarray, y_train: np.ndarray, base_train: np.ndarray) -> "PyTorchResidualForecaster":
        torch.manual_seed(42)
        np.random.seed(42)

        self.x_mean = x_train.mean(axis=0, keepdims=True)
        raw_std = x_train.std(axis=0, keepdims=True)
        self.x_std = np.where(raw_std < 1e-6, 1.0, raw_std)

        residual = y_train - base_train
        self.r_mean = float(residual.mean())
        r_std = float(residual.std())
        self.r_std = r_std if r_std > 1e-6 else 1.0

        xt = torch.tensor((x_train - self.x_mean) / self.x_std, dtype=torch.float32)
        rt = torch.tensor(((residual - self.r_mean) / self.r_std).reshape(-1, 1), dtype=torch.float32)

        self.model = ResidualGridMLP(in_features=x_train.shape[1])
        optimizer = torch.optim.AdamW(self.model.parameters(), lr=self.lr, weight_decay=1e-3)
        scheduler = torch.optim.lr_scheduler.CosineAnnealingLR(optimizer, T_max=self.epochs)
        loss_fn = nn.SmoothL1Loss(beta=0.5)

        self.model.train()
        for _ in range(self.epochs):
            optimizer.zero_grad()
            pred = self.model(xt)
            loss = loss_fn(pred, rt)
            loss.backward()
            optimizer.step()
            scheduler.step()

        self.model.eval()
        return self

    def predict(self, x: np.ndarray, base: np.ndarray) -> np.ndarray:
        assert self.model is not None and self.x_mean is not None and self.x_std is not None
        xt = torch.tensor((x - self.x_mean) / self.x_std, dtype=torch.float32)
        with torch.no_grad():
            pred_norm = self.model(xt).numpy().reshape(-1)
        return base + (pred_norm * self.r_std + self.r_mean)
