"""Tests for optional prefer_ipv4 transport binding on OpenAICompatBrain."""

from __future__ import annotations

import httpx

from localdive.config import resolve_decider
from localdive.providers import OpenAICompatBrain, make_brain


def test_make_brain_binds_ipv4_transport_when_prefer_ipv4_enabled() -> None:
    brain = make_brain(
        {
            "runtime": "openai",
            "base_url": "https://api.example.test/v1",
            "model": "vision-model",
            "prefer_ipv4": True,
        },
        role="brain",
    )
    assert isinstance(brain, OpenAICompatBrain)
    transport = brain._client._transport
    assert isinstance(transport, httpx.HTTPTransport)
    assert transport._pool._local_address == "0.0.0.0"


def test_make_brain_leaves_default_transport_when_prefer_ipv4_unset() -> None:
    brain = make_brain(
        {
            "runtime": "openai",
            "base_url": "https://api.example.test/v1",
            "model": "vision-model",
        },
        role="brain",
    )
    assert isinstance(brain, OpenAICompatBrain)
    transport = brain._client._transport
    assert isinstance(transport, httpx.HTTPTransport)
    assert transport._pool._local_address is None


def test_resolve_decider_inherits_prefer_ipv4_from_brain() -> None:
    config = {
        "brain": {
            "runtime": "openai",
            "base_url": "https://api.example.test/v1",
            "model": "vision-model",
            "prefer_ipv4": True,
        },
        "decider": {},
    }
    decider = resolve_decider(config)
    assert decider["prefer_ipv4"] is True
