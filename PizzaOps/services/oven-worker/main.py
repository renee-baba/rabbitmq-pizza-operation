import pika
import json
import os
import random
import time

def main():
    url = os.environ.get("AMQP_URL", "amqp://guest:guest@localhost:5672/")
    connection = pika.BlockingConnection(pika.URLParameters(url))
    channel = connection.channel()

    # Exchanges
    channel.exchange_declare(exchange="orders", exchange_type="topic", durable=True)
    channel.exchange_declare(exchange="events", exchange_type="fanout", durable=True)
    channel.exchange_declare(exchange="burnt", exchange_type="fanout", durable=True)

    # Kitchen queues — DLX routes nacked messages to the burnt exchange
    dlx_args = {"x-dead-letter-exchange": "burnt"}
    channel.queue_declare(queue="kitchen.veggie", durable=True, arguments=dlx_args)
    channel.queue_declare(queue="kitchen.meat",   durable=True, arguments=dlx_args)
    channel.queue_bind(queue="kitchen.veggie", exchange="orders", routing_key="order.veggie.*")
    channel.queue_bind(queue="kitchen.meat",   exchange="orders", routing_key="order.meat.*")

    # pizza.ready queue — delivery service will consume from here
    channel.queue_declare(queue="pizza.ready", durable=True)

    # Only take one order at a time — same as worker.py in Tutorial 2
    channel.basic_qos(prefetch_count=1)

    def callback(ch, method, properties, body):
        order = json.loads(body)
        try:
            if order.get("poison"):
                raise RuntimeError(f"contaminated ingredients in order {order['id']}")

            cook_time = random.uniform(3, 8)
            print(f"[🍕] Cooking {order['id']}: {order['pizza']} for {order['customer']} ({cook_time:.1f}s)...")

            event = {"stage": "cooking", "order_id": order["id"], "timestamp": time.time()}
            ch.basic_publish(exchange="events", routing_key="", body=json.dumps(event))

            time.sleep(cook_time)

            if random.random() < 0.1:
                print(f"[🔥] BURNT {order['id']}: {order['pizza']} — nacking to dead-letter")
                event = {"stage": "burnt", "order_id": order["id"], "timestamp": time.time()}
                ch.basic_publish(exchange="events", routing_key="", body=json.dumps(event))
                ch.basic_nack(delivery_tag=method.delivery_tag, requeue=False)
                return

            ch.basic_publish(
                exchange="",
                routing_key="pizza.ready",
                body=json.dumps(order),
                properties=pika.BasicProperties(delivery_mode=2),
            )

            event = {"stage": "cooked", "order_id": order["id"], "timestamp": time.time()}
            ch.basic_publish(exchange="events", routing_key="", body=json.dumps(event))

            ch.basic_ack(delivery_tag=method.delivery_tag)
            print(f"[✓] Order {order['id']} ready!")

        except Exception as e:
            print(f"[☠️] Cannot process {order.get('id', '?')}: {e} — sending to dead letter")
            ch.basic_nack(delivery_tag=method.delivery_tag, requeue=False)

    channel.basic_consume(queue="kitchen.veggie", on_message_callback=callback)
    channel.basic_consume(queue="kitchen.meat",   on_message_callback=callback)

    print("Oven worker ready. Waiting for orders...")
    channel.start_consuming()

if __name__ == "__main__":
    main()
