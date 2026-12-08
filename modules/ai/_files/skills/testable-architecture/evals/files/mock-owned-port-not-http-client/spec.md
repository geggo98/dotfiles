# Rates client

## Rates

`GET /v1/rates/{currency}` returns `{"rate": <number>}`: the rate of the currency against EUR.

## Errors

On HTTP 503 the client retries exactly once, then raises RatesUnavailable.
Any other status than 200 raises RatesUnavailable at once, without a retry.
