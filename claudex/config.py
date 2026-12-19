"""Paths, .env loading, and the model registry."""

from __future__ import annotations

import os
import shutil
import sys
from dataclasses import dataclass, field
from pathlib import Path

from .util import read_json

PKG_ROOT = Path(__file__).resolve().parent

# True inside the packaged desktop app (PyInstaller sets sys.frozen).
FROZEN = bool(getattr(sys, "frozen", False))

# Read-only files that ship with ClaudeX (config/). In the packaged app they
# live in the folder PyInstaller unpacks to, which is deleted on exit, so
# nothing may be written there.
BUNDLE_ROOT = Path(getattr(sys, "_MEIPASS", PKG_ROOT.parent))


def _home() -> Path:
    """Where runs/, .cache/ and .env live: writable, and kept between launches.

    CLAUDEX_HOME wins when set. The packaged app defaults to ~/ClaudeX; a
    checkout keeps using the repo itself, as it always has.
    """
    env = os.environ.get("CLAUDEX_HOME", "").strip()
    if env:
        return Path(env).expanduser().resolve()
    if FROZEN:
        return Path.home() / "ClaudeX"
    return PKG_ROOT.parent


PROJECT_ROOT = _home()


def _config_dir() -> Path:
    """A config/ folder in the home overrides the shipped one (to edit models.json)."""
    own = PROJECT_ROOT / "config"
    return own if (own / "models.json").exists() else BUNDLE_ROOT / "config"


def load_dotenv(path: Path | None = None) -> dict[str, str]:
    """Read a .env file into os.environ without overwriting real env vars."""
    path = path or (PROJECT_ROOT / ".env")
    loaded: dict[str, str] = {}
    if not path.exists():
        return loaded
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        key = key.strip()
        if key.startswith("export "):
            key = key[len("export "):].strip()
        value = value.strip()
        if value[:1] in {'"', "'"} and value.count(value[0]) >= 2:
            value = value[1:value.index(value[0], 1)]
        elif " #" in value:
            value = value.split(" #", 1)[0].rstrip()
        loaded[key] = value
        os.environ.setdefault(key, value)
    return loaded


@dataclass
class Settings:
    root: Path = PROJECT_ROOT
    config_dir: Path = field(default_factory=_config_dir)
    runs_dir: Path = field(default_factory=lambda: PROJECT_ROOT / "runs")
    cache_dir: Path = field(default_factory=lambda: PROJECT_ROOT / ".cache")
    use_cache: bool = True
    timeout: int = 300
    # Directory the CLI transport's agent loop runs in. `claude -p` and
    # `codex exec` READ this directory, so it decides which source tree ends
    # up cited in the blueprint. None means "the run's own directory".
    project_dir: Path | None = None

    @property
    def models_path(self) -> Path:
        return self.config_dir / "models.json"

    @property
    def phases_dir(self) -> Path:
        return self.config_dir / "phases"


