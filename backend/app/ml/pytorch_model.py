"""Wide & Deep Residual PyTorch Network for German Grid Load Forecasting.

Architecture & Training:
- True Pre-Norm Residual Blocks with LayerScale skip connections: h = h + gamma * F(LN(h))
- Wide & Deep linear skip path (combines Ridge stability with deep non-linear capacity)
- Multi-seed deep ensemble bagging (5 seeds) for low variance & epistemic uncertainty
- SmoothL1 (Huber) loss + AdamW (foreach=False for AMD DirectML compatibility) + CosineAnnealingLR
- Automatic accelerator selection: NVIDIA CUDA -> AMD/Windows DirectML -> Apple MPS -> CPU
"""

from __future__ import annotations

from pathlib import Path
import time

import numpy as np
import torch
from torch import nn


def get_best_torch_device(prefer_gpu: bool = True) -> tuple[torch.device, str]:
    """Auto-detect the best available PyTorch accelerator (CUDA -> DirectML -> MPS -> CPU)."""
    if prefer_gpu:
        if torch.cuda.is_available():
            return torch.device("cuda"), f"CUDA ({torch.cuda.get_device_name(0)})"
        try:
            import torch_directml  # type: ignore

            dml_dev = torch_directml.device()
            try:
                name = torch_directml.device_name(0).strip()
            except Exception:
                name = "DirectML GPU"
            return dml_dev, f"DirectML ({name})"
        except ImportError:
            pass
        if hasattr(torch.backends, "mps") and torch.backends.mps.is_available():
            return torch.device("mps"), "Apple MPS"
    return torch.device("cpu"), "CPU"


class ResidualBlock(nn.Module):
    """Pre-Norm Residual Block with learnable LayerScale skip connection."""

    def __init__(self, d_model: int, dropout: float = 0.12):
        super().__init__()
        self.block = nn.Sequential(
            nn.LayerNorm(d_model),
            nn.Linear(d_model, d_model),
            nn.SiLU(),
            nn.Dropout(dropout),
            nn.Linear(d_model, d_model),
        )
        self.layer_scale = nn.Parameter(torch.full((d_model,), 0.2))

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return x + self.layer_scale * self.block(x)


class DeepResidualGridNet(nn.Module):
    """Wide & Deep Residual Network learning hourly load deltas over a seasonal lag baseline."""

    def __init__(self, in_features: int, d_model: int = 96, num_blocks: int = 2, dropout: float = 0.12):
        super().__init__()
        self.in_features = in_features
        self.d_model = d_model
        self.num_blocks = num_blocks
        self.dropout = dropout

        self.input_proj = nn.Sequential(
            nn.Linear(in_features, d_model),
            nn.LayerNorm(d_model),
            nn.SiLU(),
        )
        self.blocks = nn.ModuleList([ResidualBlock(d_model, dropout) for _ in range(num_blocks)])
        self.head = nn.Sequential(
            nn.LayerNorm(d_model),
            nn.Linear(d_model, 1),
        )
        # Wide linear skip path: preserves strong linear lag/calendar relationships directly
        self.linear_skip = nn.Linear(in_features, 1)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        h = self.input_proj(x)
        for block in self.blocks:
            h = block(h)
        return self.head(h) + self.linear_skip(x)


# Backwards-compatible alias
ResidualGridMLP = DeepResidualGridNet


