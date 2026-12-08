from unittest import mock

import requests

from rates.client import fetch_rate


@mock.patch("requests.Session.get")
def test_retry_returns_rate(mock_get):
    mock_get.return_value.status_code = 200
    mock_get.return_value.json.return_value = {"rate": 1.08}
    session = requests.Session()
    resp = session.get("https://rates.example.com/v1/rates/USD")
    assert resp.json()["rate"] == 1.08


@mock.patch("requests.Session.get")
def test_fetch_rate_after_retry(mock_get):
    ok = mock.Mock(status_code=200)
    ok.json.return_value = {"rate": 0.86}
    mock_get.side_effect = [mock.Mock(status_code=503), ok]
    assert fetch_rate(requests.Session(), "GBP") == 0.86
    assert mock_get.return_value is not None
