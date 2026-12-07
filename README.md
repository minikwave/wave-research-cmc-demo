# Wave Research | Market quote and trade review

Compare CoinMarketCap's SOL market quote with a quote for one Orca pool. The reviewer checks the chain, pool, token mints, and the age of the source quotes before showing the difference.

## Run

Use Python 3.11 or newer. Set the `CMC_API_KEY` environment variable to your own CoinMarketCap API key, then run:

    python review.py

The authenticated requests go to `/v3/cryptocurrency/quotes/latest` and `/v4/dex/pairs/quotes/latest`. The first requests SOL and USDC in USD. The second requests one Solana pool. The program converts the market quote into USDC per SOL, checks the pool's base and quote mints, and reports both source timestamps. The review withholds the difference if source times are more than 30 seconds apart or more than 120 seconds old.

A quote represents a published price at a given time. To inspect an actual swap used in the demo, open the finalized [Solana transaction](https://explorer.solana.com/tx/5hPLB14bpGNd3UpnR9pL9CB7qNnSJaFeN9d9SXeHF3hYX2MtJB8eLqyYTnY6kEPpdas5sVzFHpGhnZu5a9vr6Lub) and compare the pool's WSOL and USDC token balances before and after execution.

Use your own API account and keep the key outside the repository. This package contains the integration code; it does not include downloaded API responses.

[CMC_API_USAGE.md](CMC_API_USAGE.md) lists the endpoints and fields the reviewer reads and shows the output of recorded runs.
