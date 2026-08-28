import threading
import pika
import json
import os
import time
from collections import defaultdict, deque
from rich.live import Live
from rich.table import Table
from rich.panel import Panel
from rich.layout import Layout
from rich.text import Text
from rich.align import Align
from rich import box

counters = defaultdict(int)
recent = deque(maxlen=30)
lock = threading.Lock()

STAGES = [
    ("ordered",   "📋", "white"),
    ("cooking",   "🍕", "yellow"),
    ("cooked",    "✅", "green"),
    ("delivered", "🛵", "cyan"),
    ("burnt",     "🔥", "red"),
]
STAGE_EMOJI = {s: e for s, e, _ in STAGES}


def consume(url):
    conn = pika.BlockingConnection(pika.URLParameters(url))
    ch = conn.channel()
    ch.exchange_declare(exchange="events", exchange_type="fanout", durable=True)
    q = ch.queue_declare(queue="", exclusive=True).method.queue
    ch.queue_bind(queue=q, exchange="events", routing_key="")

    def on_message(ch, method, props, body):
        evt = json.loads(body)
        stage = evt.get("stage", "?")
        oid = evt.get("order_id", "?")
        emoji = STAGE_EMOJI.get(stage, "❓")
        with lock:
            counters[stage] += 1
            recent.appendleft(f"{emoji}  {stage:<10} {oid}")
        ch.basic_ack(delivery_tag=method.delivery_tag)

    ch.basic_consume(queue=q, on_message_callback=on_message)
    ch.start_consuming()


def build():
    with lock:
        snap_counters = dict(counters)
        snap_recent = list(recent)

    # ── counts table ──────────────────────────────────────────────
    table = Table(box=box.SIMPLE_HEAVY, show_header=False, padding=(0, 2), expand=True)
    table.add_column("stage", style="bold", no_wrap=True)
    table.add_column("count", justify="right", min_width=6)

    total = sum(snap_counters.values())
    for stage, emoji, color in STAGES:
        n = snap_counters.get(stage, 0)
        bar_filled = int((n / total * 20) if total else 0)
        bar = "█" * bar_filled + "░" * (20 - bar_filled)
        table.add_row(
            Text(f"{emoji}  {stage}", style=color),
            Text(f"{bar}  {n}", style=f"bold {color}"),
        )

    # ── recent feed ───────────────────────────────────────────────
    feed_lines = snap_recent if snap_recent else ["[dim](waiting for events…)[/dim]"]
    feed = "\n".join(feed_lines)

    # ── layout ────────────────────────────────────────────────────
    layout = Layout()
    layout.split_column(
        Layout(name="header", size=3),
        Layout(name="body"),
        Layout(name="footer", size=1),
    )
    layout["body"].split_row(
        Layout(Panel(table, title="[bold blue]Counts[/bold blue]", border_style="blue"), ratio=2),
        Layout(Panel(feed, title="[bold yellow]Live feed[/bold yellow]", border_style="yellow"), ratio=3),
    )
    layout["header"].update(
        Panel(
            Align.center(Text("🍕  PizzaOps Live Dashboard  🍕", style="bold magenta")),
            border_style="magenta",
        )
    )
    layout["footer"].update(
        Align.center(Text(f"total events: {total}  ·  press ctrl-c to exit", style="dim"))
    )
    return layout


url = os.environ.get("AMQP_URL", "amqp://guest:guest@localhost:5672/")
threading.Thread(target=consume, args=(url,), daemon=True).start()

with Live(build(), refresh_per_second=4, screen=True) as live:
    while True:
        live.update(build())
        time.sleep(0.25)
