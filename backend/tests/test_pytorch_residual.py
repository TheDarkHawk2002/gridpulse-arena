"""Unit tests for the Wide & Deep Gated Residual PyTorch Network, device auto-detection, and checkpoints."""

import numpy as np
import torch

from app.ml.pytorch_model import (
    DeepResidualGridNet,
    PyTorchResidualForecaster,
    get_best_torch_device,
)


def test_device_autodetection_returns_valid_torch_device():
    dev, label = get_best_torch_device(prefer_gpu=False)
    assert dev.type == "cpu"
    assert "CPU" in label


def test_deep_residual_net_forward_shape_and_skip_gradients():
    net = DeepResidualGridNet(in_features=28, d_model=64, num_blocks=3, dropout=0.1)
    x = torch.randn(16, 28, requires_grad=True)
    out = net(x)
    assert out.shape == (16, 1)
    out.sum().backward()
    # Both deep gated blocks and wide linear skip must receive gradients
    assert net.linear_skip.weight.grad is not None
    assert float(net.linear_skip.weight.grad.abs().sum().item()) > 0.0
    assert net.blocks[0].layer_scale.grad is not None


def test_forecaster_fit_uncertainty_and_checkpoint_roundtrip(tmp_path):
    rng = np.random.default_rng(7)
    n = 200
    x = rng.normal(size=(n, 12))
    base = np.full(n, 50000.0)
    # True residual has linear + non-linear component
    y = base + 1200.0 * x[:, 0] - 800.0 * np.sin(x[:, 1]) + rng.normal(0, 80, size=n)

    model = PyTorchResidualForecaster(
        epochs=45,
        lr=0.01,
        d_model=32,
        num_blocks=2,
        n_seeds=2,
        prefer_gpu=False,
    ).fit(x[:160], y[:160], base[:160])

    preds, stds = model.predict_with_std(x[160:], base[160:])
    assert preds.shape == (40,)
    assert stds.shape == (40,)
    assert np.all(stds >= 0.0)
    # Must beat constant zero-residual baseline comfortably
    mae_model = float(np.mean(np.abs(y[160:] - preds)))
    mae_base = float(np.mean(np.abs(y[160:] - base[160:])))
    assert mae_model < mae_base * 0.5

    ckpt = tmp_path / "test_resnet.pt"
    model.save_checkpoint(ckpt)
    reloaded = PyTorchResidualForecaster.load_checkpoint(ckpt)
    reloaded_preds = reloaded.predict(x[160:], base[160:])
    assert np.allclose(preds, reloaded_preds, atol=1e-4)
