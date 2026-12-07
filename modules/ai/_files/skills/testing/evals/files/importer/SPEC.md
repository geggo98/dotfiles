# Kundenimport

`import_customer(raw)` liest einen Kundendatensatz als JSON-Text und liefert einen `Customer`.

- `order_total_cents` ist die Summe aller Bestellsummen in Cent.
- Ein ungültiges Geburtsdatum führt zu `ValueError` mit der Kunden-ID in der Meldung.
- Weitere Fehlerfälle sind nicht festgelegt.
