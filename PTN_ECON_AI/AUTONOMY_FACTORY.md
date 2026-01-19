# PTN GenAI Hibrit — Tam Otonom Ekonomik Fabrika (v1)

Bu katman “Smart Delegation” üstüne 3 kritik modül ekler:

1) **Inbound ingest**: email replies + SendGrid events + Stripe webhooks  
2) **AI Reply Agent**: gelen mesaja göre otomatik cevap / link / intake yönlendirme  
3) **Fulfillment Worker**: ödeme → teslimat → email delivery (JSON+MD ekleri)

Hepsi append-only JSONL log ile izlenir.

## 0) Dosyalar

- Webhooks server: `PTN_CORE/PTN_ECON_AI/ptn_autonomy_webhooks.py:1`
- Reply agent: `PTN_CORE/PTN_ECON_AI/ptn_reply_agent.py:1`
- Fulfillment worker: `PTN_CORE/PTN_ECON_AI/ptn_fulfillment_worker.py:1`
- Config template: `PTN_CORE/PTN_ECON_AI/autonomy_factory.template.json:1`
- One-click: `PTN_CORE/Φ_PTN_AUTONOMY_FACTORY_V1.sh:1`
- Webhook one-click: `PTN_CORE/Φ_PTN_AUTONOMY_WEBHOOKS_V1.sh:1`

## 1) İlk Çalıştırma (Dry Run)

1) Orchestrator (1 cycle):
- `bash PTN_CORE/Φ_PTN_AUTONOMY_FACTORY_V1.sh apply`

2) Webhook server (daemon gibi, ayrı terminal):
- `bash PTN_CORE/Φ_PTN_AUTONOMY_WEBHOOKS_V1.sh`

İlk çalıştırmada config otomatik oluşur:
- `PTN_CORE/.ptn_runtime/PTN_CONFIG/autonomy_factory.json`

## 2) Webhook Güvenliği

Config’te `auth.bearer_token_env` varsayılanı:
- `PTN_WEBHOOK_BEARER_TOKEN`

Sunucu internet’e açılacaksa mutlaka token ayarla:
- `export PTN_WEBHOOK_BEARER_TOKEN="random-long-secret"`

Webhook çağrılarında header:
- `Authorization: Bearer <token>`

## 3) Email Gönderimi Açmak

Config:
- `"mode": "send"`
- `"email.enabled": true`

SendGrid:
- `export SENDGRID_API_KEY="..."`

SMTP:
- `export SMTP_PASSWORD="..."`

## 4) Stripe

Config:
- `"stripe.enabled": true`
- `STRIPE_WEBHOOK_SECRET` env var (webhook signature verify)
- `STRIPE_SECRET_KEY` (checkout/payment link oluşturma vNext; v1’de sadece webhook ingest + order state)

Webhook endpoint:
- `POST /webhooks/stripe`

Orders log:
- `PTN_CORE/PTN_ORDERS/orders.jsonl`

## 5) Paid → Delivery

Fulfillment worker `orders.jsonl` içinden `status=paid` olanları alır.
Intake alanları yoksa `needs_intake` yazar ve (send modunda) intake linki mail atar.

Teslimat scripti:
- `PTN_CORE/Φ_PTN_HEPHAESTUS_DELIVERY_FORGE_V1.sh:1`

## 6) Kill Switch

Smart Delegation kill-switch:
- `PTN_CORE/.ptn_runtime/PTN_LOCKS/SMART_DELEGATION_KILLSWITCH.lock`

Webhook/worker seviyesinde ayrıca email provider’ı kapatmak için:
- config’te `"email.enabled": false`

