import pika
import json
import os

MOURNFUL_COMMENTS = [
    "a tragedy.",
    "it had so much potential.",
    "the toppings were perfect too.",
    "we will remember it fondly.",
    "the customer will not be pleased.",
    "another one lost to the flames.",
]

def main():
    url = os.environ.get("AMQP_URL", "amqp://guest:guest@localhost:5672/")
    connection = pika.BlockingConnection(pika.URLParameters(url))
    channel = connection.channel()

    channel.exchange_declare(exchange="burnt", exchange_type="fanout", durable=True)
    channel.queue_declare(queue="burnt-pizzas", durable=True)
    channel.queue_bind(queue="burnt-pizzas", exchange="burnt", routing_key="")

    channel.basic_qos(prefetch_count=1)

    import random
    def callback(ch, method, properties, body):
        order = json.loads(body)
        comment = random.choice(MOURNFUL_COMMENTS)
        print(f"[😢] Burnt pizza report — {order['id']}: {order['pizza']} for {order['customer']}. {comment}")
        ch.basic_ack(delivery_tag=method.delivery_tag)

    channel.basic_consume(queue="burnt-pizzas", on_message_callback=callback)
    print("Food safety inspector on duty. Watching for burnt pizzas...")
    channel.start_consuming()

if __name__ == "__main__":
    main()
