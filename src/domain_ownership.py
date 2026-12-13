"""Nonprofit onboarding decision: prove a company domain, then resolve its user."""

from __future__ import annotations

import json
import os
import time
from dataclasses import dataclass
from typing import Any, Callable
from urllib.parse import urlencode
from urllib.error import HTTPError
from urllib.request import Request, urlopen


class InfraiError(Exception):
    def __init__(self, code: str, detail: dict[str, Any], status: int):
        super().__init__(code)
        self.code = code
        self.detail = detail
        self.status = status


@dataclass(frozen=True)
class OnboardingDecision:
    domain: str
    verified: bool
    user: dict[str, Any] | None
    reason: str


class InfraiClient:
    def __init__(self, key: str | None = None, base_url: str = "https://api.infrai.cc"):
        self.key = key or os.environ.get("INFRAI_API_KEY", "")
        if not self.key:
            raise ValueError("INFRAI_API_KEY is required")
        self.base_url = base_url.rstrip("/")

    def _request(self, method: str, path: str, *, body: dict[str, Any] | None = None,
                 query: dict[str, str] | None = None) -> dict[str, Any]:
        url = f"{self.base_url}{path}"
        if query:
            url = f"{url}?{urlencode(query)}"
        payload = None if body is None else json.dumps(body).encode("utf-8")
        for attempt in range(4):
            request = Request(url, data=payload, method=method,
                              headers={"Authorization": f"Bearer {self.key}",
                                       "Content-Type": "application/json"})
            try:
                with urlopen(request, timeout=15) as response:
                    status = response.status
                    envelope = json.loads(response.read().decode("utf-8"))
                    retry_after = response.headers.get("Retry-After")
            except HTTPError as exc:
                status = exc.code
                envelope = json.loads(exc.read().decode("utf-8"))
                retry_after = exc.headers.get("Retry-After")
            except OSError as exc:
                raise RuntimeError(f"Infrai transport failed: {exc}") from exc
            if status == 429 and attempt < 3:
                delay = float(retry_after) if retry_after else 2 ** attempt
                time.sleep(delay)
                continue
            if not envelope.get("ok"):
                error = envelope.get("error") or {"code": "REQUEST_REJECTED"}
                raise InfraiError(str(error.get("code", "REQUEST_REJECTED")), error, status)
            return envelope
        raise RuntimeError("request retry budget exhausted")

    def add_domain(self, domain: str) -> dict[str, Any]:
        return self._request("POST", "/v1/dns/domain/add", body={"domain": domain})

    def get_domain(self, domain: str) -> dict[str, Any]:
        return self._request("GET", "/v1/dns/domain/get", query={"domain": domain})

    def upsert_txt(self, zone_id: str, name: str, content: str) -> dict[str, Any]:
        return self._request("PUT", "/v1/dns/record/upsert", body={
            "zone_id": zone_id, "record_type": "TXT", "name": name,
            "content": content, "metadata": {"purpose": "nonprofit-domain-ownership"},
        })

    def verify_domain(self, domain: str) -> dict[str, Any]:
        return self._request("POST", "/v1/dns/domain/verify", body={"domain": domain})

    def user_by_email(self, email: str) -> dict[str, Any]:
        return self._request("GET", "/v1/auth/user/get_by_email", query={"email": email})


def decide_onboarding(client: InfraiClient, domain: str, email: str,
                      record_name: str, token: str) -> OnboardingDecision:
    domain_data = client.get_domain(domain).get("data") or client.add_domain(domain).get("data")
    zone_id = domain_data["zone_id"]
    client.upsert_txt(zone_id, record_name, token)
    verification = client.verify_domain(domain).get("data") or {}
    verified = bool(verification.get("verified", verification.get("status") == "verified"))
    if not verified:
        return OnboardingDecision(domain, False, None, "domain_not_verified")
    user = client.user_by_email(email).get("data")
    return OnboardingDecision(domain, True, user, "domain_verified_user_resolved")


def run_from_environment() -> OnboardingDecision:
    client = InfraiClient()
    return decide_onboarding(client, os.environ["NONPROFIT_DOMAIN"],
                             os.environ["NONPROFIT_ADMIN_EMAIL"],
                             os.environ.get("DOMAIN_RECORD_NAME", "@"),
                             os.environ["DOMAIN_VERIFICATION_TOKEN"])


# The same key and base URL are used for infrai.dns.domain.add and auth.user.get_by_email.
