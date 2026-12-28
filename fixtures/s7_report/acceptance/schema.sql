CREATE TABLE IF NOT EXISTS tenants (id text PRIMARY KEY, timezone text NOT NULL);
CREATE TABLE IF NOT EXISTS orders (
    id bigint PRIMARY KEY, tenant_id text NOT NULL REFERENCES tenants (id), created_at timestamptz NOT NULL,
    currency text NOT NULL, status text NOT NULL);
CREATE TABLE IF NOT EXISTS order_items (
    order_id bigint NOT NULL REFERENCES orders (id), sku text NOT NULL, quantity integer NOT NULL, unit_price_cents bigint NOT NULL);
CREATE TABLE IF NOT EXISTS refunds (
    id bigint PRIMARY KEY, order_id bigint NOT NULL REFERENCES orders (id), amount_cents bigint NOT NULL, created_at timestamptz NOT NULL);
CREATE TABLE IF NOT EXISTS fx_rates (currency text NOT NULL, valid_from date NOT NULL, rate_to_eur numeric NOT NULL, PRIMARY KEY (currency, valid_from));