class PyTorchResidualForecaster:
    """Multi-seed bagged Wide & Deep Residual Forecaster with GPU/DirectML auto-acceleration."""

    def __init__(
        self,
        epochs: int = 160,
        lr: float = 0.006,
        d_model: int = 96,
        num_blocks: int = 2,
        dropout: float = 0.12,
        n_seeds: int = 5,
        weight_decay: float = 2e-3,
        prefer_gpu: bool = True,
    ):
        self.epochs = epochs
        self.lr = lr
        self.d_model = d_model
        self.num_blocks = num_blocks
        self.dropout = dropout
        self.n_seeds = n_seeds
        self.weight_decay = weight_decay
        self.prefer_gpu = prefer_gpu

        self.models: list[DeepResidualGridNet] = []
        self.model: DeepResidualGridNet | None = None
        self.x_mean: np.ndarray | None = None
        self.x_std: np.ndarray | None = None
        self.r_mean: float = 0.0
        self.r_std: float = 1.0
        self.device_label: str = "CPU"
        self.train_duration_ms: int = 0

    def _fit_single_seed(
        self,
        xt: torch.Tensor,
        rt: torch.Tensor,
        in_features: int,
        seed: int,
        device: torch.device,
    ) -> DeepResidualGridNet:
        torch.manual_seed(seed)
        np.random.seed(seed)

        net = DeepResidualGridNet(
            in_features=in_features,
            d_model=self.d_model,
            num_blocks=self.num_blocks,
            dropout=self.dropout,
        ).to(device)

        # foreach=False ensures 100% compatibility on AMD DirectML as well as CUDA & CPU
        optimizer = torch.optim.AdamW(
            net.parameters(), lr=self.lr, weight_decay=self.weight_decay, foreach=False
        )
        scheduler = torch.optim.lr_scheduler.CosineAnnealingLR(optimizer, T_max=self.epochs, eta_min=1e-4)
        loss_fn = nn.SmoothL1Loss(beta=0.4)

        net.train()
        for _ in range(self.epochs):
            optimizer.zero_grad()
            pred = net(xt)
            loss = loss_fn(pred, rt)
            loss.backward()
            torch.nn.utils.clip_grad_norm_(net.parameters(), max_norm=1.0)
            optimizer.step()
            scheduler.step()

        net.to(torch.device("cpu"))
        net.eval()
        return net

    def fit(self, x_train: np.ndarray, y_train: np.ndarray, base_train: np.ndarray) -> "PyTorchResidualForecaster":
        t0 = time.perf_counter()
        device, self.device_label = get_best_torch_device(prefer_gpu=self.prefer_gpu)

        self.x_mean = x_train.mean(axis=0, keepdims=True)
        raw_std = x_train.std(axis=0, keepdims=True)
        self.x_std = np.where(raw_std < 1e-6, 1.0, raw_std)

        residual = y_train - base_train
        self.r_mean = float(residual.mean())
        r_std = float(residual.std())
        self.r_std = r_std if r_std > 1e-6 else 1.0

        xt = torch.tensor(((x_train - self.x_mean) / self.x_std).astype(np.float32), device=device)
        rt = torch.tensor(
            ((residual - self.r_mean) / self.r_std).reshape(-1, 1).astype(np.float32), device=device
        )

        self.models = [
            self._fit_single_seed(xt, rt, x_train.shape[1], seed=42 + s * 13, device=device)
            for s in range(self.n_seeds)
        ]
        self.model = self.models[0]
        self.train_duration_ms = int((time.perf_counter() - t0) * 1000)
        return self

    def predict_with_std(self, x: np.ndarray, base: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        assert self.models and self.x_mean is not None and self.x_std is not None
        xt = torch.tensor(((x - self.x_mean) / self.x_std).astype(np.float32), dtype=torch.float32)
        preds = []
        with torch.no_grad():
            for net in self.models:
                pred_norm = net(xt).cpu().numpy().reshape(-1)
                preds.append(base + (pred_norm * self.r_std + self.r_mean))
        stacked = np.vstack(preds)
        return stacked.mean(axis=0), stacked.std(axis=0)

    def predict(self, x: np.ndarray, base: np.ndarray) -> np.ndarray:
        mean_pred, _ = self.predict_with_std(x, base)
        return mean_pred

    def save_checkpoint(self, path: str | Path) -> None:
        assert self.models and self.x_mean is not None and self.x_std is not None
        target = Path(path)
        target.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "in_features": self.models[0].in_features,
            "d_model": self.d_model,
            "num_blocks": self.num_blocks,
            "dropout": self.dropout,
            "x_mean": self.x_mean,
            "x_std": self.x_std,
            "r_mean": self.r_mean,
            "r_std": self.r_std,
            "device_label": self.device_label,
            "state_dicts": [m.state_dict() for m in self.models],
        }
        torch.save(payload, target)

    @classmethod
    def load_checkpoint(cls, path: str | Path) -> "PyTorchResidualForecaster":
        payload = torch.load(path, map_location="cpu", weights_only=False)
        inst = cls(
            d_model=payload["d_model"],
            num_blocks=payload["num_blocks"],
            dropout=payload["dropout"],
            n_seeds=len(payload["state_dicts"]),
        )
        inst.x_mean = payload["x_mean"]
        inst.x_std = payload["x_std"]
        inst.r_mean = float(payload["r_mean"])
        inst.r_std = float(payload["r_std"])
        inst.device_label = str(payload.get("device_label", "CPU"))
        inst.models = []
        for sd in payload["state_dicts"]:
            net = DeepResidualGridNet(
                in_features=payload["in_features"],
                d_model=payload["d_model"],
                num_blocks=payload["num_blocks"],
                dropout=payload["dropout"],
            )
            net.load_state_dict(sd)
            net.eval()
            inst.models.append(net)
        inst.model = inst.models[0]
        return inst
