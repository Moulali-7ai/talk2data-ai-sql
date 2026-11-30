import os
import sqlite3
import random
from datetime import datetime, timedelta
import numpy as np
import pandas as pd

DB_PATH = os.path.join("data", "retail_analytics.db")


def create_database():
    os.makedirs("data", exist_ok=True)
    if os.path.exists(DB_PATH):
        os.remove(DB_PATH)

    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("PRAGMA foreign_keys = ON;")

    # 1. Customers Table
    cursor.execute("""
    CREATE TABLE customers (
        customer_id INTEGER PRIMARY KEY,
        customer_name TEXT NOT NULL,
        city TEXT NOT NULL,
        region TEXT NOT NULL,
        segment TEXT NOT NULL,
        signup_date DATE NOT NULL
    );
    """)

    # 2. Products Table
    cursor.execute("""
    CREATE TABLE products (
        product_id INTEGER PRIMARY KEY,
        product_name TEXT NOT NULL,
        category TEXT NOT NULL,
        sub_category TEXT NOT NULL,
        unit_cost REAL NOT NULL,
        unit_price REAL NOT NULL
    );
    """)

    # 3. Orders Table
    cursor.execute("""
    CREATE TABLE orders (
        order_id INTEGER PRIMARY KEY,
        customer_id INTEGER NOT NULL,
        order_date DATE NOT NULL,
        ship_mode TEXT NOT NULL,
        order_status TEXT NOT NULL,
        FOREIGN KEY (customer_id) REFERENCES customers(customer_id)
    );
    """)

    # 4. Order Items Table
    cursor.execute("""
    CREATE TABLE order_items (
        item_id INTEGER PRIMARY KEY,
        order_id INTEGER NOT NULL,
        product_id INTEGER NOT NULL,
        quantity INTEGER NOT NULL,
        discount_pct REAL NOT NULL,
        total_revenue REAL NOT NULL,
        total_profit REAL NOT NULL,
        FOREIGN KEY (order_id) REFERENCES orders(order_id),
        FOREIGN KEY (product_id) REFERENCES products(product_id)
    );
    """)

    random.seed(42)
    np.random.seed(42)

    cities_regions = [
        ("Hyderabad", "South"), ("Bengaluru", "South"), ("Chennai", "South"),
        ("Visakhapatnam", "South"), ("Mumbai", "West"), ("Pune", "West"),
        ("Ahmedabad", "West"), ("Delhi", "North"), ("Gurugram", "North"),
        ("Jaipur", "North"), ("Kolkata", "East"), ("Bhubaneswar", "East")
    ]
    segments = ["Consumer", "Corporate", "Small Business"]

    customers_data = []
    start_signup = datetime(2024, 1, 1)
    for cid in range(1, 301):
        city, region = random.choice(cities_regions)
        signup = (start_signup + timedelta(days=random.randint(0, 500))).strftime("%Y-%m-%d")
        customers_data.append((
            cid,
            f"Customer_{cid:03d}",
            city,
            region,
            random.choices(segments, weights=[0.5, 0.3, 0.2])[0],
            signup
        ))
    cursor.executemany("INSERT INTO customers VALUES (?, ?, ?, ?, ?, ?);", customers_data)

    catalog = [
        ("ThinkPad Business Laptop", "Technology", "Laptops", 42000, 56000),
        ("27-inch 4K IPS Monitor", "Technology", "Monitors", 16500, 23000),
        ("Wireless Mechanical Keyboard", "Technology", "Accessories", 2800, 4500),
        ("Noise-Canceling Headset", "Technology", "Accessories", 4200, 6800),
        ("Ergonomic Mesh Office Chair", "Furniture", "Chairs", 7500, 12000),
        ("Height-Adjustable Standing Desk", "Furniture", "Tables", 14000, 21500),
        ("Modular Bookshelf Unit", "Furniture", "Storage", 4800, 7600),
        ("Executive Leather Organizer", "Office Supplies", "Binders", 650, 1200),
        ("Laser Printer Toner Pack", "Office Supplies", "Supplies", 2100, 3400),
        ("Smart Whiteboard Kit", "Office Supplies", "Presentation", 3200, 5200),
    ]
    products_data = [(idx + 1, *item) for idx, item in enumerate(catalog)]
    cursor.executemany("INSERT INTO products VALUES (?, ?, ?, ?, ?, ?);", products_data)

    ship_modes = ["Standard Class", "Express Air", "Same Day", "Economy Ground"]
    statuses = ["Delivered", "Delivered", "Delivered", "Delivered", "Returned", "Cancelled"]

    orders_data = []
    items_data = []
    item_id = 1
    order_start = datetime(2025, 1, 1)

    for oid in range(1, 2501):
        cid = random.randint(1, 300)
        odate = (order_start + timedelta(days=random.randint(0, 680))).strftime("%Y-%m-%d")
        ship = random.choices(ship_modes, weights=[0.45, 0.30, 0.10, 0.15])[0]
        status = random.choice(statuses)
        orders_data.append((oid, cid, odate, ship, status))

        num_items = random.randint(1, 3)
        chosen_products = random.sample(products_data, num_items)
        for prod in chosen_products:
            pid = prod[0]
            cost = prod[4]
            price = prod[5]
            qty = random.randint(1, 5)
            discount = random.choice([0.0, 0.05, 0.10, 0.15, 0.20])
            net_unit_price = price * (1 - discount)
            revenue = round(net_unit_price * qty, 2)
            profit = round((net_unit_price - cost) * qty, 2) if status != "Returned" else round(-cost * 0.2 * qty, 2)
            items_data.append((item_id, oid, pid, qty, discount, revenue, profit))
            item_id += 1

    cursor.executemany("INSERT INTO orders VALUES (?, ?, ?, ?, ?);", orders_data)
    cursor.executemany("INSERT INTO order_items VALUES (?, ?, ?, ?, ?, ?, ?);", items_data)

    cursor.execute("CREATE INDEX idx_orders_date ON orders(order_date);")
    cursor.execute("CREATE INDEX idx_orders_customer ON orders(customer_id);")
    cursor.execute("CREATE INDEX idx_items_order ON order_items(order_id);")
    cursor.execute("CREATE INDEX idx_items_product ON order_items(product_id);")

    conn.commit()
    conn.close()
    print(f"Database created successfully at {DB_PATH} with 2,500 orders and {item_id - 1} line items.")


if __name__ == "__main__":
    create_database()