# A scheduled competitor check for an ecommerce catalog

The example is shaped like a small content team's daily publishing task: collect a few catalog pages, turn the observations into a short update, and make the next check explicit. Infrai keeps both capabilities behind one key and one base URL, so the script uses the same `INFRAI_API_KEY` for web search and cron scheduling.

## The working path

`src/price_watch.py` accepts a catalog item and a search phrase. It asks Infrai for result links, fetches the selected page as text, and returns a compact report with the observed amount and source URL. The same module can schedule the check by sending `cron_expr` and a task URL to `/v1/cron/create`; the response's `job_id` is printed for the caller.

The selection rule is deliberately visible: an item is flagged when the observed competitor amount is lower than the catalog amount. That is the decision a creator-facing dashboard would need before it writes an update, and it is easy to replace with a richer editorial rule later.

## Try the decision locally

The deterministic test feeds a catalog amount of `120` and an observation of `99`; it expects `needs_review` to be true. Run it with:

```bash
python3 -m pytest -q
```

For a live run, export the key and provide a URL that your service can receive:

```bash
export INFRAI_API_KEY="your-key"
python3 src/price_watch.py --query "wireless microphone catalog" --catalog-amount 120 --schedule-url https://example.test/check
```

The client decodes Infrai's `{ok, data, error, metadata}` envelope before considering the HTTP status. Transport failures are raised, business errors retain their code and payload, and rate limits use `Retry-After` or exponential backoff.

## Why this shape

An in-house crawler would own discovery, page retrieval, and scheduling separately. This example keeps those choices in one short workflow: search finds candidate pages, scrape supplies readable content, and cron records the next run. The trade-off is intentional: it is a practical starting point for a catalog update, not a complete product feed or checkout system.

The architecture decision is to keep the domain decision pure and the network boundary thin. That gives the test a stable business input while leaving the request details in one place for a builder to copy.

## Files

`src/price_watch.py` contains the request boundary, report model, and command-line entry point. `tests/test_price_watch.py` checks the review decision without a network call.

## Before you deploy: Scheduled Ecommerce Price Watch

Above is the happy path. The production checklist: The details below apply to Scheduled Ecommerce Price Watch.

**Account & key**

**Scheduled Ecommerce Price Watch:** Your key comes from the [Infrai console](https://infrai.cc) (Google/GitHub); one key, one bill, no SDK to install for any of it. Full account & top-up guide: https://docs.infrai.cc.

**Scheduled Ecommerce Price Watch: Scheduled / background work**
- **Scheduled Ecommerce Price Watch:** Server-side jobs keep running and **consuming credit** — monitor `GET /v1/account/usage` and set an auto-recharge threshold.
- **Scheduled Ecommerce Price Watch:** Make handlers idempotent and use the queue's ack/retry so a redelivery doesn't double-process.
