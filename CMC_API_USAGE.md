# CoinMarketCap API usage

This note lists the CoinMarketCap endpoints the reviewer calls, the fields it reads, and the output of recorded runs.

## Endpoints

| Endpoint | Request | Fields read |
| --- | --- | --- |
| `/v3/cryptocurrency/quotes/latest` | `id=5426,3408` (SOL, USDC), `convert=USD` | `status.error_code`, `data[].id`, `data[].symbol`, and from the USD entry of `data[].quote`: `price`, `last_updated` |
| `/v4/dex/pairs/quotes/latest` | `network_slug=solana`, `contract_address` of the Orca pool, `convert_id=2781` | `status.error_code`, `data[].contract_address`, `network_slug`, `network_id`, `dex_slug`, `base_asset_contract_address`, `quote_asset_contract_address`, and from the `convert_id` 2781 entry of `data[].quote`: `price_by_quote_asset`, `last_updated` |

Both requests go to `pro-api.coinmarketcap.com` and are sent in parallel so the two quotes are captured close together. With `CMC_API_KEY` set, the program sends the key in `X-CMC_PRO_API_KEY`. Without a key it calls the same two endpoints under `/public-api`.

## How the responses are used

1. The SOL and USDC rows are matched on both CMC ID and symbol, and their USD prices are converted into USDC per SOL.
2. The pool row is accepted only when the contract address, network, DEX and both token mints match the Orca WSOL/USDC pool.
3. The three source timestamps are compared with the capture time. The reviewer withholds the difference when a quote is newer than the capture, when the oldest quote is more than 120 seconds old, or when the timestamps are more than 30 seconds apart.
4. A non-zero `status.error_code` from either endpoint also results in `hold`.
5. Each run prints the SHA-256 of both response bodies, so a saved response can be matched to the run that read it.

## Recorded runs

Nine consecutive runs of `python review.py` on 2026-12-07 (UTC), about 11 seconds apart, without an API key. Times are UTC.

| Run | Captured | Decision | Reason | Oldest quote age (s) | Source skew (s) | Pool minus market (USDC per SOL) |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | 02:41:35 | `hold` | `source_quote_times_too_far_apart` | 93.8 | 47.8 |  |
| 2 |  | `hold` | `cmc_api_error_1022` |  |  |  |
| 3 |  | `hold` | `cmc_api_error_1022` |  |  |  |
| 4 | 02:42:09 | `hold` | `source_quote_times_too_far_apart` | 68.0 | 66.8 |  |
| 5 | 02:42:21 | `hold` | `source_quote_times_too_far_apart` | 79.5 | 66.8 |  |
| 6 | 02:42:33 | `hold` | `source_quote_times_too_far_apart` | 91.1 | 66.8 |  |
| 7 | 02:42:44 | `hold` | `source_quote_times_too_far_apart` | 102.7 | 78.8 |  |
| 8 |  | `hold` | `cmc_api_error_1022` |  |  |  |
| 9 | 02:43:07 | `compare_quotes` |  | 62.4 | 15.8 | -0.0193 |

One run compared the quotes, 5 were held because the source timestamps were more than 30 seconds apart, and 3 were held on `cmc_api_error_1022`. Where both quotes arrived, the timestamps were 16 to 79 seconds apart, so the skew rule decided most outcomes.

Raw response bodies are not stored in this repository. The full output of three runs follows.

### Run 9: quotes compared

```json
{
  "source": "cmc_live_attempt",
  "trade_verified": false,
  "access": "keyless",
  "response_sha256": {
    "/v3/cryptocurrency/quotes/latest": "e90a4f9cc9e39846c1d4b5970bbef1a2e41527456d743adf995ecb486b3cf617",
    "/v4/dex/pairs/quotes/latest": "7be5c8427c6be1d760addef15e0da7f907bfe51880d92b21b6ec3fdc48850c79"
  },
  "market_quote_at": {
    "sol": "2026-12-07T02:42:05+00:00",
    "usdc": "2026-12-07T02:42:05+00:00"
  },
  "observed_at": "2026-12-07T02:43:07.424960+00:00",
  "market_usd_per_sol": "61.42656319377847",
  "market_usd_per_usdc": "0.999890972852298",
  "market_usdc_per_sol": "61.43326108700881883956499781",
  "decision": "compare_quotes",
  "reason": null,
  "pool": "Czfq3xZZDmsdGdUyrNLtRhGc47cXcZtLG4crryfu44zE",
  "pool_venue": "Orca on Solana",
  "pool_mints": [
    "So11111111111111111111111111111111111111112",
    "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v"
  ],
  "pool_quote_at": "2026-12-07T02:42:20.805000+00:00",
  "max_source_age_seconds": 62.42496,
  "source_skew_seconds": 15.805,
  "pool_usdc_per_wsol": "61.41394517077610063132394136",
  "quote_difference_usdc": "-0.01931591623271820824105645"
}
```

### Run 4: held on timestamp skew

```json
{
  "source": "cmc_live_attempt",
  "trade_verified": false,
  "access": "keyless",
  "response_sha256": {
    "/v3/cryptocurrency/quotes/latest": "ff21750216d9d4ee6ba101fd3b8fba485da5585f3d1d46750c7ca47fa1d6e922",
    "/v4/dex/pairs/quotes/latest": "639990da3f0d8dc9574d5d2e5f35ecd885ff8a18309623dceac0f500bea6b7c7"
  },
  "market_quote_at": {
    "sol": "2026-12-07T02:41:02+00:00",
    "usdc": "2026-12-07T02:41:02+00:00"
  },
  "observed_at": "2026-12-07T02:42:09.991336+00:00",
  "market_usd_per_sol": "61.49043467079442",
  "market_usd_per_usdc": "0.9999347131811902",
  "market_usdc_per_sol": "61.49444944777332518274926781",
  "decision": "hold",
  "reason": "source_quote_times_too_far_apart",
  "pool": "Czfq3xZZDmsdGdUyrNLtRhGc47cXcZtLG4crryfu44zE",
  "pool_venue": "Orca on Solana",
  "pool_mints": [
    "So11111111111111111111111111111111111111112",
    "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v"
  ],
  "pool_quote_at": "2026-12-07T02:42:08.850000+00:00",
  "max_source_age_seconds": 67.991336,
  "source_skew_seconds": 66.85,
  "pool_usdc_per_wsol": "61.42890261811211536446197926",
  "quote_difference_usdc": null
}
```

### Run 2: held on a CMC error code

```json
{
  "source": "cmc_live_attempt",
  "trade_verified": false,
  "access": "keyless",
  "response_sha256": {
    "/v3/cryptocurrency/quotes/latest": "3e653b3ed2834aa24d5bc85e0d9e4cbf7aabcb7b347dc1b3a0206118ed24f9ed",
    "/v4/dex/pairs/quotes/latest": "091cb932af6874442648cd54e27ee9ed9fefe439d19312a062b55bb7ec92d5ad"
  },
  "decision": "hold",
  "reason": "cmc_api_error_1022",
  "quote_difference_usdc": null
}
```

## Reviewing saved responses

The same review can be run on response bodies saved from your own calls:

    python review.py --market-response market.json --pool-response pool.json --observed-at 2026-12-07T02:43:07+00:00

The program applies the same checks and prints the SHA-256 of the two files it read.
