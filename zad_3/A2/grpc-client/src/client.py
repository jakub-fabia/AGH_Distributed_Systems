import os

import grpc

from generated import events_pb2_grpc

DEFAULT_ADDRESS = "localhost:50051"

KEEPALIVE_OPTIONS = [
    ("grpc.keepalive_time_ms", 30_000),
    ("grpc.keepalive_timeout_ms", 10_000),
    ("grpc.keepalive_permit_without_calls", 1),
    ("grpc.http2.max_pings_without_data", 0),
]


def resolve_address(cli_address: str | None) -> str:
    if cli_address:
        return cli_address
    return os.environ.get("GRPC_ADDRESS", DEFAULT_ADDRESS)


def create_channel(address: str) -> grpc.aio.Channel:
    return grpc.aio.insecure_channel(address, options=KEEPALIVE_OPTIONS)


def create_stub(channel: grpc.aio.Channel) -> events_pb2_grpc.EventServiceStub:
    return events_pb2_grpc.EventServiceStub(channel)
