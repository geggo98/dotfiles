# 0001: Persisting orders

Status: accepted, 2026-02-11

## Context

The order service keeps orders in flat JSON files on one host. Two instances are planned for
the autumn, and both must see the same orders. Reports need queries across all orders.

## Decision

> In the context of the order service,
> facing two instances that must share orders and reports that query all of them,
>
> we decided for PostgreSQL as the single store of orders
> and against JSON files on a shared volume and against a document database,
>
> to achieve one consistent view of orders and SQL queries for reports,
> accepting that the team runs and backs up a database server.

## Options Considered

- **JSON files on a shared volume:** rejected, because two writers on one volume need file
  locking that the current code does not have.
- **Document database:** rejected, because the report queries join orders with customers,
  and nobody in the team has run one in production.
