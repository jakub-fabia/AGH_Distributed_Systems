import asyncio
import shlex
import sys

import grpc

from generated import events_pb2, events_pb2_grpc

from .subscription import (
    SubscriptionTask,
    category_name,
    parse_categories,
    parse_cities,
    parse_date,
)

HELP_TEXT = """commands:
  subscribe <alias> [cats=<c1,c2,...|*>] [cities=<city1,city2,...|*>] \\
            [tags=t1,t2] [from=DD.MM.YYYY] [to=DD.MM.YYYY]
  unsubscribe <alias>
  list
  catalog
  help
  quit

omitting cats= or cities= (or using *) matches all.
"""


async def _make_stdin_reader() -> asyncio.StreamReader:
    loop = asyncio.get_running_loop()
    reader = asyncio.StreamReader()
    protocol = asyncio.StreamReaderProtocol(reader)
    await loop.connect_read_pipe(lambda: protocol, sys.stdin)
    return reader


class Repl:
    def __init__(
        self,
        stub: events_pb2_grpc.EventServiceStub,
        stop_event: asyncio.Event,
    ) -> None:
        self._stub = stub
        self._stop_event = stop_event
        self._subs: dict[str, SubscriptionTask] = {}

    async def run(self) -> None:
        print("grpc-client REPL. Type 'help' for commands.", flush=True)
        try:
            reader = await _make_stdin_reader()
        except Exception as e:
            print(f"failed to attach stdin: {e!r}", flush=True)
            return

        while not self._stop_event.is_set():
            sys.stdout.write("> ")
            sys.stdout.flush()

            read_task = asyncio.create_task(reader.readline())
            stop_task = asyncio.create_task(self._stop_event.wait())
            done, pending = await asyncio.wait(
                [read_task, stop_task], return_when=asyncio.FIRST_COMPLETED
            )
            for t in pending:
                t.cancel()

            if read_task not in done:
                break

            try:
                line_bytes = read_task.result()
            except Exception as e:
                print(f"stdin error: {e!r}", flush=True)
                break

            if not line_bytes:
                print("(EOF)", flush=True)
                break

            line = line_bytes.decode(errors="replace").strip()
            if not line:
                continue

            try:
                await self._dispatch(line)
            except Exception as e:
                print(f"error: {e}", flush=True)

    async def shutdown(self) -> None:
        if not self._subs:
            return
        print(f"shutting down {len(self._subs)} subscription(s)...", flush=True)
        aliases = list(self._subs.keys())
        await asyncio.gather(
            *(self._teardown_sub(alias, call_unsubscribe=True) for alias in aliases),
            return_exceptions=True,
        )

    async def _dispatch(self, line: str) -> None:
        try:
            parts = shlex.split(line)
        except ValueError as e:
            print(f"parse error: {e}", flush=True)
            return

        if not parts:
            return

        cmd = parts[0].lower()
        args = parts[1:]

        if cmd in ("quit", "exit"):
            self._stop_event.set()
            return
        if cmd == "help":
            print(HELP_TEXT, flush=True)
            return
        if cmd == "list":
            self._cmd_list()
            return
        if cmd == "catalog":
            await self._cmd_catalog()
            return
        if cmd == "subscribe":
            await self._cmd_subscribe(args)
            return
        if cmd == "unsubscribe":
            await self._cmd_unsubscribe(args)
            return

        print(f"unknown command: {cmd!r} (try 'help')", flush=True)

    def _cmd_list(self) -> None:
        if not self._subs:
            print("(no active subscriptions)", flush=True)
            return
        print(
            f"{'alias':<12} {'state':<14} {'events':>7} {'last_seq':>10} "
            f"{'reconn':>7}  categories / cities",
            flush=True,
        )
        for sub in self._subs.values():
            s = sub.snapshot()
            cats = ",".join(s["categories"]) if s["categories"] else "*"
            cities = ",".join(s["cities"]) if s["cities"] else "*"
            tags = f" tags={','.join(s['tags'])}" if s["tags"] else ""
            window = ""
            if s["starts_after"] or s["starts_before"]:
                window = f" window=[{s['starts_after'] or '-'} .. {s['starts_before'] or '-'}]"
            print(
                f"{s['alias']:<12} {s['state']:<14} {s['events_received']:>7} "
                f"{s['last_seen_seq']:>10} {s['reconnects']:>7}  "
                f"[{cats}] cities=[{cities}]{tags}{window}  token={s['token'][:8]}...",
                flush=True,
            )

    async def _cmd_catalog(self) -> None:
        try:
            resp: events_pb2.CatalogResponse = await self._stub.ListCatalog(
                events_pb2.CatalogRequest()
            )
        except grpc.aio.AioRpcError as e:
            print(
                f"catalog failed: {e.code().name} ({e.details() or ''})", flush=True
            )
            return
        cats = [category_name(c) for c in resp.supported_categories]
        print("catalog:", flush=True)
        print(f"  categories: {cats}", flush=True)
        print(f"  tags:       {list(resp.known_tags)}", flush=True)
        print(f"  cities:     {list(resp.known_cities)}", flush=True)

    async def _cmd_subscribe(self, args: list[str]) -> None:
        usage = (
            "usage: subscribe <alias> [cats=<c1,c2,...|*>] [cities=<city1,city2,...|*>] "
            "[tags=t1,t2] [from=DD.MM.YYYY] [to=DD.MM.YYYY]"
        )
        if len(args) < 1:
            print(usage, flush=True)
            return
        alias = args[0]
        if alias in self._subs:
            print(f"alias {alias!r} already in use", flush=True)
            return

        flags: dict[str, str] = {}
        for raw in args[1:]:
            if "=" not in raw:
                print(f"expected key=value, got {raw!r}", flush=True)
                return
            key, _, value = raw.partition("=")
            key = key.strip().lower()
            if key in flags:
                print(f"duplicate flag: {key!r}", flush=True)
                return
            flags[key] = value

        known = {"cats", "categories", "cities", "tags", "from", "to"}
        unknown = set(flags) - known
        if unknown:
            print(f"unknown flag(s): {sorted(unknown)}", flush=True)
            return

        cats_raw = flags.get("cats") or flags.get("categories")
        cities_raw = flags.get("cities")

        try:
            categories = (
                parse_categories(cats_raw.split(","))
                if cats_raw is not None
                else parse_categories(["*"])
            )
            cities = (
                parse_cities(cities_raw.split(","))
                if cities_raw is not None
                else parse_cities(["*"])
            )
        except ValueError as e:
            print(f"bad arguments: {e}", flush=True)
            return

        tags = [t.strip() for t in flags.get("tags", "").split(",") if t.strip()]

        starts_after = None
        starts_before = None
        try:
            if "from" in flags:
                starts_after = parse_date(flags["from"], end_of_day=False)
            if "to" in flags:
                starts_before = parse_date(flags["to"], end_of_day=True)
        except ValueError as e:
            print(f"bad arguments: {e}", flush=True)
            return

        if (
            starts_after is not None
            and starts_before is not None
            and starts_after > starts_before
        ):
            print("bad arguments: from= is after to=", flush=True)
            return

        sub = SubscriptionTask(
            alias=alias,
            stub=self._stub,
            categories=categories,
            cities=cities,
            tags=tags,
            starts_after=starts_after,
            starts_before=starts_before,
        )
        self._subs[alias] = sub
        sub.start()
        print(f"subscribed {alias!r} (token={sub.token})", flush=True)

    async def _cmd_unsubscribe(self, args: list[str]) -> None:
        if len(args) != 1:
            print("usage: unsubscribe <alias>", flush=True)
            return
        alias = args[0]
        if alias not in self._subs:
            print(f"no such alias: {alias!r}", flush=True)
            return
        await self._teardown_sub(alias, call_unsubscribe=True)

    async def _teardown_sub(self, alias: str, *, call_unsubscribe: bool) -> None:
        sub = self._subs.pop(alias, None)
        if sub is None:
            return
        await sub.stop()
        if not call_unsubscribe:
            return
        try:
            resp: events_pb2.UnsubscribeResponse = await self._stub.Unsubscribe(
                events_pb2.UnsubscribeRequest(subscription_token=sub.token)
            )
            print(
                f"[{alias}] unsubscribed (dropped {resp.dropped_buffered})",
                flush=True,
            )
        except grpc.aio.AioRpcError as e:
            code = e.code().name if e.code() else "UNKNOWN"
            print(
                f"[{alias}] unsubscribe RPC failed: {code} ({e.details() or ''})",
                flush=True,
            )
