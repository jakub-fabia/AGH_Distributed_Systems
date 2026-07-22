# SR zad_4 -- Agencje kosmiczne / Przewoznicy / Administrator (RabbitMQ)

## Wymagania
- Docker (RabbitMQ uruchamiany z `docker-compose.yaml`).
- `uv` (projekt zarzadzany przez `pyproject.toml` + `uv.lock`).

## Uruchomienie RabbitMQ
```bash
docker compose up -d
# UI:  http://localhost:15672  (kalo / kalo)
```

## Scenariusz prezentacji
Otworz 5 terminali (lub kart tmuxa) i uruchom kolejno:

```bash
# 1. Administrator (musi byc pierwszy, jezeli chcemy zlapac wszystkie kopie wiadomosci)
uv run python admin.py

# 2. Przewoznik 1: osoby + ladunek
uv run python przewoznik.py Przewoznik1 persons cargo

# 3. Przewoznik 2: ladunek + satelita
uv run python przewoznik.py Przewoznik2 cargo satellite

# 4. Agencja 1
uv run python agencja.py Agencja1

# 5. Agencja 2
uv run python agencja.py Agencja2
```

W oknie agencji wybiera sie typ zlecenia (1 = osoby, 2 = ladunek, 3 = satelita).
W oknie administratora wybiera sie tryb broadcastu (1 = do Agencji,
2 = do Przewoznikow, 3 = do wszystkich) i wpisuje tresc.

## Pliki
| Plik             | Rola                                                                 |
|------------------|----------------------------------------------------------------------|
| `common.py`      | parametry polaczenia, nazwy exchange'y, deklaracja topologii         |
| `agencja.py`     | klient agencji (publikuje zlecenia, slucha potwierdzen + broadcast)  |
| `przewoznik.py`  | klient przewoznika (konsumuje 2 wybrane typy zlecen, potwierdza)     |
| `admin.py`       | spy na 3 exchange'ach (kopie wszystkich wiadomosci) + broadcast      |
| `schemat.md`     | schemat dzialania systemu (Mermaid)                                  |
| `docker-compose.yaml` | RabbitMQ z plugin management                                    |

## Kluczowe wlasciwosci

- **Jedno zlecenie = jeden przewoznik.** Wszyscy przewoznicy obslugujacy
  dany typ uslugi konsumuja z jednej wspoldzielonej kolejki
  (`orders_persons` / `orders_cargo` / `orders_satellite`) z
  `prefetch_count=1`. RabbitMQ rozdaje wiadomosc do najszybszego wolnego
  konsumenta i wiadomosc znika z kolejki po `ack` -- zaden inny przewoznik
  jej nie dostanie.

- **Identyfikacja zlecenia.** Zlecenie zawiera pole `agency` i `order_id`
  (numer wewnetrzny nadawany przez agencje, niezalezny od pozostalych
  agencji). Potwierdzenie zwraca te same pola.

- **Adresacja potwierdzen.** Potwierdzenie idzie do exchange'a
  `confirmations` z routing-key rownym nazwie agencji. Tylko kolejka tej
  agencji jest zbindowana z tym kluczem.

- **Administrator -- kopie wiadomosci.** Trzy kolejki spy
  (`admin_all_orders`, `admin_all_confirmations`, `admin_all_broadcasts`)
  zbindowane wzorcem `#` -- exchange topic z takim wzorcem przekazuje
  wszystko, co go przejdzie.

- **Administrator -- broadcasty.** 3 routing-keye: `agencies`, `carriers`,
  `all`. Kolejka kazdej agencji jest zbindowana zarowno z `agencies`, jak
  i z `all`. Kolejka kazdego przewoznika -- z `carriers` i `all`.

Pelny schemat polaczen patrz `schemat.md`.
