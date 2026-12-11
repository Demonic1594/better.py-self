"""
The fork's distribution is better.py-self, not upstream's discord.py-self.

``python -m discord -v`` looked up only ``discord.py-self`` on development
versions, so it raised PackageNotFoundError when that distribution was not
installed (a source checkout, or this fork under its own name). It now
reports whichever of the two names it finds, and warns when both are
installed, since both provide the ``discord`` package.
"""

from __future__ import annotations

import importlib.metadata
import re
import sys
from pathlib import Path

import pytest

import discord
import discord.__main__ as cli

ROOT = Path(__file__).resolve().parent.parent

if sys.version_info >= (3, 11):
    import tomllib
else:  # pragma: no cover - 3.10 has no tomllib
    tomllib = None


def _fake_versions(monkeypatch, installed):
    def version(name):
        if name in installed:
            return installed[name]
        raise importlib.metadata.PackageNotFoundError(name)

    monkeypatch.setattr(cli.importlib.metadata, 'version', version)


@pytest.fixture
def dev_version(monkeypatch):
    monkeypatch.setattr(discord, 'version_info', discord.version_info._replace(releaselevel='alpha'))


def test_version_on_a_source_checkout_does_not_raise(monkeypatch, capsys, dev_version):
    _fake_versions(monkeypatch, {})
    cli.show_version()
    out = capsys.readouterr().out
    assert 'metadata' not in out
    assert 'warning' not in out


def test_version_reports_this_forks_distribution(monkeypatch, capsys, dev_version):
    _fake_versions(monkeypatch, {'better.py-self': '2.3.6a1'})
    cli.show_version()
    out = capsys.readouterr().out
    assert 'better.py-self metadata: v2.3.6a1' in out
    assert 'warning' not in out


def test_version_warns_when_upstream_is_installed_too(monkeypatch, capsys):
    _fake_versions(monkeypatch, {'better.py-self': '2.3.6', 'discord.py-self': '2.2.0'})
    cli.show_version()
    out = capsys.readouterr().out
    assert 'warning: better.py-self and discord.py-self are both installed' in out


@pytest.mark.skipif(tomllib is None, reason='tomllib needs Python 3.11')
def test_release_workflow_builds_the_distribution_named_in_pyproject():
    name = tomllib.loads((ROOT / 'pyproject.toml').read_text(encoding='utf-8'))['project']['name']
    assert name == 'better.py-self'
    # Wheel and sdist file names use the normalized name (PEP 427/625)
    prefix = re.sub(r'[-_.]+', '_', name).lower()
    workflow = (ROOT / '.github' / 'workflows' / 'release.yml').read_text(encoding='utf-8')
    files = set(re.findall(r'dist/([a-z_]+)-\$VERSION', workflow))
    assert files == {prefix}


def test_library_title_is_this_forks_name():
    assert discord.__title__ == 'better.py-self'


def test_cli_help_names_this_fork(monkeypatch, capsys):
    monkeypatch.setattr(sys, 'argv', ['discord', '--help'])
    with pytest.raises(SystemExit):
        cli.parse_args()
    out = capsys.readouterr().out
    assert 'Tools for helping with better.py-self' in out
