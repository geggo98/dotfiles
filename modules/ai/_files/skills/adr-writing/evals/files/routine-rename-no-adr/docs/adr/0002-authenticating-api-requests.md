# 0002: Authenticating API requests

Status: accepted, 2026-04-23

## Context

Partner clients call the order API with one shared password in a header. When one partner
leaks it, all partners must change it at once. The security review of April asked for
per-client credentials that can be revoked one by one.

## Decision

> In the context of the public order API,
> facing the need to revoke one partner's access without touching the others,
>
> we decided for OAuth 2.0 client credentials with one client per partner
> and against a shared password and against mutual TLS,
>
> to achieve per-partner revocation and an audit trail per client,
> accepting that every partner must change its integration once and that we run a token issuer.

## Options Considered

- **Shared password:** rejected, because it cannot be revoked for one partner.
- **Mutual TLS:** rejected, because three partners call through a proxy that ends TLS.
