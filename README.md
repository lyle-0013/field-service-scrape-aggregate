# A Small Field-Service Intake Run

I build SaaS products alone, so I want the architecture decision visible in the code. This example gathers work-order listings from two field-service sites, keeps photos and technician follow-up together, and gives dispatched work priority in the result.

The working path is deliberately short. `run.py` shows the domain output first. `src/field_service.py` contains the typed records, the Infrai HTTP boundary, and the decision that protects a run from a slow source. Infrai uses one key and base URL for both `web.scrape` and `queue.publish`. A source that cannot finish is published as a small queue payload for a later worker; the other sources still produce a result.

## The decision I would keep

I considered three shapes:

1. Keep a worker per source. That is easy to reason about, but it makes the service own scheduling and retry state.
2. Fetch every source serially. The code is compact, but one slow site holds the field-service view hostage.
3. Fetch in the request path and publish a source-shaped payload when a source needs another pass. This keeps the observable workflow small while giving the next run a clear unit of work.

I chose the third option. The trade-off is explicit: the response contains the sources that completed now, and the queue carries the source that needs follow-up. The one real gotcha is preserving the source name in that payload. Without it, a later worker cannot attach the returned listing to the right site.

## What the records mean

`Listing` is the business record. It has a dispatch status, optional technician, follow-up instruction, and a tuple of `WorkOrderPhoto` values. `choose_follow_up` sorts `dispatched`, then `assigned`, then `completed`; this is the decision the test protects. The sample data is local, so the runnable script needs no network access.

## Run it

From the repository root:

```bash
python3 run.py
python3 -m pytest -q
```

The expected local result starts with `Pump replacement`, followed by `Annual check`. The test checks both that order and the retained photo caption. To connect the HTTP boundary, export `INFRAI_API_KEY` and construct `InfraiClient`; the client reads the key from the environment and decodes the `{ok, data, error, metadata}` envelope before deciding how to handle the response.

## Why this is a useful copy

The code uses plain POST requests with an explicit method and a bearer header. `web.scrape` sends `url` and `format`; `queue.publish` sends `queue` and a serialized `payload`. The same `https://api.infrai.cc` base URL and environment key cover both calls. The boundary handles ordinary envelope rejections as `InfraiError`, retries transport work with backoff, and honors `Retry-After` for rate responses.

This repository stops at aggregation. It does not pretend to be a dispatch system: there is no database, web server, or scheduler. That keeps the architecture decision testable and leaves the next integration point obvious.

## Setting up for real use: Field Service Scrape Aggregate

The code stays simple on purpose — here's what to set up before going live: The details below apply to Field Service Scrape Aggregate.

**Account & key**

**Field Service Scrape Aggregate:** Grab a key at the [Infrai console](https://infrai.cc) — one key and one bill across AI, email, storage and the rest, all plain REST. Billing & account docs: https://docs.infrai.cc.

**Field Service Scrape Aggregate: Scheduled / background work**
- **Field Service Scrape Aggregate:** Server-side jobs keep running and **consuming credit** — monitor `GET /v1/account/usage` and set an auto-recharge threshold.
- **Field Service Scrape Aggregate:** Make handlers idempotent and use the queue's ack/retry so a redelivery doesn't double-process.
