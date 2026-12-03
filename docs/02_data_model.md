# Hello Plane – Data model (MVP)

All data is mock data, stored in SQLite (`data/hello_plane.db`).

## Tables

### `items` – parts & tools catalogue
| field       | type | example                        |
|-------------|------|--------------------------------|
| id          | int  | 1                              |
| part_number | text | `BRG-KIT-737-MW`               |
| name        | text | Main wheel bearing kit         |
| kind        | text | `part` / `tool` / `consumable` |
| bin         | text | Magazine location, `A-03-2`    |

### `stands` – aircraft locations
| field    | type | example            |
|----------|------|--------------------|
| id       | text | `H2-02`            |
| aircraft | text | PH-HPA (B737-800)  |
| walk_m   | real | 180 (walking distance magazine → stand, metres) |

### `task_cards`
| field   | type | example                                   |
|---------|------|-------------------------------------------|
| id      | text | `TC-32-041`                               |
| title   | text | Main wheel & brake assembly replacement   |
| ata     | text | 32 (Landing gear)                         |
| items   | json | suggested item ids                        |

### `users`
| field | type | example                        |
|-------|------|--------------------------------|
| id    | int  | 1                              |
| name  | text | Sanne                          |
| role  | text | technician / magazine / runner |

### `orders`
| field         | type | notes                                |
|---------------|------|--------------------------------------|
| id            | int  | shown as `HP-0001`                   |
| technician_id | int  |                                      |
| stand_id      | text |                                      |
| task_card_id  | text |                                      |
| priority      | text | `normal` / `AOG`                     |
| status        | text | see status flow                      |
| runner_id     | int  | set when assigned                    |
| note          | text | free text from technician            |
| created_at    | text | ISO timestamp                        |

### `order_lines`
| field    | type |
|----------|------|
| order_id | int  |
| item_id  | int  |
| qty      | int  |

### `order_events` – audit log (traceability)
| field    | type | notes                         |
|----------|------|-------------------------------|
| order_id | int  |                               |
| status   | text | new status                    |
| user_id  | int  | who did it                    |
| at       | text | ISO timestamp                 |

## Derived KPIs
- **Delivery time** = `delivered.at − requested.at`
- **Technician time saved** per order ≈ 2 × walk_m ÷ walking speed (1,2 m/s)
  + waiting time at magazine counter (assumed 5 min) – a demo estimate, to be
  replaced by measured values from the timed trial.
