import numpy as np
import torch
from torch import nn


class GridLoadMLP(nn.Module):
    """Compact feed-forward PyTorch neural network for hourly grid load forecasting."""

    def __init__(self, in_features: int):
        super().__init__()
        self.net = nn.Sequential(
            nn.Linear(in_features, 64),
            nn.ReLU(),
            nn.Dropout(0.1),
            nn.Linear(64, 32),
            nn.ReLU(),
            nn.Linear(32, 1),
        )

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return self.net(x)


def train_and_predict_pytorch(
    x_train: np.ndarray,
    y_train: np.ndarray,
    x_test: np.ndarray,
    epochs: int = 90,
) -> np.ndarray:
    """Standardize features & target, train GridLoadMLP deterministically on CPU, return MWh predictions."""
    torch.manual_seed(42)
    np.random.seed(42)

    x_mean = x_train.mean(axis=0, keepdims=True)
    x_std = np.where(x_train.std(axis=0, keepdims=True) < 1e-6, 1.0, x_train.std(axis=0, keepdims=True))
    y_mean = float(y_train.mean())
    y_std = float(y_train.std()) if float(y_train.std()) > 1e-6 else 1.0

    xt_train = torch.tensor((x_train - x_mean) / x_std, dtype=torch.float32)
    yt_train = torch.tensor(((y_train - y_mean) / y_std).reshape(-1, 1), dtype=torch.float32)
    xt_test = torch.tensor((x_test - x_mean) / x_std, dtype=torch.float32)

    model = GridLoadMLP(in_features=x_train.shape[1])
    optimizer = torch.optim.Adam(model.parameters(), lr=0.01, weight_decay=1e-4)
    loss_fn = nn.MSELoss()

    model.train()
    for _ in range(epochs):
        optimizer.zero_grad()
        pred = model(xt_train)
        loss = loss_fn(pred, yt_train)
        loss.backward()
        optimizer.step()

    model.eval()
    with torch.no_grad():
        pred_norm = model(xt_test).numpy().reshape(-1)
    return pred_norm * y_std + y_mean
