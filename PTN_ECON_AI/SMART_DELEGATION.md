# PTN GenAI Hibrit — Smart Delegation (v1)

Bu modül “approval queue” ile boğmadan **gerçek otonomi** sağlar:

- Lead ingest (API/RSS/import; *ToS-ihlal eden scraping yok*)
- Skorlama → **auto-send** (yüksek skor) / **approval queue** (orta skor) / skip (düşük skor)
- Audit trail (JSONL) + run raporu (SUMMARY/REPORT)
- Haftalık özet (tek dosya)

> Not: Bu repo içindeki eski “manual-only / no auto-send” akışları korunur. Smart Delegation varsayılan olarak **DRY RUN** modunda başlar; “send” açmak operatör sorumluluğundadır.

## Hızlı Başlangıç

1) İlk çalıştırma (config otomatik oluşur):
- `bash Φ_PTN_SMART_DELEGATION_V1.sh apply`

Config yolu:
- `PTN_CORE/.ptn_runtime/PTN_CONFIG/smart_delegation.json`

Şablon:
- `PTN_CORE/PTN_ECON_AI/smart_delegation.template.json`

2) Gerçek gönderime geçmek için:
- Config’te `"mode": "send"`
- Config’te `"email": { "enabled": true, ... }`

SendGrid için:
- `export SENDGRID_API_KEY="..."`

SMTP için:
- `export SMTP_PASSWORD="..."`

3) Haftalık özet:
- `bash Φ_PTN_SMART_DELEGATION_V1.sh digest`
  - Dosya üretir: `PTN_CORE/PTN_LEADS/weekly_summary_YYYY-WW.md`

## Güvenlik / Kontrol

### Kill-switch
Auto-send’i anında durdurmak için şu dosyayı oluştur:
- `PTN_CORE/.ptn_runtime/PTN_LOCKS/SMART_DELEGATION_KILLSWITCH.lock`

Bu dosya varsa, config “send” olsa bile sistem **dry_run** moduna düşer.

### Suppression list (opt-out / block)
Varsayılan suppression list:
- `PTN_CORE/PTN_LEADS/suppression_list.txt`

İçerik (satır başına bir değer):
- `lead_id` veya email (lowercase)

## Lead Kaynakları (v1)

Config’te `lead_sources`:
- `upwork_rss`: RSS URL listesi (sadece lead keşfi; Upwork içinde auto-message yok)
- `google_places`: Places API ile lead keşfi (email vermez; “website/maps link” üretir)
- `import_jsonl`: dış JSONL dosyalarını içe aktarır (senin ürettiğin/sağladığın lead listeleri)

### Geo hedefleme: Avrupa + çevresi + global
`google_places` içinde iki yöntem var:
- Basit: `queries` listesi
- Önerilen: `packs` + `pack_rotation` (örn. günlük Avrupa→near→global rotasyonu)

Config örneği (özet):
- `pack_rotation.mode`: `daily|fixed|all`
- `pack_rotation.packs_per_run`: her çalıştırmada kaç pack
- `packs[].name`: `europe`, `near_europe`, `global` gibi

## Çıktılar

Run raporları:
- `PTN_CORE/.ptn_runtime/PTN_REPORTS/SMART_DELEGATION/<STAMP>/SUMMARY.txt`
- `PTN_CORE/.ptn_runtime/PTN_REPORTS/SMART_DELEGATION/<STAMP>/REPORT.json`

Run artefaktları:
- `.../ARTIFACTS/candidates.jsonl` (skor + karar)
- `.../ARTIFACTS/approval_queue.jsonl` (taslak mesajlar)
- `.../ARTIFACTS/send_log.jsonl` (dry_run/sent/failed)
- `.../ARTIFACTS/config_used.json` (secret fingerprint’ler ile sanitize)

Kalıcı approval queue:
- `PTN_CORE/PTN_LEADS/approval_queue_YYYYMMDD.jsonl`

## “Tam Otonom Fabrika” Roadmap (v1 → vNext)

v1 (bu PR):
- Smart delegation + auto-send (email) + approval queue + haftalık özet
- Lead ingest (RSS/API/import)

vNext (modüler eklenti katmanları):
- Inbound webhook server (email replies → `inbound_messages.jsonl`)
- AI reply agent (gateway/OpenAI provider)
- Proposal template + Stripe payment link + webhook (paid → delivery)
- Delivery worker (paid order → `Φ_PTN_HEPHAESTUS_DELIVERY_FORGE_V1.sh` + email delivery)
