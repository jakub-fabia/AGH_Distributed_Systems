import pika

RABBIT_HOST = 'localhost'
RABBIT_PORT = 5672
RABBIT_USER = 'kalo'
RABBIT_PASS = 'kalo'

EX_ORDERS = 'orders'
EX_CONFIRMATIONS = 'confirmations'
EX_ADMIN = 'admin_broadcast'

SERVICE_TYPES = ('persons', 'cargo', 'satellite')

SERVICE_NAMES_PL = {
    'persons':   'przewoz osob',
    'cargo':     'przewoz ladunku',
    'satellite': 'umieszczenie satelity na orbicie',
}

ORDER_QUEUE = {
    'persons':   'orders_persons',
    'cargo':     'orders_cargo',
    'satellite': 'orders_satellite',
}


def open_connection():
    creds = pika.PlainCredentials(RABBIT_USER, RABBIT_PASS)
    params = pika.ConnectionParameters(
        host=RABBIT_HOST, port=RABBIT_PORT, credentials=creds,
        heartbeat=30, blocked_connection_timeout=10,
    )
    return pika.BlockingConnection(params)


def declare_topology(channel):
    channel.exchange_declare(exchange=EX_ORDERS,        exchange_type='topic', durable=True)
    channel.exchange_declare(exchange=EX_CONFIRMATIONS, exchange_type='topic', durable=True)
    channel.exchange_declare(exchange=EX_ADMIN,         exchange_type='topic', durable=True)
