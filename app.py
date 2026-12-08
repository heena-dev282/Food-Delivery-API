from flask import Flask, request, jsonify, g
import sqlite3
import secrets
from functools import wraps
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)

DATABASE = "food_delivery.db"


# ---------------- DATABASE CONNECTION ----------------

def get_db():
    db = sqlite3.connect(DATABASE)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys = ON")
    return db


def init_db():
    db = get_db()

    db.executescript("""
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        email TEXT UNIQUE NOT NULL,
        password TEXT NOT NULL
    );

    CREATE TABLE IF NOT EXISTS tokens (
        token TEXT PRIMARY KEY,
        user_id INTEGER NOT NULL,
        FOREIGN KEY(user_id) REFERENCES users(id)
    );

    CREATE TABLE IF NOT EXISTS restaurants (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        address TEXT NOT NULL
    );

    CREATE TABLE IF NOT EXISTS menu_items (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        restaurant_id INTEGER NOT NULL,
        name TEXT NOT NULL,
        description TEXT,
        price REAL NOT NULL,
        FOREIGN KEY(restaurant_id) REFERENCES restaurants(id)
    );

    CREATE TABLE IF NOT EXISTS cart_items (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        menu_item_id INTEGER NOT NULL,
        quantity INTEGER NOT NULL,
        UNIQUE(user_id, menu_item_id),
        FOREIGN KEY(user_id) REFERENCES users(id),
        FOREIGN KEY(menu_item_id) REFERENCES menu_items(id)
    );

    CREATE TABLE IF NOT EXISTS orders (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        total REAL NOT NULL,
        status TEXT DEFAULT 'Placed',
        payment_status TEXT DEFAULT 'Pending',
        created_at TEXT DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY(user_id) REFERENCES users(id)
    );

    CREATE TABLE IF NOT EXISTS order_items (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        order_id INTEGER NOT NULL,
        item_name TEXT NOT NULL,
        price REAL NOT NULL,
        quantity INTEGER NOT NULL,
        FOREIGN KEY(order_id) REFERENCES orders(id)
    );
    """)

    # Add sample restaurants only when the table is empty
    count = db.execute(
        "SELECT COUNT(*) FROM restaurants"
    ).fetchone()[0]

    if count == 0:
        db.execute(
            "INSERT INTO restaurants (name, address) VALUES (?, ?)",
            ("Food Palace", "Main Market")
        )

        db.execute(
            "INSERT INTO restaurants (name, address) VALUES (?, ?)",
            ("Pizza Corner", "City Center")
        )

        db.execute(
            "INSERT INTO restaurants (name, address) VALUES (?, ?)",
            ("Burger House", "Station Road")
        )

    db.commit()
    db.close()


# ---------------- AUTHENTICATION ----------------

def login_required(func):
    @wraps(func)
    def wrapper(*args, **kwargs):

        auth = request.headers.get("Authorization", "")

        if not auth.startswith("Bearer "):
            return jsonify({"error": "Login required"}), 401

        token = auth.split(" ", 1)[1]

        db = get_db()

        user = db.execute("""
            SELECT users.id, users.name, users.email
            FROM users
            JOIN tokens ON users.id = tokens.user_id
            WHERE tokens.token = ?
        """, (token,)).fetchone()

        db.close()

        if not user:
            return jsonify({"error": "Invalid or expired token"}), 401

        g.user = dict(user)

        return func(*args, **kwargs)

    return wrapper


@app.route("/")
def home():
    return jsonify({
        "message": "Food Delivery Backend API is Running!",
        "status": "success"
    })


@app.route("/register", methods=["POST"])
def register():
    data = request.get_json(silent=True) or {}

    name = data.get("name", "").strip()
    email = data.get("email", "").strip().lower()
    password = data.get("password", "")

    if not name or not email or not password:
        return jsonify({"error": "All fields are required"}), 400

    if len(password) < 6:
        return jsonify({"error": "Password must be at least 6 characters"}), 400

    db = get_db()

    try:
        db.execute("""
            INSERT INTO users (name, email, password)
            VALUES (?, ?, ?)
        """, (name, email, generate_password_hash(password)))

        db.commit()

        return jsonify({
            "message": "Registration successful"
        }), 201

    except sqlite3.IntegrityError:
        return jsonify({"error": "Email already registered"}), 409

    finally:
        db.close()