class ModelRegistry:
    """Wraps config/models.json so no model ID is ever hardcoded in code.

    A vendor exposes the same tiers over two transports:

      api - pay-as-you-go API key, billed per token
      cli - the vendor's local CLI (`claude`, `codex`) signed in to your
            subscription. No money per call, but metered by your plan.

    `transport` is set once per run and applies to every vendor.
    """

    def __init__(self, data: dict, transport: str = "api"):
        self.data = data
        self.vendors: dict = data.get("vendors", {})
        self.routing: dict = data.get("routing", {})
        self.escalation: dict = data.get("escalation", {})
        self.cli_settings: dict = data.get("cli", {})
        self.transport = transport
        # Set explicitly by the caller via set_cli_cwd(). Left as None the CLI
        # provider refuses to guess, because guessing means os.getcwd(), which
        # is ClaudeX's own repo and not the project being planned.
        self._cli_cwd: Path | None = None
        # Whether the CLI agents may use their own tools (read files, search,
        # MCP servers). Off unless the user points --project-dir at a codebase:
        # every prompt already carries the context a phase needs, and agent
        # tool use is token spend the ledger cannot see.
        self.cli_agent_tools: bool = False
        # "max" uses routing as written. "economy" applies routing_economy on
        # top, which takes the heavy writing roles off the top tier.
        self.quality: str = "max"

    # -- CLI working directory -------------------------------------------

    def set_cli_cwd(self, path, agent_tools: bool = False) -> None:
        """Pin the directory the vendor CLIs run in.

        This is not cosmetic. `claude -p` and `codex exec` are agent loops that
        read their working directory, so whatever is set here is the source
        tree the models actually see and cite.
        """
        self._cli_cwd = Path(path).resolve() if path else None
        self.cli_agent_tools = bool(agent_tools)

    @property
    def cli_cwd(self) -> Path | None:
        return self._cli_cwd

    @classmethod
    def load(cls, settings: Settings, transport: str = "api") -> "ModelRegistry":
        data = read_json(settings.models_path)
        if data is None:
            raise SystemExit(
                f"Model registry not found at {settings.models_path}.\n"
                "Restore config/models.json from the repo."
            )
        return cls(data, transport=transport)

    # -- lookups ----------------------------------------------------------

    def vendor(self, name: str) -> dict:
        if name not in self.vendors:
            raise KeyError(f"Unknown vendor '{name}'. Known: {', '.join(self.vendors)}")
        return self.vendors[name]

    def transport_spec(self, vendor: str, transport: str | None = None) -> dict:
        """Transport config, tolerating the flat pre-transport layout."""
        spec = self.vendor(vendor)
        transports = spec.get("transports")
        if not transports:
            return spec  # legacy flat config: provider/base_url on the vendor
        name = transport or self.transport
        if name not in transports:
            raise SystemExit(
                f"Vendor '{vendor}' has no '{name}' transport. "
                f"Available: {', '.join(transports)}"
            )
        return transports[name]

    def provider_kind(self, vendor: str, transport: str | None = None) -> str:
        return self.transport_spec(vendor, transport).get("provider", "mock")

    def tier_spec(self, vendor: str, tier: str) -> dict:
        tiers = self.vendor(vendor).get("tiers", {})
        if tier not in tiers:
            raise KeyError(
                f"Vendor '{vendor}' has no tier '{tier}'. Known: {', '.join(tiers)}"
            )
        return tiers[tier]

    def model_id(self, vendor: str, tier: str, transport: str | None = None) -> str:
        """CLI transports may need a different model name than the API."""
        spec = self.tier_spec(vendor, tier)
        if (transport or self.transport) == "cli":
            return spec.get("cli_model") or spec["model"]
        return spec["model"]

    def has_key(self, vendor: str) -> bool:
        env_name = self.vendor(vendor).get("api_key_env", "")
        return bool(os.environ.get(env_name, "").strip())

    def cli_command(self, vendor: str) -> list[str]:
        return list(self.transport_spec(vendor, "cli").get("command", []))

    def cli_available(self, vendor: str) -> bool:
        """Is the vendor's CLI executable actually on PATH?"""
        cmd = self.cli_command(vendor)
        return bool(cmd) and shutil.which(cmd[0]) is not None

    def live_vendors(self, transport: str | None = None) -> list[str]:
        """Vendors usable over the active transport."""
        name = transport or self.transport
        if name == "cli":
            return [v for v in self.vendors if self.cli_available(v)]
        return [v for v in self.vendors if self.has_key(v)]

    def base_url(self, vendor: str) -> str:
        """Explicit override wins; otherwise the registry value.

        Note: ambient ANTHROPIC_BASE_URL / OPENAI_BASE_URL are deliberately NOT
        inherited. Host tools set those to internal proxies that reject plain
        API keys, which produces very confusing 401s.
        """
        override = os.environ.get(f"CLAUDEX_{vendor.upper()}_BASE_URL", "").strip()
        registry_url = self.transport_spec(vendor, "api").get("base_url", "")
        return (override or registry_url).rstrip("/")

    def price(self, vendor: str, tier: str, tokens_in: int, tokens_out: int) -> float:
        # Subscription calls cost no money; the ledger counts them as quota.
        if self.transport == "cli":
            return 0.0
        spec = self.tier_spec(vendor, tier)
        return (
            tokens_in / 1_000_000 * float(spec.get("price_in", 0.0))
            + tokens_out / 1_000_000 * float(spec.get("price_out", 0.0))
        )
