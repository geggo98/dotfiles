# Order flow

## Flow

```mermaid
flowchart LR
  A[Client] --> B[Gateway] --> C[Auth service] --> D[Pricing service] --> E[Stock service] --> F[Order service] --> G[Mail service] --> H[Data warehouse]
```

## Overview

```mermaid
flowchart TB
  S[Shop] --> O[Order service]
  O --> P[Payment provider]
```
