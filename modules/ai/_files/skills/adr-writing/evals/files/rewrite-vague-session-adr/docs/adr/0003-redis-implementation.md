# 0003: Redis implementation

Status: proposed

## Decision

We use Redis for sessions with a 30 minute TTL. Keys follow the pattern `session:{id}`.

Configuration:

```yaml
session:
  store: redis
  host: redis.shop.example.com
  port: 6379
  database: 2
  ttl-minutes: 30
  key-prefix: "session:"
  pool-size: 16
  connect-timeout-ms: 500
  read-timeout-ms: 300
  ssl: false
  serializer: json
  retry-attempts: 3
```

Example:

```java
SessionStore store = new RedisSessionStore(pool, Duration.ofMinutes(30));
store.put("session:" + session.id(), session);
```

## Options

- Memcached: has trade-offs.
- Database sessions: not ideal, complexity.

## Consequences

There will be some drawbacks.