@app.route("/login", methods=["POST"])
def login():
    data = request.get_json(silent=True) or {}

    email = data.get("email", "").strip().lower()
    password = data.get("password", "")

    db = get_db()

    user = db.execute(
        "SELECT * FROM users WHERE email = ?",
        (email,)
    ).fetchone()

    if not user or not check_password_hash(user["password"], password):
        db.close()
        return jsonify({"error": "Invalid email or password"}), 401

    token = secrets.token_urlsafe(32)

    db.execute(
        "INSERT INTO tokens (token, user_id) VALUES (?, ?)",
        (token, user["id"])
    )

    db.commit()
    db.close()

    return jsonify({
        "message": "Login successful",
        "token": token,
        "user": {
            "id": user["id"],
            "name": user["name"],
            "email": user["email"]
        }
    })


@app.route("/logout", methods=["POST"])
@login_required
def logout():
    token = request.headers["Authorization"].split(" ", 1)[1]

    db = get_db()
    db.execute("DELETE FROM tokens WHERE token = ?", (token,))
    db.commit()
    db.close()

    return jsonify({"message": "Logout successful"})


@app.route("/profile", methods=["GET"])
@login_required
def profile():
    return jsonify({
        "user": g.user
    })


# ---------------- RESTAURANTS ----------------

@app.route("/restaurants", methods=["GET"])
def get_restaurants():
    db = get_db()

    restaurants = db.execute(
        "SELECT * FROM restaurants"
    ).fetchall()

    db.close()

    return jsonify([dict(r) for r in restaurants])


@app.route("/restaurants", methods=["POST"])
@login_required
def add_restaurant():
    data = request.get_json(silent=True) or {}

    name = data.get("name", "").strip()
    address = data.get("address", "").strip()

    if not name or not address:
        return jsonify({"error": "Name and address are required"}), 400

    db = get_db()

    cursor = db.execute("""
        INSERT INTO restaurants (name, address)
        VALUES (?, ?)
    """, (name, address))

    db.commit()
    restaurant_id = cursor.lastrowid
    db.close()

    return jsonify({
        "message": "Restaurant added successfully",
        "restaurant_id": restaurant_id
    }), 201


# ---------------- FOOD MENU ----------------

@app.route("/restaurants/<int:restaurant_id>/menu", methods=["GET"])
def get_menu(restaurant_id):
    db = get_db()

    restaurant = db.execute(
        "SELECT * FROM restaurants WHERE id = ?",
        (restaurant_id,)
    ).fetchone()

    if not restaurant:
   
     db.close()
        return jsonify({"error": "Restaurant not found"}), 404

    items = db.execute("""
        SELECT * FROM menu_items
        WHERE restaurant_id = ?
    """, (restaurant_id,)).fetchall()

    db.close()

    return jsonify({
        "restaurant": dict(restaurant),
        "menu": [dict(item) for item in items]
    })


@app.route("/menu", methods=["POST"])
@login_required
def add_menu_item():
    data = request.get_json(silent=True) or {}

    restaurant_id = data.get("restaurant_id")
    name = data.get("name", "").strip()
    description = data.get("description", "")
    price = data.get("price")

    if not restaurant_id or not name or price is None:
        return jsonify({"error": "Required fields are missing"}), 400

    try:
        price = float(price)
        if price <= 0:
            raise ValueError
    except (ValueError, TypeError):
        return jsonify({"error": "Price must be greater than zero"}), 400

    db = get_db()

    restaurant = db.execute(
        "SELECT id FROM restaurants WHERE id = ?",
        (restaurant_id,)
    ).fetchone()

    if not restaurant:
        db.close()
        return jsonify({"error": "Restaurant not found"}), 404

    cursor = db.execute("""
        INSERT INTO menu_items
        (restaurant_id, name, description, price)
        VALUES (?, ?, ?, ?)
    """, (restaurant_id, name, description, price))

    db.commit()
    item_id = cursor.lastrowid
    db.close()

    return jsonify({
        "message": "Food item added successfully",
        "item_id": item_id
    }), 201


