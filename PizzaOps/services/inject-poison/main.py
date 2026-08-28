import pika
import json
import os

url = os.environ.get("AMQP_URL", "amqp://guest:guest@localhost:5672/")
conn = pika.BlockingConnection(pika.URLParameters(url))
ch = conn.channel()

ch.exchange_declare(exchange="orders", exchange_type="topic", durable=True)

order = {
    "id": "POISON-001",
    "customer": "The Ominous Stranger",
    "pizza": "Midnight Special",
    "toppings": ["mystery sauce"],
    "type": "meat",
    "poison": True,
}

ch.basic_publish(
    exchange="orders",
    routing_key="order.meat.normal",
    body=json.dumps(order),
    properties=pika.BasicProperties(delivery_mode=2),
)

print("☠️  Poison pizza injected — POISON-001 is now in the queue. Watch the workers.")
conn.close()
