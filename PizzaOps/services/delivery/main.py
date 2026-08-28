import pika
import json
import os
import time

def main():
    url = os.environ.get("AMQP_URL", "amqp://guest:guest@localhost:5672/")
    connection = pika.BlockingConnection(pika.URLParameters(url))
    channel = connection.channel()

    channel.exchange_declare(exchange="events", exchange_type="fanout", durable=True)
    channel.queue_declare(queue="pizza.ready", durable=True)

    channel.basic_qos(prefetch_count=1)

    def callback(ch, method, properties, body):
        order = json.loads(body)
        print(f"[🛵] Delivering {order['id']}: {order['pizza']} to {order['customer']}!")

        event = {"stage": "delivered", "order_id": order["id"], "timestamp": time.time()}
        ch.basic_publish(exchange="events", routing_key="", body=json.dumps(event))

        ch.basic_ack(delivery_tag=method.delivery_tag)

    channel.basic_consume(queue="pizza.ready", on_message_callback=callback)
    print("Delivery service ready. Waiting for pizzas...")
    channel.start_consuming()

if __name__ == "__main__":
    main()

