
# Entity Relationship Diagram - Donasi Peduli

Database Donasi Peduli menggunakan MySQL dengan tujuh tabel utama.

```mermaid
erDiagram
    USERS ||--o{ DONATIONS : membuat
    USERS o|--o{ AUDIT_LOGS : memiliki
    PROGRAMS ||--o{ DONATIONS : menerima
    PROGRAMS o|--o{ RECIPIENTS : memiliki
    PROGRAMS ||--o{ DISTRIBUTIONS : sumber
    RECIPIENTS ||--o{ DISTRIBUTIONS : menerima
    DISTRIBUTIONS ||--o{ DISTRIBUTION_PROOFS : memiliki

    USERS {
        int id PK
        string name
        string email
        string password
        string role
    }

    PROGRAMS {
        int id PK
        string name
        string category
        string location
        bigint target
        date start_date
        date deadline
        string status
    }

    DONATIONS {
        int id PK
        string token
        int user_id FK
        int program_id FK
        bigint amount
        string method
        string proof
        string status
        datetime created_at
    }

    RECIPIENTS {
        int id PK
        int program_id FK
        string name
        string location
        string contact
        string need_type
    }

    DISTRIBUTIONS {
        int id PK
        int program_id FK
        int recipient_id FK
        string aid_type
        bigint amount
        date date
        string distribution_type
        string status
    }

    DISTRIBUTION_PROOFS {
        int id PK
        int distribution_id FK
        string file
    }

    AUDIT_LOGS {
        int id PK
        int user_id FK
        string action
        string detail
        string ip
        datetime created_at
    }
```
