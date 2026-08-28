# How Kafka Would Have Handled PizzaOps Differently

## The core difference: queue vs. log

RabbitMQ is a **message queue** — messages are handed to a consumer and deleted once acked. The broker is responsible for routing and delivery.

Kafka is a **log** — messages are written to an append-only log and stay there. Consumers read from the log at their own pace by tracking an offset (their position in the log). Nothing is deleted on consumption.

---

## Mapping PizzaOps onto Kafka

### The orders exchange → Kafka topics

In RabbitMQ, `order-generator` publishes to an `orders` topic exchange and routing keys (`order.veggie.*`) determine which queue gets the message.

In Kafka there are no exchanges or routing keys. You'd publish directly to topics — probably `orders-veggie` and `orders-meat`. The producer decides the topic; there's no broker-side routing logic.

### Competing oven-workers → consumer groups

In RabbitMQ, three workers share a queue automatically. RabbitMQ round-robins messages across whoever is connected.

In Kafka, you'd put all three workers in the same **consumer group**. Kafka assigns partitions to consumers — e.g. worker-1 owns partition 0, worker-2 owns partition 1. Only one consumer per partition at a time, so scaling is bounded by partition count. You'd need at least 3 partitions to use 3 workers.

### Manual ack → offset commit

In RabbitMQ, a worker acks a specific message. The broker tracks per-message delivery state.

In Kafka, a worker commits an **offset** — its position in the log. If worker-2 dies mid-cook, Kafka reassigns its partition to another worker, which re-reads from the last committed offset and reprocesses. Same at-least-once guarantee, different mechanism.

### Dead-letter queue → manual

RabbitMQ has native dead-letter exchange support — you configure `x-dead-letter-exchange` on a queue and nacked messages are routed automatically.

Kafka has no native DLQ. You implement it yourself: catch the error in the consumer and publish the failed message to a separate `burnt-orders` topic. More code, more control.

### The events fanout → separate topic, multiple consumer groups

In RabbitMQ, the `events` fanout exchange copies every message to every bound queue — each consumer gets its own copy automatically.

In Kafka, you'd publish events to an `events` topic. Each service that wants to consume events (dashboard, inspector) would use a **different consumer group**, so each gets its own independent offset and reads all events. Same result, but you manage the consumer groups explicitly.

---

## The big tradeoff

| | RabbitMQ | Kafka |
|---|---|---|
| Message lifetime | Gone after ack | Retained (configurable — days, forever) |
| Replay | Not possible | Yes — rewind offset to any point |
| Routing | Exchange + binding rules | Producer chooses topic directly |
| Dead-lettering | Built in | DIY |
| Throughput | Moderate | Very high |
| Best for | Task queues, work distribution, RPC | Event streams, audit logs, replay, analytics |

**Replay** is the killer Kafka feature PizzaOps doesn't use. If you stored every order event in Kafka, you could replay the entire day's orders to rebuild state, backfill a new service, or debug what happened. With RabbitMQ, once a message is acked it's gone forever.

For PizzaOps — a work queue where tasks are distributed and completed — RabbitMQ is the right tool. If you wanted a full audit log of every pizza ever ordered, or wanted a new service to catch up on historical orders, Kafka would pull ahead.
