# PizzaOps

A three-day RabbitMQ learning project. Pizza orders flow through a topic exchange, get cooked by competing worker processes, and are delivered — or occasionally burnt and routed to a dead-letter queue.

## Architecture

```
order-generator
    │
    │  routing key: order.veggie.normal / order.meat.normal
    ▼
[orders — topic exchange]
    │
    ├── order.veggie.*  ──▶  [kitchen.veggie]  ──▶  oven-worker(s)
    │                                                     │
    └── order.meat.*   ──▶  [kitchen.meat]    ──▶  oven-worker(s)
                                                         │
                                          ┌──────────────┴──────────────┐
                                          │ 90% cooked                  │ 10% burnt
                                          ▼                             ▼
                                    [pizza.ready]              [burnt — DLX fanout]
                                          │                             │
                                          ▼                             ▼
                                       delivery                  [burnt-pizzas]
                                          │                             │
                                          └──────────┬─────────────────┘
                                                     │  (all services publish here)
                                                     ▼
                                          [events — fanout exchange]
                                                     │
                                                     └──▶  dashboard
```

## Services

| Service | What it does |
|---|---|
| `order-generator` | Publishes random pizza orders every 2–3 s to the `orders` topic exchange |
| `oven-worker` | Consumes from both kitchen queues, sleeps 3–8 s, publishes result; 10% chance of burning |
| `delivery` | Consumes `pizza.ready`, logs delivery, publishes `delivered` event |
| `inspector` | Consumes `burnt-pizzas` dead-letter queue, logs mournfully |
| `dashboard` | Terminal UI consuming the `events` fanout — live counts and feed |

## Running

**Requirements:** Docker + Docker Compose

```bash
# Start the full stack (3 oven workers for visible pizza.ready depth)
docker compose up --scale oven-worker=3

# Watch logs
docker compose logs -f

# Open the management UI
open http://localhost:15672   # guest / guest

# Launch the live dashboard in a separate terminal
docker compose run --rm dashboard
```

## The chaos drill

This is the most important lesson of the project.

**Setup:** run the stack with 3 workers and watch the oven-worker logs:
```bash
docker compose logs -f oven-worker
```

**Step 1 — kill a worker mid-cook:**
```bash
docker compose kill pizzaops-oven-worker-2
```
Watch the logs: the order that was in-progress on worker-2 reappears on worker-1 or worker-3 within seconds. RabbitMQ held the message unacked and redelivered it when the connection dropped.

**Step 2 — try the same with `auto_ack=True`:**

In `services/oven-worker/main.py`, change the `basic_consume` calls:
```python
channel.basic_consume(queue="kitchen.veggie", on_message_callback=callback, auto_ack=True)
channel.basic_consume(queue="kitchen.meat",   on_message_callback=callback, auto_ack=True)
```
Rebuild and restart: `docker compose up --scale oven-worker=3 --build -d`

Kill a worker mid-cook again. This time the order vanishes — no redelivery, no burnt-pizza route, nothing. The customer never gets their pizza.

**Why:** `auto_ack=True` tells RabbitMQ to consider the message delivered the moment it leaves the broker. The worker hadn't finished — or even started — cooking, but the message is gone. Manual ack + prefetch=1 is the correct pattern for any work queue where losing a task in flight is unacceptable.

## Day-by-day summary

| Day | Concept introduced |
|---|---|
| 1 | Named queues, competing consumers, manual ack, prefetch |
| 2 | Topic exchange, fanout exchange, dead-letter queues |
| 3 | Chaos/failure modes, terminal dashboard, full observability |
