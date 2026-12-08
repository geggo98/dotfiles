# paysdk 4.2: notes from the vendor documentation

- `PaymentGateway()` takes no arguments. The endpoint is fixed per environment and chosen by
  the environment variable `PAYSDK_ENV` (`production` or `sandbox`).
- `submit(payload)` returns a `Receipt` with an `id`. It raises `PaymentGatewayTimeout` if
  the provider does not answer within 10 seconds.
- The sandbox accepts every payment and answers within 200 ms. It offers no way to simulate a
  timeout or an error.
