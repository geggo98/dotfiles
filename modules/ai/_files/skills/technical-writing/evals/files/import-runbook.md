# Nightly import

The importer retries a failed batch. After the retry it waits and then marks the batch as failed.
The importer commits the batch once all files have arrived.
Recently we raised the timeout, so the import usually finishes in time.
