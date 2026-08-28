import pika
import json
import os
import random
import time
import uuid

VEGGIE_PIZZAS = ["Margherita", "Garden Delight", "Truffle Mushroom", "Spinach Supreme", "Mediterranean"]
MEAT_PIZZAS = ["Pepperoni Classic", "BBQ Chicken", "Meat Lovers", "Prosciutto", "Salami Smash"]
TOPPINGS = ["extra cheese", "jalapeños", "black olives", "sun-dried tomatoes", "caramelized onions", "roasted garlic"]
CUSTOMERS = ["Alice", "Bob", "Charlie", "Diana", "Eve", "Frank", "Grace", "Hank"]

def main():
    url = os.environ.get("AMQP_URL", "amqp://guest:guest@localhost:5672/")
    connection = pika.BlockingConnection(pika.URLParameters(url))
    channel = connection.channel()

    channel.exchange_declare(exchange="orders", exchange_type="topic", durable=True)
    channel.exchange_declare(exchange="events", exchange_type="fanout", durable=True)

    print("Order generator started. Sending orders every 2-3 seconds...")

    while True:
        pizza_type = random.choice(["veggie", "meat"])
        pizza_name = random.choice(VEGGIE_PIZZAS if pizza_type == "veggie" else MEAT_PIZZAS)

        order = {
            "id": str(uuid.uuid4())[:8],
            "customer": random.choice(CUSTOMERS),
            "pizza": pizza_name,
            "toppings": random.sample(TOPPINGS, k=random.randint(1, 3)),
            "type": pizza_type,
        }

        routing_key = f"order.{pizza_type}.normal"
        channel.basic_publish(
            exchange="orders",
            routing_key=routing_key,
            body=json.dumps(order),
            properties=pika.BasicProperties(delivery_mode=2),
        )
        print(f"[→] Order {order['id']}: {order['pizza']} for {order['customer']} [{routing_key}]")

        event = {"stage": "ordered", "order_id": order["id"], "timestamp": time.time()}
        channel.basic_publish(exchange="events", routing_key="", body=json.dumps(event))

        time.sleep(random.uniform(2, 3))

if __name__ == "__main__":
    main()
