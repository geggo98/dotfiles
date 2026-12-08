# Import pipeline

Every record from a partner feed passes these stations in order.
A record that fails validation stops at Validate and goes to the error queue.

```mermaid
flowchart LR
  A[Ingest] --> B[Validate] --> C[Normalise] --> D[Enrich] --> E[Score] --> F[Route] --> G[Review] --> H[Publish]
```
