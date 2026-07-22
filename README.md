# AGH_Distributed_Systems

Coursework for the **Distributed Systems** (*Systemy Rozproszone*) course at AGH University of Science and Technology.

The repository is organised by topic. `lab_*` folders contain in-class lab work; `zad_*` (and `lab+zad_*`) folders contain the graded assignments for the same topic.

## Contents

| Topic | Folders | Technologies |
|-------|---------|--------------|
| 1. Sockets | `lab+zad_1` | Python UDP/TCP sockets |
| 2. REST / HTTP | `lab_2`, `zad_2` | FastAPI, HTTP APIs |
| 3. RPC & serialization | `lab_3`, `zad_3` | gRPC, Apache Thrift, ZeroC ICE, HTTP/2 |
| 4. Message queues | `lab_4`, `zad_4` | RabbitMQ, Docker Compose |
| 5. Distributed computing | `lab_5`, `zad_5` | Ray, Kubernetes (kind) |
| 6. Coordination | `lab_6`, `zad_6` | Apache ZooKeeper |

## Notes

- Most Python projects are managed with [`uv`](https://docs.astral.sh/uv/) (`pyproject.toml` + `uv.lock`). Run them with `uv sync` then `uv run ...`.
- Services that need infrastructure (RabbitMQ, Ray, ZooKeeper) ship a `docker-compose.yaml` or setup scripts in their folder.
- See the `README.md` inside individual assignment folders for run instructions specific to each task.

## Excluded from version control

The following are intentionally not tracked (see `.gitignore`):

- The bundled Apache ZooKeeper binary distribution under `lab_6/` — download it separately.
- Submission archives (`Fabia-Jakub-*.zip`).
- Build/IDE artifacts (`__pycache__/`, `*.class`, `target/`, `out/`, `.idea/`) and `.env` files.
