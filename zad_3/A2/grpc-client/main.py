import argparse
import asyncio
import signal

from src.client import create_channel, create_stub, resolve_address
from src.repl import Repl


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="gRPC event subscription client")
    p.add_argument(
        "--address",
        default=None,
        help="server host:port (default: $GRPC_ADDRESS or localhost:50051)",
    )
    return p.parse_args()


async def _run(address: str) -> None:
    loop = asyncio.get_running_loop()
    stop_event = asyncio.Event()

    def _signal() -> None:
        if not stop_event.is_set():
            print("\n(shutting down...)", flush=True)
        stop_event.set()

    for sig in (signal.SIGINT, signal.SIGTERM):
        try:
            loop.add_signal_handler(sig, _signal)
        except NotImplementedError:
            pass

    print(f"connecting to {address}", flush=True)
    channel = create_channel(address)
    stub = create_stub(channel)
    repl = Repl(stub, stop_event)
    try:
        await repl.run()
    finally:
        await repl.shutdown()
        try:
            await asyncio.wait_for(channel.close(grace=2.0), timeout=5.0)
        except asyncio.TimeoutError:
            pass


def main() -> None:
    args = parse_args()
    address = resolve_address(args.address)
    try:
        asyncio.run(_run(address))
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
