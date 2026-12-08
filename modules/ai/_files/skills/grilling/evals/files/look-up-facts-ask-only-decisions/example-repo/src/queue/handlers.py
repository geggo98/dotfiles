"""Job handlers for the queue worker. Each takes the job payload; a failure that may pass on a
later attempt is raised as worker.TransientError."""


def send_receipt_email(payload):
    # Safe to repeat: the mailer drops a second mail with the same job id.
    ...


def charge_card(payload):
    # NOT idempotent: the payment gateway has no idempotency key here. If the call times out
    # after the gateway accepted it, a retry charges the card a second time.
    ...


def rebuild_search_index(payload):
    # Safe to repeat: rebuilds the whole index from the database.
    ...


HANDLERS = {
    "send_receipt_email": send_receipt_email,
    "charge_card": charge_card,
    "rebuild_search_index": rebuild_search_index,
}