@app.route("/menu/<int:item_id>", methods=["DELETE"])
@login_required
def delete_menu_item(item_id):
    db = get_db()

    item = db.execute(
        "SELECT id FROM menu_items WHERE id = ?",
        (item_id,)
    ).fetchone()

    if not item:
        db.close()
        return jsonify({"error": "Food item not found"}), 404

    db.execute("DELETE FROM menu_items WHERE id = ?", (item_id,))
    db.commit()
    db.close()

    return jsonify({"message": "Food item deleted successfully"})


# ---------------- SHOPPING CART ----------------

@app.route("/cart", methods=["GET"])
@login_required
def get_cart():
    db = get_db()

    items = db.execute("""
        SELECT
            cart_items.id,
            menu_items.name,
            menu_items.price,
            cart_items.quantity,
            menu_items.price * cart_items.quantity AS subtotal
        FROM cart_items
        JOIN menu_items ON cart_items.menu_item_id = menu_items.id
        WHERE cart_items.user_id = ?
    """, (g.user["id"],)).fetchall()

    total = sum(item["subtotal"] for item in items)

    db.close()

    return jsonify({
        "cart": [dict(item) for item in items],
        "total": round(total, 2)
    })


@app.route("/cart/add", methods=["POST"])
@login_required
def add_to_cart():
    data = request.get_json(silent=True) or {}

    item_id = data.get("item_id")
    quantity = data.get("quantity", 1)

    try:
        quantity = int(quantity)
        if quantity <= 0:
            raise ValueError
    except (ValueError, TypeError):
        return jsonify({"error": "Quantity must be a positive integer"}), 400

    if not item_id:
        return jsonify({"error": "Item ID is required"}), 400

    db = get_db()

    item = db.execute(
        "SELECT id FROM menu_items WHERE id = ?",
        (item_id,)
    ).fetchone()

    if not item:
        db.close()
        return jsonify({"error": "Food item not found"}), 404

    db.execute("""
        INSERT INTO cart_items (user_id, menu_item_id, quantity)
        VALUES (?, ?, ?)
        ON CONFLICT(user_id, menu_item_id)
        DO UPDATE SET quantity = quantity + excluded.quantity
    """, (g.user["id"], item_id, quantity))

    db.commit()
    db.close()

    return jsonify({"message": "Item added to cart successfully"}), 201


@app.route("/cart/remove/<int:item_id>", methods=["DELETE"])
@login_required
def remove_from_cart(item_id):
    db = get_db()

    cursor = db.execute("""
        DELETE FROM cart_items
        WHERE user_id = ? AND menu_item_id = ?
    """, (g.user["id"], item_id))

    db.commit()
    db.close()

    if cursor.rowcount == 0:
        return jsonify({"error": "Cart item not found"}), 404

    return jsonify({"message": "Item removed from cart"})


# ---------------- ORDERS ----------------

