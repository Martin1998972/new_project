CREATE DATABASE authdb;
CREATE DATABASE productsdb;
CREATE DATABASE ordersdb;

\c authdb
CREATE TABLE users (
  id SERIAL PRIMARY KEY,
  email TEXT UNIQUE NOT NULL,
  password_hash TEXT NOT NULL
);

\c productsdb
CREATE TABLE products (
  id SERIAL PRIMARY KEY,
  name TEXT NOT NULL,
  price NUMERIC(10,2) NOT NULL,
  stock INT NOT NULL DEFAULT 100
);
INSERT INTO products(name, price, stock)
SELECT 'Product ' || g, (random()*100 + 1)::numeric(10,2), 1000000 FROM generate_series(1, 100) g;

\c ordersdb
CREATE TABLE orders (
  id SERIAL PRIMARY KEY,
  user_id INT NOT NULL,
  product_id INT NOT NULL,
  quantity INT NOT NULL,
  total NUMERIC(10,2) NOT NULL,
  created_at TIMESTAMP DEFAULT NOW()
);
