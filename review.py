"""Check a CMC market quote against the exact Solana pool used by Wave Research."""

import argparse
import hashlib
import http.client
import json
import os
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path
from urllib.parse import urlencode

WSOL = "So11111111111111111111111111111111111111112"
USDC = "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v"
ORCA_POOL = "Czfq3xZZDmsdGdUyrNLtRhGc47cXcZtLG4crryfu44zE"
MAX_AGE_SECONDS = 120
MAX_SKEW_SECONDS = 30

def utc_time(value):
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.utcoffset() is None:
        raise ValueError("timestamp_requires_offset")
    return parsed.astimezone(timezone.utc)



def positive_number(value):
    try:
        amount = Decimal(str(value))
        if amount.is_finite() and Decimal("1e-18") <= amount <= Decimal("1e18"):
            return amount
    except InvalidOperation:
        pass
    raise ValueError("positive_finite_value_required")



MARKET_ENDPOINT = "/v3/cryptocurrency/quotes/latest"
POOL_ENDPOINT = "/v4/dex/pairs/quotes/latest"
RESULT_MAX_BYTES = 1_000_000


def only(items, reason):
    matches = list(items)
    if len(matches) != 1:
        raise ValueError(reason)
    return matches[0]


def cmc_rows(payload):
    error_code = str(payload["status"]["error_code"])
    if error_code != "0":
        code = error_code if error_code.isdigit() else "unknown"
        raise ValueError(f"cmc_api_error_{code}")
    rows = payload["data"]
    if not isinstance(rows, list):
        raise ValueError("cmc_response_array_required")
    return rows


def market_quote(rows, asset_id, symbol):
    asset = only(
        (row for row in rows if row["id"] == asset_id and row["symbol"] == symbol),
        f"unique_cmc_{symbol.lower()}_asset_required",
    )
    quote = only((row for row in asset["quote"] if row["symbol"] == "USD"), "unique_usd_quote_required")
    return positive_number(quote["price"]), utc_time(quote["last_updated"])


def pool_quote(rows, network_id):
    pool = only(
        (row for row in rows if row["contract_address"] == ORCA_POOL
         and str(row["network_slug"]).casefold() == "solana"
         and str(row["dex_slug"]).casefold() == "orca"
         and (network_id is None or str(row["network_id"]) == network_id)),
        "exact_solana_orca_pool_required",
    )
    mints = (pool["base_asset_contract_address"], pool["quote_asset_contract_address"])
    if mints not in ((WSOL, USDC), (USDC, WSOL)):
        raise ValueError("canonical_wsol_usdc_pool_assets_required")
    quote = only(
        (row for row in pool["quote"] if str(row["convert_id"]) == "2781"),
        "unique_pool_usd_quote_required",
    )
    price = positive_number(quote["price_by_quote_asset"])
    return (price if mints[0] == WSOL else Decimal(1) / price), utc_time(quote["last_updated"])


