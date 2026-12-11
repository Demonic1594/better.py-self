"""
Shared pytest hooks.

Tests run offline (see .github/CONTRIBUTING.md). The few that reach real
services are marked ``network`` and are skipped unless ``--run-network`` is
given; one CI leg runs them.
"""

from __future__ import annotations

import pytest


def pytest_addoption(parser: pytest.Parser) -> None:
    parser.addoption(
        '--run-network',
        action='store_true',
        default=False,
        help='also run the tests marked network, which reach discord.com and Google',
    )


def pytest_collection_modifyitems(config: pytest.Config, items: list[pytest.Item]) -> None:
    if config.getoption('--run-network'):
        return
    skip = pytest.mark.skip(reason='reaches the network; pass --run-network to run it')
    for item in items:
        if 'network' in item.keywords:
            item.add_marker(skip)
