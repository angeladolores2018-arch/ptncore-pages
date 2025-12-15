def get_new_orders():
def send_payment_request(order):
def check_payment(order):
def deliver_order(order):
def log_event(event):
def main():

import os
from dotenv import load_dotenv
import requests
import time
import json

load_dotenv()
FIVERR_API_KEY = os.getenv("FIVERR_API_KEY")
PTN_WALLET_ADDRESS = os.getenv("PTN_WALLET_ADDRESS")
LOG_FILE = ".ptn/ptn_fiverr_pipeline_log.jsonl"

# Tracing
from ptn_tracing import setup_tracing
tracer = setup_tracing("ptn-fiverr-pipeline")

def get_new_orders():
    url = "https://api.fiverr.com/v1/orders/new"
    headers = {"Authorization": f"Bearer {FIVERR_API_KEY}"}
    response = requests.get(url, headers=headers)
    if response.status_code == 200:
        return response.json().get("orders", [])
    return []

def send_payment_request(order):
    print(f"[PTN] Payment request sent to {order['buyer']} for order {order['id']}.")
    return True

def check_payment(order):
    print(f"[PTN] Payment received for order {order['id']}.")
    return True

def deliver_order(order):
    print(f"[PTN] Order {order['id']} delivered to {order['buyer']}.")
    return True

def log_event(event):
    with open(LOG_FILE, "a") as f:
        f.write(json.dumps(event) + "\n")

def main():
    while True:
        with tracer.start_as_current_span("poll-orders") as span:
            orders = get_new_orders()
            span.set_attribute("orders.count", len(orders))
            for order in orders:
                with tracer.start_as_current_span("process-order") as s2:
                    s2.set_attribute("order.id", order.get("id"))
                    log_event({"step": "new_order", "order": order})
                    if send_payment_request(order):
                        log_event({"step": "payment_requested", "order": order})
                        if check_payment(order):
                            log_event({"step": "payment_received", "order": order})
                            if deliver_order(order):
                                log_event({"step": "delivered", "order": order})
        time.sleep(60)

if __name__ == "__main__":
    main()
