INSERT INTO users (email, name) VALUES
  ('dev1@example.test', 'Dev One'),
  ('dev2@example.test', 'Dev Two');
INSERT INTO orders (user_id, total_cents) SELECT id, 4200 FROM users WHERE email = 'dev1@example.test';
