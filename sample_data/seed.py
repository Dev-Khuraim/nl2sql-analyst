"""
Seed script — creates a sample e-commerce SQLite database for demo purposes.

Usage:
    python sample_data/seed.py
"""
import os
import random
import sqlite3
from datetime import date, timedelta

DB_PATH = os.path.join(os.path.dirname(__file__), "ecommerce.db")

CATEGORIES = ["Electronics", "Clothing", "Books", "Home & Garden", "Sports", "Toys"]
REGIONS = ["North", "South", "East", "West", "Central"]
STATUSES = ["pending", "shipped", "delivered", "cancelled"]


def main():
    if os.path.exists(DB_PATH):
        os.remove(DB_PATH)

    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()

    cur.executescript("""
    CREATE TABLE customers (
        id INTEGER PRIMARY KEY,
        name TEXT NOT NULL,
        email TEXT UNIQUE NOT NULL,
        region TEXT,
        signup_date TEXT
    );

    CREATE TABLE products (
        id INTEGER PRIMARY KEY,
        name TEXT NOT NULL,
        category TEXT,
        price REAL NOT NULL,
        stock INTEGER DEFAULT 0
    );

    CREATE TABLE orders (
        id INTEGER PRIMARY KEY,
        customer_id INTEGER REFERENCES customers(id),
        order_date TEXT,
        status TEXT,
        total REAL
    );

    CREATE TABLE order_items (
        id INTEGER PRIMARY KEY,
        order_id INTEGER REFERENCES orders(id),
        product_id INTEGER REFERENCES products(id),
        quantity INTEGER,
        unit_price REAL
    );
    """)

    # Customers
    customers = []
    for i in range(1, 201):
        signup = date(2022, 1, 1) + timedelta(days=random.randint(0, 730))
        customers.append((i, f"Customer {i}", f"customer{i}@example.com",
                          random.choice(REGIONS), signup.isoformat()))
    cur.executemany("INSERT INTO customers VALUES (?,?,?,?,?)", customers)

    # Products
    products = []
    for i in range(1, 51):
        cat = random.choice(CATEGORIES)
        price = round(random.uniform(5, 500), 2)
        products.append((i, f"{cat} Product {i}", cat, price, random.randint(0, 200)))
    cur.executemany("INSERT INTO products VALUES (?,?,?,?,?)", products)

    # Orders + order_items
    orders = []
    items = []
    item_id = 1
    for oid in range(1, 501):
        cid = random.randint(1, 200)
        order_date = date(2023, 1, 1) + timedelta(days=random.randint(0, 364))
        status = random.choice(STATUSES)
        n_items = random.randint(1, 5)
        total = 0.0
        for _ in range(n_items):
            pid = random.randint(1, 50)
            qty = random.randint(1, 4)
            price = products[pid - 1][3]
            total += qty * price
            items.append((item_id, oid, pid, qty, price))
            item_id += 1
        orders.append((oid, cid, order_date.isoformat(), status, round(total, 2)))

    cur.executemany("INSERT INTO orders VALUES (?,?,?,?,?)", orders)
    cur.executemany("INSERT INTO order_items VALUES (?,?,?,?,?)", items)

    conn.commit()
    conn.close()
    print(f"Seeded {DB_PATH}")
    print("  customers: 200")
    print("  products:  50")
    print("  orders:    500")
    print(f"  order_items: {item_id - 1}")


if __name__ == "__main__":
    main()