@app.route("/orders", methods=["POST"])
@login_required
def place_order():
    db = get_db()

    try:
        db.execute("BEGIN")

        cart = db.execute("""
            SELECT
                menu_items.name,
                menu_items.price,
                cart_items.quantity
            FROM cart_items
            JOIN menu_items ON cart_items.menu_item_id = menu_items.id
            WHERE cart_items.user_id = ?
        """, (g.user["id"],)).fetchall()

        if not cart:
            db.rollback()
            return jsonify({"error": "Your cart is empty"}), 400

        total = sum(
            item["price"] * item["quantity"] for item in cart
        )

        cursor = db.execute("""
            INSERT INTO orders (user_id, total)
            VALUES (?, ?)
        """, (g.user["id"], total))

        order_id = cursor.lastrowid

        for item in cart:
            db.execute("""
                INSERT INTO order_items
                (order_id, item_name, price, quantity)
                VALUES (?, ?, ?, ?)
            """, (
                order_id,
                item["name"],
                item["price"],
                item["quantity"]
            ))

        db.execute(
            "DELETE FROM cart_items WHERE user_id = ?",
            (g.user["id"],)
        )

        db.commit()

        return jsonify({
            "message": "Order placed successfully",
            "order_id": order_id,
            "total": round(total, 2),
            "status": "Placed",
            "payment_status": "Pending"
        }), 201

    except Exception:
        db.rollback()
        return jsonify({"error": "Could not place order"}), 500

    finally:
        db.close()


@app.route("/orders", methods=["GET"])
@login_required
def get_orders():
    db = get_db()

    orders = db.execute("""
        SELECT * FROM orders
        WHERE user_id = ?
        ORDER BY id DESC
    """, (g.user["id"],)).fetchall()

    result = []

    for order in orders:
        items = db.execute("""
            SELECT item_name, price, quantity
            FROM order_items
            WHERE order_id = ?
        """, (order["id"],)).fetchall()

        result.append({
            **dict(order),
            "items": [dict(item) for item in items]
        })

    db.close()

    return jsonify({"orders": result})


@app.route("/orders/<int:order_id>", methods=["GET"])
@login_required
def get_order(order_id):
    db = get_db()

    order = db.execute("""
        SELECT * FROM orders
        WHERE id = ? AND user_id = ?
    """, (order_id, g.user["id"])).fetchone()

    if not order:
        db.close()
        return jsonify({"error": "Order not found"}), 404

    items = db.execute("""
        SELECT item_name, price, quantity
        FROM order_items WHERE order_id = ?
    """, (order_id,)).fetchall()

    db.close()

    return jsonify({
        "order": dict(order),
        "items": [dict(item) for item in items]
    })


@app.route("/orders/<int:order_id>/status", methods=["PUT"])
@login_required
def update_order_status(order_id):
    data = request.get_json(silent=True) or {}

    status = data.get("status")

    allowed_statuses = [
        "Placed",
        "Confirmed",
        "Preparing",
        "Out for Delivery",
        "Delivered",
        "Cancelled"
    ]

    if status not in allowed_statuses:
        return jsonify({
            "error": "Invalid order status",
            "allowed_statuses": allowed_statuses
        }), 400

    db = get_db()

    order = db.execute("""
        SELECT id FROM orders
        WHERE id = ? AND user_id = ?
    """, (order_id, g.user["id"])).fetchone()

    if not order:
        db.close()
        return jsonify({"error": "Order not found"}), 404

    db.execute(
        "UPDATE orders SET status = ? WHERE id = ?",
        (status, order_id)
    )

    db.commit()
    db.close()

    return jsonify({
        "message": "Order status updated",
        "status": status
    })


# ---------------- DEMO PAYMENT ----------------

@app.route("/orders/<int:order_id>/pay", methods=["POST"])
@login_required
def make_payment(order_id):
    db = get_db()

    order = db.execute("""
        SELECT * FROM orders
        WHERE id = ? AND user_id = ?
    """, (order_id, g.user["id"])).fetchone()

    if not order:
        db.close()
        return jsonify({"error": "Order not found"}), 404

    if order["payment_status"] == "Paid":
        db.close()
        return jsonify({"error": "Order already paid"}), 400

    db.execute("""
        UPDATE orders
        SET payment_status = 'Paid'
        WHERE id = ?
    """, (order_id,))

    db.commit()
    db.close()

    return jsonify({
        "message": "Demo payment successful",
        "order_id": order_id,
        "payment_status": "Paid"
    })


# ---------------- START SERVER ----------------

init_db()

if __name__ == "__main__":
    app.run()











    


# ---------------- START SERVER ----------------
