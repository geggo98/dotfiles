# 0001: Storing orders

Status: accepted, 2026-02-11

## Context

The order service keeps orders in flat JSON files on one disk. Two checkouts that write the
same customer's file at the same moment overwrite each other, and support restores lost orders
by hand from the payment log. The service must run as more than one instance next quarter.

## Decision

> In the context of the order service,
> facing lost orders from concurrent writes and the move to several instances,
>
> we decided for a relational database with one transaction per checkout
> and against JSON files on a shared disk and against a document store,
>
> to achieve atomic checkouts that several instances can write at the same time,
> accepting that we run and back up a database server and migrate the existing files once.

## Options Considered

- **JSON files on a shared disk:** rejected, because file locks on the shared disk do not
  work across instances.
- **Document store:** rejected, because the team has no one who operates one, and checkout
  needs a transaction over order and stock rows.
