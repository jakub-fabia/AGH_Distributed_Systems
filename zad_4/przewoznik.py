import json
import sys
import threading
import time

from common import (
    open_connection, declare_topology,
    EX_ORDERS, EX_CONFIRMATIONS, EX_ADMIN,
    SERVICE_TYPES, ORDER_QUEUE,
)


def consume_orders(carrier_name, services):
    conn = open_connection()
    ch = conn.channel()
    ch.basic_qos(prefetch_count=1)  # "pierwszy wolny przewoznik"

    def cb(_ch, method, _props, body):
        d = json.loads(body)
        print(f"\n[ZLECENIE]  od {d['agency']}  #{d['order_id']}  ({d['service_name']})")
        # symulacja natychmiastowej obslugi
        confirmation = {
            'agency':       d['agency'],
            'order_id':     d['order_id'],
            'carrier':      carrier_name,
            'service_type': d['service_type'],
            'service_name': d['service_name'],
        }
        _ch.basic_publish(
            exchange=EX_CONFIRMATIONS,
            routing_key=d['agency'],
            body=json.dumps(confirmation, ensure_ascii=False),
        )
        _ch.basic_ack(delivery_tag=method.delivery_tag)
        print(f"  -> potwierdzenie wyslane do {d['agency']}")

    for st in services:
        q = ORDER_QUEUE[st]
        ch.queue_declare(queue=q, durable=False)
        ch.queue_bind(exchange=EX_ORDERS, queue=q, routing_key=st)
        ch.basic_consume(queue=q, on_message_callback=cb)

    ch.start_consuming()


def consume_broadcasts(queue):
    conn = open_connection()
    ch = conn.channel()

    def cb(_ch, _method, _props, body):
        d = json.loads(body)
        print(f"\n[KOMUNIKAT ADMINA -> {d['target']}] {d['message']}")

    ch.basic_consume(queue=queue, on_message_callback=cb, auto_ack=True)
    ch.start_consuming()


def main():
    if len(sys.argv) < 4:
        print("Uzycie: python przewoznik.py <nazwa> <usluga1> <usluga2>")
        print("  usluga: persons | cargo | satellite")
        sys.exit(1)

    carrier = sys.argv[1]
    services = [sys.argv[2], sys.argv[3]]

    if len(set(services)) != 2 or any(s not in SERVICE_TYPES for s in services):
        print("Nalezy podac dokladnie 2 rozne typy uslug z: persons, cargo, satellite")
        sys.exit(1)

    conn = open_connection()
    ch = conn.channel()
    declare_topology(ch)

    bc_q = f'broadcast_carrier_{carrier}'
    ch.queue_declare(queue=bc_q, durable=False)
    ch.queue_bind(exchange=EX_ADMIN, queue=bc_q, routing_key='carriers')
    ch.queue_bind(exchange=EX_ADMIN, queue=bc_q, routing_key='all')

    # zapewniamy istnienie kolejek zlecen, zeby nie zgubic wiadomosci
    for st in services:
        q = ORDER_QUEUE[st]
        ch.queue_declare(queue=q, durable=False)
        ch.queue_bind(exchange=EX_ORDERS, queue=q, routing_key=st)

    conn.close()

    print(f"=== Przewoznik: {carrier} ===")
    print(f"Swiadczy uslugi: {', '.join(services)}")

    threading.Thread(target=consume_orders,     args=(carrier, services), daemon=True).start()
    threading.Thread(target=consume_broadcasts, args=(bc_q,),             daemon=True).start()

    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        print("\nZamykanie przewoznika.")


if __name__ == '__main__':
    main()
