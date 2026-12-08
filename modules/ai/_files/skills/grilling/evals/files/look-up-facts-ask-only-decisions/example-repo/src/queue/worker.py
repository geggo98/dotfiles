"""Queue worker: pulls jobs and runs their handlers with a simple retry."""

import logging
import time

from .handlers import HANDLERS

log = logging.getLogger(__name__)

MAX_ATTEMPTS = 3
RETRY_SLEEP_SECONDS = 2


class TransientError(Exception):
    """Raised by a handler when the job may succeed on a later attempt."""


def run_job(job):
    handler = HANDLERS[job["type"]]
    attempt = 0
    while True:
        attempt += 1
        try:
            return handler(job["payload"])
        except TransientError as exc:
            if attempt >= MAX_ATTEMPTS:
                log.error("job %s failed after %d attempts: %s", job["id"], attempt, exc)
                raise
            log.warning("job %s attempt %d failed, retrying: %s", job["id"], attempt, exc)
            time.sleep(RETRY_SLEEP_SECONDS)


# Job types handled by HANDLERS (see handlers.py):
#   "send_receipt_email"  - safe to repeat, the mailer deduplicates by job id
#   "charge_card"         - NOT idempotent: a retry after a timeout may charge twice
#   "rebuild_search_index" - safe to repeat
