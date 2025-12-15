#!/usr/bin/env python3
"""
ptn_address_analyze.py

Usage: python ptn_address_analyze.py 0xaddr1 0xaddr2 ...

Requires: set ETHERSCAN_API in .env for Etherscan queries (optional)
Or set WEB3_PROVIDER_URL for a JSON-RPC provider (Infura/Alchemy)

Outputs JSON summaries to .ptn/address_reports/{address}.json
"""

import os
import sys
import json
import time
from pathlib import Path
from dotenv import load_dotenv
import requests

load_dotenv()
ETHERSCAN_API = os.getenv('ETHERSCAN_API')
WEB3_PROVIDER_URL = os.getenv('WEB3_PROVIDER_URL')

OUT_DIR = Path('.ptn/address_reports')
OUT_DIR.mkdir(parents=True, exist_ok=True)

ETHERSCAN_BALANCE_URL = 'https://api.etherscan.io/api'


def query_etherscan_balance(address):
    if not ETHERSCAN_API:
        return None
    params = {
        'module': 'account',
        'action': 'balance',
        'address': address,
        'tag': 'latest',
        'apikey': ETHERSCAN_API
    }
    r = requests.get(ETHERSCAN_BALANCE_URL, params=params, timeout=15)
    r.raise_for_status()
    data = r.json()
    if data.get('status') == '1':
        return int(data.get('result', '0'))
    return None


def query_etherscan_txs(address, startblock=0, endblock=99999999, page=1, offset=10, sort='desc'):
    if not ETHERSCAN_API:
        return []
    params = {
        'module': 'account',
        'action': 'txlist',
        'address': address,
        'startblock': startblock,
        'endblock': endblock,
        'page': page,
        'offset': offset,
        'sort': sort,
        'apikey': ETHERSCAN_API
    }
    r = requests.get(ETHERSCAN_BALANCE_URL, params=params, timeout=20)
    r.raise_for_status()
    data = r.json()
    if data.get('status') == '1':
        return data.get('result', [])
    return []


def summarize_address(address):
    from ptn_tracing import setup_tracing
    tracer = setup_tracing("ptn-address-analyzer")
    summary = {'address': address, 'fetched_at': int(time.time()), 'balance_wei': None, 'txs': []}
    try:
        with tracer.start_as_current_span('address-summary') as span:
            span.set_attribute('address', address)
        bal = query_etherscan_balance(address)
        if bal is not None:
            summary['balance_wei'] = bal
        txs = query_etherscan_txs(address, offset=20)
        summary['txs'] = txs
    except Exception as e:
        summary['error'] = str(e)
    return summary


def main(addrs):
    reports = []
    for a in addrs:
        a = a.strip()
        if not a:
            continue
        print(f'Analyzing {a}...')
        rep = summarize_address(a)
        out = OUT_DIR / (a + '.json')
        with out.open('w') as f:
            json.dump(rep, f, indent=2)
        reports.append(str(out))
    print('Reports written:', reports)
    return reports


if __name__ == '__main__':
    if len(sys.argv) < 2:
        print('Usage: python ptn_address_analyze.py 0xaddr1 0xaddr2 ...')
        sys.exit(1)
    addrs = sys.argv[1:]
    main(addrs)
