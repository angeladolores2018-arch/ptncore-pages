import smtplib
from email.mime.text import MIMEText
import json
import time

LOG_FILE = ".ptn/ptn_fiverr_pipeline_log.jsonl"
EMAIL_HOST = "smtp.yourprovider.com"
EMAIL_PORT = 587
EMAIL_USER = "your@email.com"
EMAIL_PASS = "yourpassword"

from ptn_tracing import setup_tracing
tracer = setup_tracing("ptn-email-worker")

# Otomatik e-posta gönderimi (örnek Gmail SMTP ile)
def send_auto_email(to, subject, body):
    msg = MIMEText(body)
    msg['Subject'] = subject
    msg['From'] = EMAIL_USER
    msg['To'] = to
    with smtplib.SMTP(EMAIL_HOST, EMAIL_PORT) as server:
        server.starttls()
        server.login(EMAIL_USER, EMAIL_PASS)
        server.sendmail(EMAIL_USER, [to], msg.as_string())

# Logdan yeni teslim edilen siparişleri bul ve müşteriye otomatik e-posta gönder
def process_delivered_orders():
    sent_orders = set()
    try:
        with open(".ptn/ptn_fiverr_pipeline_email_sent.json", "r") as f:
            sent_orders = set(json.load(f))
    except:
        pass
    with open(LOG_FILE) as f:
        for line in f:
            event = json.loads(line)
            if event.get("step") == "delivered":
                order = event["order"]
                order_id = order["id"]
                buyer_email = order.get("buyer_email")
                if order_id not in sent_orders and buyer_email:
                    with tracer.start_as_current_span("send-auto-email") as s:
                        s.set_attribute("order.id", order_id)
                        s.set_attribute("recipient", buyer_email)
                        send_auto_email(
                            buyer_email,
                            "Your Fiverr Order Delivered!",
                            f"Hello {order['buyer']}, your order {order_id} has been delivered and payment received via PTN. Thank you!"
                        )
                    sent_orders.add(order_id)
    with open(".ptn/ptn_fiverr_pipeline_email_sent.json", "w") as f:
        json.dump(list(sent_orders), f)

if __name__ == "__main__":
    while True:
        process_delivered_orders()
        time.sleep(60)