def review(market, pool, observed_at, network_id=None):
    try:
        observed = utc_time(observed_at)
        market_rows = cmc_rows(market)
        sol_usd, sol_at = market_quote(market_rows, 5426, "SOL")
        usdc_usd, usdc_at = market_quote(market_rows, 3408, "USDC")
    except (AttributeError, KeyError, TypeError, ValueError) as error:
        return {"decision": "hold", "reason": str(error), "quote_difference_usdc": None}

    market_usdc = sol_usd / usdc_usd
    market_values = {
        "market_quote_at": {"sol": sol_at.isoformat(), "usdc": usdc_at.isoformat()},
        "observed_at": observed.isoformat(),
        "market_usd_per_sol": str(sol_usd),
        "market_usd_per_usdc": str(usdc_usd),
        "market_usdc_per_sol": str(market_usdc),
    }
    try:
        dex_usdc, pool_at = pool_quote(cmc_rows(pool), network_id)
    except (AttributeError, KeyError, TypeError, ValueError) as error:
        return {**market_values, "decision": "hold", "reason": str(error), "quote_difference_usdc": None}

    times = (sol_at, usdc_at, pool_at)
    age = (observed - min(times)).total_seconds()
    skew = (max(times) - min(times)).total_seconds()
    reason = None
    if max(times) > observed:
        reason = "quote_after_capture"
    elif age > MAX_AGE_SECONDS:
        reason = "source_quote_too_old"
    elif skew > MAX_SKEW_SECONDS:
        reason = "source_quote_times_too_far_apart"
    return {
        **market_values,
        "decision": "hold" if reason else "compare_quotes",
        "reason": reason,
        "pool": ORCA_POOL,
        "pool_venue": "Orca on Solana",
        "pool_mints": [WSOL, USDC],
        "pool_quote_at": pool_at.isoformat(),
        "max_source_age_seconds": age,
        "source_skew_seconds": skew,
        "pool_usdc_per_wsol": str(dex_usdc),
        "quote_difference_usdc": None if reason else str(dex_usdc - market_usdc),
    }


def fetch_quote(endpoint, params, api_key):
    connection = http.client.HTTPSConnection("pro-api.coinmarketcap.com", timeout=10)
    route = endpoint if api_key else "/public-api" + endpoint
    headers = {"Accept": "application/json"}
    if api_key:
        headers["X-CMC_PRO_API_KEY"] = api_key
    try:
        connection.request("GET", f"{route}?{urlencode(params)}", headers=headers)
        response = connection.getresponse()
        if 300 <= response.status < 400:
            raise ValueError("cmc_redirect_refused")
        raw = response.read(RESULT_MAX_BYTES + 1)
        if len(raw) > RESULT_MAX_BYTES:
            raise ValueError("cmc_response_too_large")
        return raw
    finally:
        connection.close()


def live_responses(api_key):
    with ThreadPoolExecutor(max_workers=2) as requests:
        market = requests.submit(fetch_quote, MARKET_ENDPOINT, {"id": "5426,3408", "convert": "USD"}, api_key)
        pool = requests.submit(fetch_quote, POOL_ENDPOINT, {
            "network_slug": "solana", "contract_address": ORCA_POOL, "convert_id": 2781,
        }, api_key)
        return [market.result(), pool.result()]


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--network-id", default="16", help="CMC network ID for Solana; defaults to 16")
    cli.add_argument("--market-response", type=Path)
    cli.add_argument("--pool-response", type=Path)
    cli.add_argument("--observed-at", help="Capture time with offset for saved responses")
    args = cli.parse_args()
    if args.network_id is not None and not args.network_id.isdigit():
        cli.error("--network-id must be numeric")
    saved = (args.market_response, args.pool_response, args.observed_at)
    if any(saved) and not all(saved):
        cli.error("saved responses require both files and their capture time")

    endpoints = [MARKET_ENDPOINT, POOL_ENDPOINT]
    metadata = {"source": "saved_responses" if all(saved) else "cmc_live_attempt", "trade_verified": False}
    try:
        if all(saved):
            response_bytes = [path.read_bytes() for path in saved[:2]]
            observed = args.observed_at
        else:
            key = os.environ.get("CMC_API_KEY")
            metadata["access"] = "authenticated" if key else "keyless"
            response_bytes = live_responses(key)
            observed = datetime.now(timezone.utc).isoformat()
        metadata["response_sha256"] = {
            route: hashlib.sha256(raw).hexdigest() for route, raw in zip(endpoints, response_bytes)
        }
        market, pool = (json.loads(raw, parse_float=Decimal) for raw in response_bytes)
        result = review(market, pool, observed, args.network_id)
    except (OSError, http.client.HTTPException, ValueError) as error:
        result = {"decision": "hold", "reason": type(error).__name__, "quote_difference_usdc": None}
    print(json.dumps({**metadata, **result}, indent=2))


if __name__ == "__main__":
    main()

