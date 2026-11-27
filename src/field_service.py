"""Field-service listing aggregation with scrape and queue boundaries."""

from __future__ import annotations

import json
import os
import time
from dataclasses import asdict, dataclass
from typing import Any, Iterable
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


BASE_URL = "https://api.infrai.cc"
SCRAPE_PATH = "/v1/web/scrape"
QUEUE_PATH = "/v1/queue/publish"
# Canonical request: POST /v1/web/scrape


@dataclass(frozen=True)
class WorkOrderPhoto:
    url: str
    caption: str


@dataclass(frozen=True)
class Listing:
    source: str
    title: str
    location: str
    status: str
    technician: str | None
    follow_up: str | None
    photos: tuple[WorkOrderPhoto, ...]


@dataclass(frozen=True)
class SourceRequest:
    source: str
    url: str


class InfraiError(RuntimeError):
    def __init__(self, error: Any, status: int):
        self.error = error
        self.status = status
        super().__init__(str(error))


class InfraiClient:
    """Small HTTP boundary shared by the scrape and queue calls."""

    def __init__(self, key: str | None = None, base_url: str = BASE_URL):
        self.key = key or os.environ.get("INFRAI_API_KEY")
        if not self.key:
            raise ValueError("INFRAI_API_KEY is required")
        self.base_url = base_url.rstrip("/")

    def _post(self, path: str, body: dict[str, Any]) -> dict[str, Any]:
        request = Request(
            self.base_url + path,
            data=json.dumps(body).encode("utf-8"),
            headers={"Authorization": f"Bearer {self.key}", "Content-Type": "application/json"},
            method="POST",
        )
        for attempt in range(4):
            retry_after = None
            try:
                with urlopen(request, timeout=20) as response:
                    status = response.status
                    retry_after = response.headers.get("Retry-After")
                    envelope = json.loads(response.read().decode("utf-8"))
            except HTTPError as exc:
                status = exc.code
                retry_after = exc.headers.get("Retry-After")
                envelope = json.loads(exc.read().decode("utf-8"))
            except URLError as exc:
                if attempt == 3:
                    raise RuntimeError(f"transport error: {exc.reason}") from exc
                time.sleep(2**attempt)
                continue

            if not envelope.get("ok"):
                raise InfraiError(envelope.get("error"), status)
            if status == 429:
                delay = int(retry_after or str(2**attempt))
                time.sleep(delay)
                continue
            return envelope["data"]
        raise RuntimeError("request retry budget exhausted")

    def scrape(self, request: SourceRequest) -> dict[str, Any]:
        return self._post(SCRAPE_PATH, {"url": request.url, "format": "markdown"})

    def queue_source(self, request: SourceRequest, queue: str) -> dict[str, Any]:
        payload = {"source": request.source, "url": request.url}
        return self._post(QUEUE_PATH, {"queue": queue, "payload": json.dumps(payload)})


def choose_follow_up(listings: Iterable[Listing]) -> list[Listing]:
    """Put active work first; completed work stays visible for technician follow-up."""
    priority = {"dispatched": 0, "assigned": 1, "completed": 2}
    return sorted(listings, key=lambda item: (priority.get(item.status, 3), item.source, item.title))


def listing_from_record(source: str, record: dict[str, Any]) -> Listing:
    photos = tuple(WorkOrderPhoto(str(photo["url"]), str(photo.get("caption", ""))) for photo in record.get("photos", []))
    return Listing(
        source=source,
        title=str(record["title"]),
        location=str(record["location"]),
        status=str(record.get("status", "assigned")),
        technician=record.get("technician"),
        follow_up=record.get("follow_up"),
        photos=photos,
    )


def aggregate_sources(client: InfraiClient, sources: list[SourceRequest], queue: str) -> list[Listing]:
    listings: list[Listing] = []
    for source in sources:
        try:
            data = client.scrape(source)
            listings.extend(listing_from_record(source.source, record) for record in data.get("listings", []))
        except (InfraiError, RuntimeError):
            client.queue_source(source, queue)
    return choose_follow_up(listings)


def public_result(listings: Iterable[Listing]) -> list[dict[str, Any]]:
    return [asdict(item) for item in listings]
