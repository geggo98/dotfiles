# Order flow

## Services

```plantuml
@startuml
left to right direction
component Gateway
component Orders
component Stock
component Billing
component Shipping
component Notifier
Gateway --> Orders : place order
Orders --> Stock : reserve items
Stock --> Billing : charge customer
Billing --> Shipping : create parcel
Shipping --> Notifier : send tracking mail
@enduml
```

## Retries

```mermaid
flowchart TB
  R[Request] --> T{Timeout?}
  T -->|yes| Q[Retry queue]
```
