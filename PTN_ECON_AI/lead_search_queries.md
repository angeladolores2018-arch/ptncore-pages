# Lead Search Queries (Manual, Compliant)

Goal: build a daily list of 10 relevant prospects without scraping gated/paid content or violating ToS. Use public sources and manual collection. If an API requires a key, only use it if you already have a key and the API terms allow your use.

## What to Capture (Minimum)
- `lead_id`: stable identifier (e.g., `lead_acme_base_001`)
- `name`: project/org name
- `channel`: where you will reach them (x, email, upwork, fiverr, discord, github, website)
- `contact`: handle or URL (avoid emails unless you have consent)
- `offer_sku`: default `PTN-DD-SNAPSHOT-24H`
- `notes`: why they are a fit + where you found them
- `pii`: `true` only if you store personal contact info
- `consent`: `true` only if you have permission to store/contact

## Public Directories (Manual)
### Product/Startup directories
- Search query ideas:
  - `site:producthunt.com "web3" "protocol"`
  - `site:wellfound.com blockchain operations`
  - `site:crunchbase.com "web3" "token" "protocol"` (respect access rules)
- Manual method:
  - Open 10 listings
  - Capture project name + website + public handle
  - Add 1 sentence of relevance

### GitHub (Public repos/orgs)
- Search query ideas:
  - `site:github.com org web3 protocol tokenomics`
  - `site:github.com "whitepaper" "token"`
  - `site:github.com "contracts" "audit"`
- Manual method:
  - Open org/repo
  - Capture org name + website + public contact links
  - Do not scrape emails from commit history

## Communities (Manual, No Mass DM)
### Discord / Telegram / Forums
- Search query ideas:
  - `"Join Discord" "token" "community"`
  - `site:discord.com/invite protocol`
- Manual method:
  - Join only when permitted
  - Identify public roles (mods/community managers)
  - Use one-to-one respectful outreach; no blasting

## Newsletters / Release Feeds (Public)
- Search query ideas:
  - `site:mirror.xyz token launch`
  - `site:substack.com web3 weekly`
  - `site:medium.com "tokenomics" "launch"`
- Manual method:
  - Pull 10 projects mentioned this week
  - Capture public links only

## Freelance Marketplaces (Manual)
- Upwork search ideas:
  - `on-chain research`
  - `token analysis`
  - `crypto due diligence`
- Fiverr search ideas:
  - `blockchain research`
  - `crypto report`
- Manual method:
  - Only respond to relevant posts
  - Keep the pitch evidence-first and no-advice

## Strong Fit Signals (Pick 1–2)
- They are preparing a token launch / update and need transparency reports.
- They have a community asking questions about holders/flows/concentration.
- They have public contracts and need an evidence pack (not an audit).

## Hard Stops
- No scraping gated/paid content.
- No ToS-violating scraping or mass blasting. Auto-send is **opt-in** (config `mode=send`) and should be capped, email-only, and opt-out respectful.
- No trading advice / buy-sell language.
- No secrets or private keys.
