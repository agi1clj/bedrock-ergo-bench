CREATE TABLE IF NOT EXISTS users (
    id    serial PRIMARY KEY,
    email text NOT NULL UNIQUE,
    name  text
);
