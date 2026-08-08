from pathlib import Path
import json
import logging

import pytest
import torch
from streamlit.testing.v1 import AppTest
from unittest.mock import patch, Mock
from requests import Timeout

from utils import data_loader, logger, visualization


def test_local_files(tmp_path):
    path = tmp_path / "notes.json"
    with pytest.raises(FileNotFoundError):
        data_loader.load_vulnerability_data(path)
    path.write_text("[")
    with pytest.raises(json.JSONDecodeError):
        data_loader.load_vulnerability_data(path)
    data = [{"title": "révision"}]
    data_loader.save_results(data, path)
    assert data_loader.load_vulnerability_data(path) == data
    assert logger.get_logger("test") is logging.getLogger("test")
    image = tmp_path / "plot.png"
    visualization.plot_rewards([0, 0.5, -1], image)
    assert image.read_bytes().startswith(b"\x89PNG")


def test_tensor_roundtrip(tmp_path):
    # This checks the CPU math and serialization stack independently of any policy.
    def fit():
        torch.manual_seed(123)
        layer = torch.nn.Linear(2, 1)
        x = torch.randn(8, 2)
        optimizer = torch.optim.SGD(layer.parameters(), lr=0.02)
        loss = (layer(x) - x.sum(1, keepdim=True)).square().mean()
        assert torch.isfinite(loss)
        loss.backward()
        optimizer.step()
        return layer, x

    layer, x = fit()
    other, _ = fit()
    assert torch.equal(layer(x), other(x))
    file = tmp_path / "weights.pt"
    torch.save(layer.state_dict(), file)
    copy = torch.nn.Linear(2, 1)
    copy.load_state_dict(torch.load(file, weights_only=True))
    assert torch.equal(layer(x), copy(x))


def test_monitor(monkeypatch):
    monkeypatch.setenv("API_BASE_URL", "http://127.0.0.1:5151")
    ok = Mock(status_code=200)
    ok.json.return_value = {"status":"healthy","mode":"records","version":"test-version"}
    with patch("requests.get", side_effect=[ok, Timeout(), Mock(status_code=503)]) as probe:
        view = AppTest.from_file(str(Path("dashboard.py").resolve())).run(timeout=20)
        assert not view.exception and view.success and view.metric[0].value == "test-version"
        assert probe.call_args.args == ("http://127.0.0.1:5151/health",)
        for _ in range(2):
            view.button[0].click().run()
            assert not view.exception and view.error and not view.metric
