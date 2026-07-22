import json
import threading
import time

from common import (
    open_connection, declare_topology,
    EX_ORDERS, EX_CONFIRMATIONS, EX_ADMIN,
)


def spy(queue_name, exchange, label):
    conn = open_connection()
    ch = conn.channel()
    ch.queue_declare(queue=queue_name, durable=False)
    ch.queue_bind(exchange=exchange, queue=queue_name, routing_key='#')

    def cb(_ch, method, _props, body):
        d = json.loads(body)
        print(f"\n[ADMIN/{label}] key={method.routing_key}  {json.dumps(d, ensure_ascii=False)}")
        print("[ADMIN] > ", end='', flush=True)

    ch.basic_consume(queue=queue_name, on_message_callback=cb, auto_ack=True)
    ch.start_consuming()


def main():
    conn = open_connection()
    ch = conn.channel()
    declare_topology(ch)

    threading.Thread(target=spy, args=('admin_all_orders',        EX_ORDERS,        'ZLECENIE'),     daemon=True).start()
    threading.Thread(target=spy, args=('admin_all_confirmations', EX_CONFIRMATIONS, 'POTWIERDZENIE'), daemon=True).start()
    threading.Thread(target=spy, args=('admin_all_broadcasts',    EX_ADMIN,         'BROADCAST'),    daemon=True).start()

    print("=== Administrator ===")
    print("Tryby broadcastu:  1 - do Agencji   2 - do Przewoznikow   3 - do wszystkich   q - wyjscie")

    targets = {'1': 'agencies', '2': 'carriers', '3': 'all'}

    time.sleep(0.3)

    while True:
        try:
            c = input("[ADMIN] > ").strip()
        except EOFError:
            break
        if c == 'q':
            break
        if c not in targets:
            print("Nieprawidlowy wybor.")
            continue

        try:
            msg = input("Tresc: ").strip()
        except EOFError:
            break
        if not msg:
            continue

        target = targets[c]
        body = {'target': target, 'message': msg}
        ch.basic_publish(
            exchange=EX_ADMIN,
            routing_key=target,
            body=json.dumps(body, ensure_ascii=False),
        )
        print(f"  -> broadcast wyslany ({target})")

    conn.close()


if __name__ == '__main__':
    main()
