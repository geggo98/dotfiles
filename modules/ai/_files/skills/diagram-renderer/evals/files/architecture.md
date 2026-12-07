# Order service overview

## Context

```mermaid
flowchart LR
  user([Customer]) -->|"places order, HTTPS"| shop["Shop frontend"]
  shop -->|"POST /orders, JSON"| orders["Order service"]
  orders -->|"charge, HTTPS"| pay["Payment provider"]
```

## Checkout sequence

```plantuml
@startuml
actor Customer
Customer -> Shop : checkout
Shop -> Orders : POST /orders
Orders --> Shop : 201 Created
@enduml
```
