import json
import sys
import threading

from common import (
    open_connection, declare_topology,
    EX_ORDERS, EX_CONFIRMATIONS, EX_ADMIN,
    SERVICE_TYPES, SERVICE_NAMES_PL,
)


def consume_confirmations(agency_name, queue):
    conn = open_connection()
    ch = conn.channel()

    def cb(_ch, _method, _props, body):
        d = json.loads(body)
        print(f"\n[POTWIERDZENIE] zlecenie #{d['order_id']} ({d['service_name']}) "
              f"wykonane przez {d['carrier']}")
        print(f"[{agency_name}] > ", end='', flush=True)

    ch.basic_consume(queue=queue, on_message_callback=cb, auto_ack=True)
    ch.start_consuming()


def consume_broadcasts(agency_name, queue):
    conn = open_connection()
    ch = conn.channel()

    def cb(_ch, _method, _props, body):
        d = json.loads(body)
        print(f"\n[KOMUNIKAT ADMINA -> {d['target']}] {d['message']}")
        print(f"[{agency_name}] > ", end='', flush=True)

    ch.basic_consume(queue=queue, on_message_callback=cb, auto_ack=True)
    ch.start_consuming()


def main():
    if len(sys.argv) < 2:
        print("Uzycie: python agencja.py <nazwa_agencji>")
        sys.exit(1)

    agency = sys.argv[1]

    conn = open_connection()
    ch = conn.channel()
    declare_topology(ch)

    conf_q = f'confirmations_{agency}'
    ch.queue_declare(queue=conf_q, durable=False)
    ch.queue_bind(exchange=EX_CONFIRMATIONS, queue=conf_q, routing_key=agency)

    bc_q = f'broadcast_agency_{agency}'
    ch.queue_declare(queue=bc_q, durable=False)
    ch.queue_bind(exchange=EX_ADMIN, queue=bc_q, routing_key='agencies')
    ch.queue_bind(exchange=EX_ADMIN, queue=bc_q, routing_key='all')

    threading.Thread(target=consume_confirmations, args=(agency, conf_q), daemon=True).start()
    threading.Thread(target=consume_broadcasts,    args=(agency, bc_q),   daemon=True).start()

    print(f"=== Agencja: {agency} ===")
    print("Typy zlecen:  1 - osoby   2 - ladunek   3 - satelita   q - wyjscie")

    choices = {'1': 'persons', '2': 'cargo', '3': 'satellite'}
    counter = 0

    while True:
        try:
            c = input(f"[{agency}] > ").strip()
        except EOFError:
            break
        if c == 'q':
            break
        if c not in choices:
            print("Nieprawidlowy wybor.")
            continue

        st = choices[c]
        counter += 1
        order = {
            'agency':       agency,
            'order_id':     counter,
            'service_type': st,
            'service_name': SERVICE_NAMES_PL[st],
        }
        ch.basic_publish(
            exchange=EX_ORDERS,
            routing_key=st,
            body=json.dumps(order, ensure_ascii=False),
        )
        print(f"  -> wyslano zlecenie #{counter}: {SERVICE_NAMES_PL[st]}")

    conn.close()


if __name__ == '__main__':
    main()
