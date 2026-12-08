# Invoice export

1. An invoice with an amount of zero or less is rejected with an error.
2. The export submits the invoice to the payment provider. On success, the invoice gets the
   status `exported` and stores the receipt id.
3. If the payment provider does not answer in time, the export does not raise. It sets the
   status `retry-later` and returns no receipt id; the nightly retry job picks the invoice up.
