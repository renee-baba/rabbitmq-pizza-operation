# Day 2 Build Plan

## What we built on Day 1 (and how it maps forward)

| Day 1 thing | Day 2 equivalent |
|---|---|
| `send.py` — publishes to a named queue directly | `order-generator` — publishes to a **topic exchange** instead |
| `receive.py` — consumes from a queue | `oven-worker` — consumes from a queue **bound to an exchange** |
| `worker.py` — manual ack, prefetch=1, simulated work | `oven-worker` uses the exact same pattern |
| Two workers sharing one queue (competing consumers) | `docker compose up --scale oven-worker=3` |
| `AMQP_URL` env var + `depends_on: service_healthy` | Same pattern in every new service |
| `tutorials/Dockerfile` | Each service gets an identical Dockerfile |

The new idea Day 1 didn't cover: **exchanges**. On Day 1 we published directly to a queue
(`routing_key="hello"`). Day 2 introduces two exchange types:
- **Topic exchange** (`orders`) — routes by pattern, e.g. `order.veggie.*` → `kitchen.veggie`
- **Fanout exchange** (`events`) — copies every message to every bound queue (for the dashboard)

---

## File structure after Day 2

```
PizzaOps/
  docker-compose.yml        ← add 3 new services here
  tutorials/                ← Day 1 code, untouched
  services/
    order-generator/
      Dockerfile
      requirements.txt
      main.py
    oven-worker/
      Dockerfile
      requirements.txt
      main.py
    delivery/
      Dockerfile
      requirements.txt
      main.py
```

---

## RabbitMQ topology being built

```
order-generator
    │
    │  routing key: order.veggie.normal
    │                order.meat.normal
    ▼
[orders — topic exchange]
    │
    ├── order.veggie.*  ──▶  [kitchen.veggie]  ──▶  oven-worker(s)
    │                                                     │
    └── order.meat.*   ──▶  [kitchen.meat]    ──▶  oven-worker(s)
                                                         │
                                                         ▼
                                                   [pizza.ready]
                                                         │
                                                         ▼
                                                     delivery
                                                         │
                                     ┌───────────────────┘
                                     │  (every service publishes here too)
                                     ▼
                              [events — fanout exchange]
                                     │
                                     └──▶  (dashboard in Day 3)
```

---

## Service by service

### 1. order-generator

**What it does:** loops forever, invents a random order every 2–3 seconds, publishes it.

**Key decisions:**
- Declares the `orders` topic exchange (type=topic, durable=True)
- Routing key is `order.{veggie|meat}.normal` — this is what the exchange uses to route
- Order payload is JSON: `{id, customer, pizza, toppings, type}`
- Also declares the `events` fanout exchange and publishes `{stage: "ordered", order_id, timestamp}`
- Does NOT declare any queues — that's the workers' job

**Why no queue declaration here?** In AMQP, the producer only needs to know the exchange
and routing key. Queues are declared by consumers. This keeps services decoupled.

---

### 2. oven-worker

**What it does:** consumes from both kitchen queues, sleeps to simulate cooking, publishes result.

**Key decisions:**
- Declares `kitchen.veggie` and `kitchen.meat` queues (durable)
- Binds them to the `orders` exchange with wildcard routing keys:
  - `kitchen.veggie` ← `order.veggie.*`
  - `kitchen.meat`   ← `order.meat.*`
- `prefetch_count=1` — same as worker.py from Tutorial 2: "only give me one ticket at a time"
- `auto_ack=False` + manual `basic_ack` — same as Tutorial 2: if the worker dies mid-cook, RabbitMQ redelivers
- Sleeps 3–8 seconds (randomized) then publishes finished order to `pizza.ready` queue
- Publishes two events: `{stage: "cooking"}` when it starts, `{stage: "cooked"}` when done

**This is Tutorial 2's worker.py with exchanges added.** The ack/prefetch logic is identical.

**Scaling:** because all workers bind to the SAME queues, `docker compose up --scale oven-worker=3`
gives you 3 competing consumers on kitchen.veggie and kitchen.meat automatically.

---

### 3. delivery

**What it does:** consumes finished pizzas from `pizza.ready`, logs delivery.

**Key decisions:**
- Declares and consumes `pizza.ready` (durable)
- Manual ack, prefetch=1 (same pattern as oven-worker)
- Publishes `{stage: "delivered"}` to the events fanout

---

## docker-compose.yml changes

Add three new service blocks — same shape as the tutorial service:

```yaml
order-generator:
  build: ./services/order-generator
  environment:
    AMQP_URL: amqp://guest:guest@rabbitmq:5672/
  depends_on:
    rabbitmq:
      condition: service_healthy

oven-worker:
  build: ./services/oven-worker
  environment:
    AMQP_URL: amqp://guest:guest@rabbitmq:5672/
  depends_on:
    rabbitmq:
      condition: service_healthy

delivery:
  build: ./services/delivery
  environment:
    AMQP_URL: amqp://guest:guest@rabbitmq:5672/
  depends_on:
    rabbitmq:
      condition: service_healthy
```

The tutorial service stays as-is with `profiles: ["tutorial"]` so it doesn't start with `docker compose up`.

---

## Build order

1. Create `services/` directory and the three service folders
2. Write `Dockerfile` and `requirements.txt` for each (identical to `tutorials/Dockerfile`)
3. Write `main.py` for each service
4. Update `docker-compose.yml`
5. `docker compose build`
6. `docker compose up` and watch the management UI

---

## How to verify it's working

- Management UI → Exchanges: should see `orders` (topic) and `events` (fanout)
- Management UI → Queues: should see `kitchen.veggie`, `kitchen.meat`, `pizza.ready` filling and draining
- Logs: `docker compose logs -f` should show orders flowing through all three services
- Scale: `docker compose up --scale oven-worker=3` → management UI shows 3 consumers on kitchen queues
