"""Find a catalog comparison and schedule the next check."""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from dataclasses import dataclass
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


BASE_URL = "https://api.infrai.cc"


class InfraiError(RuntimeError):
    """A business response returned by Infrai."""

    def __init__(self, code: str, detail: object, status: int):
        super().__init__(f"{code}: {detail}")
        self.code = code
        self.detail = detail
        self.status = status


@dataclass(frozen=True)
class CheckReport:
    catalog_amount: float
    observed_amount: float
    needs_review: bool
    source_url: str


def review_decision(catalog_amount: float, observed_amount: float, source_url: str) -> CheckReport:
    return CheckReport(
        catalog_amount=catalog_amount,
        observed_amount=observed_amount,
        needs_review=observed_amount < catalog_amount,
        source_url=source_url,
    )


class InfraiClient:
    def __init__(self, key: str, base_url: str = BASE_URL):
        self.key = key
        self.base_url = base_url.rstrip("/")

    def _request(self, path: str, body: dict) -> dict:
        payload = json.dumps(body).encode("utf-8")
        for attempt in range(4):
            request = Request(
                self.base_url + path,
                data=payload,
                headers={
                    "Authorization": f"Bearer {self.key}",
                    "Content-Type": "application/json",
                },
                method="POST",
            )
            try:
                with urlopen(request, timeout=30) as response:
                    status = response.status
                    envelope = json.loads(response.read().decode("utf-8"))
            except HTTPError as error:
                status = error.code
                envelope = json.loads(error.read().decode("utf-8"))
            except URLError as error:
                raise RuntimeError(f"request transport failed: {error.reason}") from error

            if not envelope.get("ok"):
                error = envelope.get("error") or {}
                if status == 429 and attempt < 3:
                    retry_after = error.get("retry_after", 0)
                    time.sleep(float(retry_after) if retry_after else 2**attempt)
                    continue
                raise InfraiError(error.get("code", "REQUEST_REJECTED"), error, status)
            return envelope
        raise RuntimeError("request retry budget exhausted")

    def search(self, query: str) -> list[dict]:
        envelope = self._request("/v1/web/search", {
            "query": query,
            "max_results": 5,
            "include_domains": [],
            "exclude_domains": [],
        })
        return envelope["data"]

    def scrape(self, url: str) -> dict:
        envelope = self._request("/v1/web/scrape", {"url": url, "format": "text"})
        return envelope["data"]

    def schedule(self, expression: str, task_url: str) -> str:
        envelope = self._request("/v1/cron/create", {
            "cron_expr": expression,
            "task": task_url,
        })
        return envelope["data"]["job_id"]


def main() -> int:
    parser = argparse.ArgumentParser(description="Check an ecommerce catalog source")
    parser.add_argument("--query", required=True)
    parser.add_argument("--catalog-amount", required=True, type=float)
    parser.add_argument("--schedule-url", required=True)
    args = parser.parse_args()
    key = os.environ.get("INFRAI_API_KEY")
    if not key:
        print("INFRAI_API_KEY is required", file=sys.stderr)
        return 2
    client = InfraiClient(key)
    results = client.search(args.query)
    if not results:
        print(json.dumps({"matches": 0}))
        return 0
    source_url = results[0]["url"]
    page = client.scrape(source_url)
    observed_amount = float(page["amount"])
    report = review_decision(args.catalog_amount, observed_amount, source_url)
    job_id = client.schedule("0 9 * * *", args.schedule_url)
    print(json.dumps({"report": report.__dict__, "job_id": job_id}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
