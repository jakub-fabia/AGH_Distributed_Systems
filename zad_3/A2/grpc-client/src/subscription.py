import asyncio
import uuid
from datetime import datetime, timezone

import grpc
from google.protobuf.timestamp_pb2 import Timestamp

from generated import events_pb2, events_pb2_grpc

RETRY_DELAY_S = 2

CATEGORY_SHORT = {
    "sport": events_pb2.EVENT_CATEGORY_SPORTS,
    "sports": events_pb2.EVENT_CATEGORY_SPORTS,
    "culture": events_pb2.EVENT_CATEGORY_CULTURE,
    "tech": events_pb2.EVENT_CATEGORY_TECH,
    "community": events_pb2.EVENT_CATEGORY_COMMUNITY,
}

CATEGORY_NAMES = {
    events_pb2.EVENT_CATEGORY_UNSPECIFIED: "unspecified",
    events_pb2.EVENT_CATEGORY_SPORTS: "sports",
    events_pb2.EVENT_CATEGORY_CULTURE: "culture",
    events_pb2.EVENT_CATEGORY_TECH: "tech",
    events_pb2.EVENT_CATEGORY_COMMUNITY: "community",
}

ALL_CATEGORIES = [
    events_pb2.EVENT_CATEGORY_SPORTS,
    events_pb2.EVENT_CATEGORY_CULTURE,
    events_pb2.EVENT_CATEGORY_TECH,
    events_pb2.EVENT_CATEGORY_COMMUNITY,
]

ALL_CITIES = ["Krakow", "Warszawa", "Gdansk", "Wroclaw", "Poznan"]


def parse_categories(tokens: list[str]) -> list[int]:
    stripped = [t.strip() for t in tokens if t.strip()]
    if stripped == ["*"]:
        return list(ALL_CATEGORIES)
    if not stripped:
        raise ValueError("at least one category is required (or * for all)")
    cats: list[int] = []
    for t in stripped:
        tl = t.lower()
        if tl not in CATEGORY_SHORT:
            raise ValueError(
                f"unknown category: {t!r} (accepted: sports, culture, tech, community, or *)"
            )
        cats.append(CATEGORY_SHORT[tl])
    return cats


def parse_cities(tokens: list[str]) -> list[str]:
    cities = [t.strip() for t in tokens if t.strip()]
    if cities == ["*"]:
        return list(ALL_CITIES)
    if not cities:
        raise ValueError("at least one city is required (or * for all)")
    return cities


def parse_date(value: str, *, end_of_day: bool) -> datetime:
    """Parse DD.MM.YYYY. end_of_day=True yields 23:59:59.999999 UTC (inclusive upper bound)."""
    try:
        d = datetime.strptime(value, "%d.%m.%Y")
    except ValueError as e:
        raise ValueError(f"bad date {value!r}, expected DD.MM.YYYY") from e
    if end_of_day:
        d = d.replace(hour=23, minute=59, second=59, microsecond=999_999)
    return d.replace(tzinfo=timezone.utc)


def category_name(value: int) -> str:
    return CATEGORY_NAMES.get(value, f"category_{value}")


class SubscriptionTask:
    def __init__(
        self,
        alias: str,
        stub: events_pb2_grpc.EventServiceStub,
        categories: list[int],
        cities: list[str],
        tags: list[str],
        starts_after: datetime | None = None,
        starts_before: datetime | None = None,
    ) -> None:
        self.alias = alias
        self._stub = stub
        self.token = str(uuid.uuid4())
        self.categories = categories
        self.cities = cities
        self.tags = tags
        self.starts_after = starts_after
        self.starts_before = starts_before

        self.last_seen_seq: int = 0
        self.events_received: int = 0
        self.reconnects: int = 0
        self.state: str = "pending"

        self._task: asyncio.Task | None = None
        self._stop_event = asyncio.Event()
        self._call: grpc.aio.UnaryStreamCall | None = None

    def start(self) -> None:
        self._task = asyncio.create_task(self._run(), name=f"sub-{self.alias}")

    async def stop(self) -> None:
        self._stop_event.set()
        call = self._call
        if call is not None:
            try:
                call.cancel()
            except Exception:
                pass
        if self._task is not None:
            try:
                await self._task
            except asyncio.CancelledError:
                pass
        self.state = "stopped"

    def snapshot(self) -> dict:
        return {
            "alias": self.alias,
            "token": self.token,
            "state": self.state,
            "categories": [category_name(c) for c in self.categories],
            "cities": list(self.cities),
            "tags": list(self.tags),
            "starts_after": self.starts_after.isoformat() if self.starts_after else None,
            "starts_before": self.starts_before.isoformat() if self.starts_before else None,
            "events_received": self.events_received,
            "last_seen_seq": self.last_seen_seq,
            "reconnects": self.reconnects,
        }

    def _build_request(self) -> events_pb2.SubscribeRequest:
        req = events_pb2.SubscribeRequest(
            subscription_token=self.token,
            categories=self.categories,
            tags=self.tags,
            cities=self.cities,
            resume_from_seq=self.last_seen_seq,
        )
        if self.starts_after is not None:
            ts = Timestamp()
            ts.FromDatetime(self.starts_after)
            req.starts_after.CopyFrom(ts)
        if self.starts_before is not None:
            ts = Timestamp()
            ts.FromDatetime(self.starts_before)
            req.starts_before.CopyFrom(ts)
        return req

    async def _run(self) -> None:
        while not self._stop_event.is_set():
            self._log(f"connecting (resume_from_seq={self.last_seen_seq})")
            self.state = "connecting"
            try:
                self._call = self._stub.Subscribe(self._build_request())
                self._log("connected")
                self.state = "connected"
                async for notification in self._call:
                    if self._stop_event.is_set():
                        break
                    self.last_seen_seq = notification.seq
                    self.events_received += 1
                    self._print_event(notification)
            except asyncio.CancelledError:
                self.state = "stopped"
                return
            except grpc.aio.AioRpcError as e:
                if self._stop_event.is_set():
                    return
                code = e.code().name if e.code() else "UNKNOWN"
                self._log(f"disconnected: {code} ({e.details() or ''})")
            finally:
                self._call = None

            if self._stop_event.is_set():
                return
            self.reconnects += 1
            self.state = "reconnecting"
            self._log(f"retrying in {RETRY_DELAY_S}s")
            try:
                await asyncio.wait_for(self._stop_event.wait(), timeout=RETRY_DELAY_S)
                return
            except asyncio.TimeoutError:
                pass

    def _log(self, msg: str) -> None:
        print(f"[{self.alias}] {msg}", flush=True)

    def _print_event(self, n: events_pb2.EventNotification) -> None:
        starts_at = ""
        if n.HasField("starts_at"):
            starts_at = n.starts_at.ToDatetime(tzinfo=timezone.utc).isoformat()
        tags = ",".join(n.tags) if n.tags else "-"
        print(
            f"[{self.alias}] seq={n.seq} cat={category_name(n.category)} "
            f"title={n.title!r} city={n.city!r} venue={n.venue!r} "
            f"tags=[{tags}] starts_at={starts_at}",
            flush=True,
        )
