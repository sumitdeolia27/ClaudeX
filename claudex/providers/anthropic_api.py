"""Anthropic Messages API client (stdlib only)."""

from __future__ import annotations

import os

from .base import Completion, Provider, ProviderError, get_json, post_json, timed


def build_payload(spec: dict, system: str, messages: list[dict],
                  max_tokens: int | None) -> dict:
    """Messages API request body for one tier.

    Two rules from the current API, both of which used to break every call on
    the deep and balanced tiers:

    - No sampling parameters. Claude 4.7 and later reject any non-default
      `temperature`/`top_p` with a 400, so none is sent on any model.
    - No manual thinking budget. `thinking: {type: "enabled", budget_tokens}`
      is rejected on Claude 5 models, where adaptive thinking is on by default.
      Depth is steered with `output_config.effort` instead.
    """
    # Adaptive thinking counts toward max_tokens, so a caller's small cap
    # (1,100 for a summary) could leave no room for the answer itself. The
    # tier's limit is a floor; it is a ceiling on spend, not a target.
    tier_limit = int(spec.get("max_tokens", 4096))
    payload: dict = {
        "model": spec["model"],
        "max_tokens": max(int(max_tokens or 0), tier_limit),
        "system": system,
        "messages": messages,
    }
    if effort := spec.get("effort"):
        payload["output_config"] = {"effort": str(effort)}
    return payload


class AnthropicProvider(Provider):
    name = "anthropic"

    def _headers(self) -> dict:
        spec = self.registry.vendor(self.vendor)
        key = os.environ.get(spec.get("api_key_env", "ANTHROPIC_API_KEY"), "").strip()
        if not key:
            raise ProviderError(
                f"{spec.get('api_key_env')} is not set. Add it to .env or the environment."
            )
        # api_version lives on the api transport, not on the vendor.
        transport = self.registry.transport_spec(self.vendor, "api")
        return {
            "x-api-key": key,
            "anthropic-version": transport.get("api_version", "2023-06-01"),
        }

    def complete(
        self,
        system: str,
        messages: list[dict],
        tier: str,
        max_tokens: int | None = None,
        temperature: float = 0.6,
    ) -> Completion:
        spec = self.registry.tier_spec(self.vendor, tier)
        url = f"{self.registry.base_url(self.vendor)}/v1/messages"
        payload = build_payload(spec, system, messages, max_tokens)

        data, elapsed = timed(
            lambda: post_json(url, self._headers(), payload, self.timeout)
        )

        # Content is a list of blocks; thinking blocks are skipped, text is joined.
        # `temperature` is accepted for interface parity and deliberately unused.
        parts = [
            block.get("text", "")
            for block in data.get("content", [])
            if block.get("type") == "text"
        ]
        usage = data.get("usage", {})
        return Completion(
            text="\n".join(p for p in parts if p).strip(),
            vendor=self.vendor,
            tier=tier,
            model=spec["model"],
            tokens_in=int(usage.get("input_tokens", 0)),
            tokens_out=int(usage.get("output_tokens", 0)),
            latency=elapsed,
            raw={"stop_reason": data.get("stop_reason")},
        )

    def list_models(self) -> list[str]:
        url = f"{self.registry.base_url(self.vendor)}/v1/models?limit=100"
        data = get_json(url, self._headers(), self.timeout)
        return [m.get("id", "") for m in data.get("data", [])]
