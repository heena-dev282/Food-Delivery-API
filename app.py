from flask import Flask, request, jsonify, g
import sqlite3
import secrets
from functools import wraps
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
DATABASE = "food_delivery.db"

# ---------------- DATABASE ----------------

def get_db():
    db = sqlite3.connect(DATABASE)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys = ON")
    return db


def add_column(db, table, column, definition):
    columns = [r["name"] for r in db.execute(
        f"PRAGMA table_info({table})"
    ).fetchall()]
    if column not in columns:
        db.execute(
            f"ALTER TABLE {table} ADD COLUMN {column} {definition}"
        )


def init_db():
    db = get_db()

    db.executescript("""
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        email TEXT UNIQUE NOT NULL,
        password TEXT NOT NULL,
        role TEXT NOT NULL DEFAULT 'Customer'
    );

    CREATE TABLE IF NOT EXISTS tokens (
        token TEXT PRIMARY KEY,
        user_id INTEGER NOT NULL REFERENCES users(id)
    );

    CREATE TABLE IF NOT EXISTS restaurants (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        address TEXT NOT NULL,
        owner_id INTEGER REFERENCES users(id)
    );

    CREATE TABLE IF NOT EXISTS categories (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT UNIQUE NOT NULL
    );

    CREATE TABLE IF NOT EXISTS menu_items (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        restaurant_id INTEGER NOT NULL REFERENCES restaurants(id),
        name TEXT NOT NULL,
        description TEXT,
        price REAL NOT NULL,
        category_id INTEGER REFERENCES categories(id)
    );

    CREATE TABLE IF NOT EXISTS addresses (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL REFERENCES users(id),
        address TEXT NOT NULL,
        city TEXT NOT NULL,
        pincode TEXT NOT NULL
    );

    CREATE TABLE IF NOT EXISTS cart_items (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL REFERENCES users(id),
        menu_item_id INTEGER NOT NULL REFERENCES menu_items(id),
        quantity INTEGER NOT NULL,
        UNIQUE(user_id, menu_item_id)
    );

    CREATE TABLE IF NOT EXISTS orders (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL REFERENCES users(id),
        total REAL NOT NULL,
        status TEXT DEFAULT 'Placed',
        payment_status TEXT DEFAULT 'Pending',
        created_at TEXT DEFAULT CURRENT_TIMESTAMP,
        address_id INTEGER REFERENCES addresses(id),
        delivery_partner_id INTEGER REFERENCES users(id),
        delivery_status TEXT DEFAULT 'Pending'
    );

    CREATE TABLE IF NOT EXISTS order_items (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        order_id INTEGER NOT NULL REFERENCES orders(id),
        item_name TEXT NOT NULL,
        price REAL NOT NULL,
        quantity INTEGER NOT NULL
    );
    """)

    # Migrate existing databases safely
    add_column(db, "restaurants", "owner_id", "INTEGER")
    add_column(db, "menu_items", "category_id", "INTEGER")
    add_column(db, "orders", "address_id", "INTEGER")
    add_column(db, "orders", "delivery_partner_id", "INTEGER")
    add_column(db, "orders", "delivery_status", "TEXT DEFAULT 'Pending'")

    if db.execute("SELECT COUNT(*) FROM restaurants").fetchone()[0] == 0:
        db.executemany(
            "INSERT INTO restaurants (name,address) VALUES (?,?)",
            [
                ("Food Palace", "Main Market"),
                ("Pizza Corner", "City Center"),
                ("Burger House", "Station Road")
            ]
        )

    db.executemany(
        "INSERT OR IGNORE INTO categories (name) VALUES (?)",
        [("Pizza",), ("Burger",), ("Indian",), ("Chinese",), ("Drinks",)]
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
            SELECT users.id, users.name, users.email, users.role
            FROM users JOIN tokens ON users.id = tokens.user_id
            WHERE tokens.token = ?
        """, (token,)).fetchone()
        db.close()

        if not user:
            return jsonify({"error": "Invalid token"}), 401

        g.user = dict(user)
        return func(*args, **kwargs)
    return wrapper


def roles_required(*roles):
    def decorator(func):
        @wraps(func)
        @login_required
        def wrapper(*args, **kwargs):
            if g.user["role"] not in roles:
                return jsonify({"error": "Permission denied"}), 403
            return func(*args, **kwargs)
        return wrapper
    return decorator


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
            INSERT INTO users (name,email,password,role)
            VALUES (?,?,?,'Customer')
        """, (name, email, generate_password_hash(password)))
        db.commit()
        return jsonify({"message": "Registration successful"}), 201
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
        "SELECT * FROM users WHERE email=?", (email,)
    ).fetchone()

    if not user or not check_password_hash(user["password"], password):
        db.close()
        return jsonify({"error": "Invalid email or password"}), 401

    token = secrets.token_urlsafe(32)
    db.execute(
        "INSERT INTO tokens (token,user_id) VALUES (?,?)",
        (token, user["id"])
    )
    db.commit()
    result = {
        "id": user["id"],
        "name": user["name"],
        "email": user["email"],
        "role": user["role"],
        "token": token
    }
    db.close()
    return jsonify({"message": "Login successful", **result})


@app.route("/logout", methods=["POST"])
@login_required
def logout():
    token = request.headers["Authorization"].split(" ", 1)[1]
    db = get_db()
    db.execute("DELETE FROM tokens WHERE token=?", (token,))
    db.commit()
    db.close()
    return jsonify({"message": "Logout successful"})


@app.route("/profile")
@login_required
def profile():
    return jsonify({"user": g.user})


# ---------------- ADMIN / USER ROLES ----------------

@app.route("/admin/users/<int:user_id>/role", methods=["PUT"])
@roles_required("Admin")
def change_user_role(user_id):
    data = request.get_json(silent=True) or {}
    role = data.get("role")
    if role not in ("Customer", "Restaurant", "Delivery Partner", "Admin"):
        return jsonify({"error": "Invalid role"}), 400

    db = get_db()
    cursor = db.execute(
        "UPDATE users SET role=? WHERE id=?", (role, user_id)
    )
    db.commit()
    db.close()
    if cursor.rowcount == 0:
        return jsonify({"error": "User not found"}), 404
    return jsonify({"message": "User role updated", "role": role})


# ---------------- RESTAURANTS ----------------

@app.route("/restaurants", methods=["GET"])
def get_restaurants():
    search = request.args.get("search", "").strip()
    db = get_db()
    rows = db.execute("""
        SELECT * FROM restaurants
        WHERE name LIKE ? OR address LIKE ?
        ORDER BY name
    """, (f"%{search}%", f"%{search}%")).fetchall()
    db.close()
    return jsonify([dict(r) for r in rows])


@app.route("/restaurants", methods=["POST"])
@roles_required("Admin")
def add_restaurant():
    data = request.get_json(silent=True) or {}
    name = data.get("name", "").strip()
    address = data.get("address", "").strip()
    owner_id = data.get("owner_id")

    if not name or not address:
        return jsonify({"error": "Name and address required"}), 400

    db = get_db()
    if owner_id:
        owner = db.execute(
            "SELECT id FROM users WHERE id=? AND role='Restaurant'",
            (owner_id,)
        ).fetchone()
        if not owner:
            db.close()
            return jsonify({"error": "Restaurant owner not found"}), 404

    cur = db.execute(
        "INSERT INTO restaurants (name,address,owner_id) VALUES (?,?,?)",
        (name, address, owner_id)
    )
    db.commit()
    new_id = cur.lastrowid
    db.close()
    return jsonify({"message": "Restaurant added", "restaurant_id": new_id}), 201


# ---------------- CATEGORIES ----------------

@app.route("/categories", methods=["GET"])
def get_categories():
    db = get_db()
    rows = db.execute("SELECT * FROM categories ORDER BY name").fetchall()
    db.close()
    return jsonify([dict(r) for r in rows])


@app.route("/categories", methods=["POST"])
@roles_required("Admin")
def add_category():
    data = request.get_json(silent=True) or {}
    name = data.get("name", "").strip()
    if not name:
        return jsonify({"error": "Category name required"}), 400
    db = get_db()
    try:
        db.execute("INSERT INTO categories (name) VALUES (?)", (name,))
        db.commit()
        return jsonify({"message": "Category added"}), 201
    except sqlite3.IntegrityError:
        return jsonify({"error": "Category already exists"}), 409
    finally:
        db.close()


# ---------------- MENU ----------------

@app.route("/restaurants/<int:restaurant_id>/menu", methods=["GET"])
def get_menu(restaurant_id):
    search = request.args.get("search", "").strip()
    category_id = request.args.get("category_id")

    db = get_db()
    restaurant = db.execute(
        "SELECT * FROM restaurants WHERE id=?", (restaurant_id,)
    ).fetchone()
    if not restaurant:
        db.close()
        return jsonify({"error": "Restaurant not found"}), 404

    query = """
        SELECT menu_items.*, categories.name AS category
        FROM menu_items
        LEFT JOIN categories ON menu_items.category_id=categories.id
        WHERE restaurant_id=? AND menu_items.name LIKE ?
    """
    params = [restaurant_id, f"%{search}%"]

    if category_id:
        query += " AND category_id=?"
        params.append(category_id)

    rows = db.execute(query, params).fetchall()
    db.close()
    return jsonify({
        "restaurant": dict(restaurant),
        "menu": [dict(r) for r in rows]
    })


@app.route("/menu", methods=["POST"])
@roles_required("Admin", "Restaurant")
def add_menu_item():
    data = request.get_json(silent=True) or {}
    restaurant_id = data.get("restaurant_id")
    name = data.get("name", "").strip()
    description = data.get("description", "")
    category_id = data.get("category_id")
    try:
        price = float(data.get("price"))
        if price <= 0:
            raise ValueError
    except (ValueError, TypeError):
        return jsonify({"error": "Valid positive price required"}), 400

    if not restaurant_id or not name:
        return jsonify({"error": "Restaurant ID and name required"}), 400

    db = get_db()
    restaurant = db.execute(
        "SELECT * FROM restaurants WHERE id=?", (restaurant_id,)
    ).fetchone()
    if not restaurant:
        db.close()
        return jsonify({"error": "Restaurant not found"}), 404

    if g.user["role"] == "Restaurant" and restaurant["owner_id"] != g.user["id"]:
        db.close()
        return jsonify({"error": "Not your restaurant"}), 403

    cur = db.execute("""
        INSERT INTO menu_items
        (restaurant_id,name,description,price,category_id)
        VALUES (?,?,?,?,?)
    """, (restaurant_id, name, description, price, category_id))
    db.commit()
    item_id = cur.lastrowid
    db.close()
    return jsonify({"message": "Menu item added", "item_id": item_id}), 201


@app.route("/menu/<int:item_id>", methods=["DELETE"])
@roles_required("Admin", "Restaurant")
def delete_menu_item(item_id):
    db = get_db()
    item = db.execute("""
        SELECT menu_items.*, restaurants.owner_id
        FROM menu_items JOIN restaurants
        ON menu_items.restaurant_id=restaurants.id
        WHERE menu_items.id=?
    """, (item_id,)).fetchone()

    if not item:
        db.close()
        return jsonify({"error": "Food item not found"}), 404

    if g.user["role"] == "Restaurant" and item["owner_id"] != g.user["id"]:
        db.close()
        return jsonify({"error": "Not your restaurant"}), 403

    db.execute("DELETE FROM menu_items WHERE id=?", (item_id,))
    db.commit()
    db.close()
    return jsonify({"message": "Menu item deleted"})


# ---------------- CUSTOMER ADDRESSES ----------------

@app.route("/addresses", methods=["GET"])
@roles_required("Customer")
def get_addresses():
    db = get_db()
    rows = db.execute(
        "SELECT * FROM addresses WHERE user_id=?",
        (g.user["id"],)
    ).fetchall()
    db.close()
    return jsonify([dict(r) for r in rows])


@app.route("/addresses", methods=["POST"])
@roles_required("Customer")
def add_address():
    data = request.get_json(silent=True) or {}
    address = data.get("address", "").strip()
    city = data.get("city", "").strip()
    pincode = data.get("pincode", "").strip()
    if not address or not city or not pincode:
        return jsonify({"error": "Address, city and pincode required"}), 400

    db = get_db()
    cur = db.execute("""
        INSERT INTO addresses (user_id,address,city,pincode)
        VALUES (?,?,?,?)
    """, (g.user["id"], address, city, pincode))
    db.commit()
    address_id = cur.lastrowid
    db.close()
    return jsonify({"message": "Address saved", "address_id": address_id}), 201


@app.route("/addresses/<int:address_id>", methods=["DELETE"])
@roles_required("Customer")
def delete_address(address_id):
    db = get_db()
    cur = db.execute(
        "DELETE FROM addresses WHERE id=? AND user_id=?",
        (address_id, g.user["id"])
    )
    db.commit()
    db.close()
    if not cur.rowcount:
        return jsonify({"error": "Address not found"}), 404
    return jsonify({"message": "Address deleted"})


# ---------------- CART ----------------

@app.route("/cart", methods=["GET"])
@roles_required("Customer")
def get_cart():
    db = get_db()
    rows = db.execute("""
        SELECT cart_items.id, menu_items.id AS item_id,
        menu_items.name, menu_items.price, cart_items.quantity,
        menu_items.price*cart_items.quantity AS subtotal
        FROM cart_items JOIN menu_items
        ON cart_items.menu_item_id=menu_items.id
        WHERE cart_items.user_id=?
    """, (g.user["id"],)).fetchall()
    total = sum(r["subtotal"] for r in rows)
    db.close()
    return jsonify({"cart": [dict(r) for r in rows], "total": round(total, 2)})


@app.route("/cart/add", methods=["POST"])
@roles_required("Customer")
def add_to_cart():
    data = request.get_json(silent=True) or {}
    item_id = data.get("item_id")
    try:
        quantity = int(data.get("quantity", 1))
        if quantity <= 0:
            raise ValueError
    except (ValueError, TypeError):
        return jsonify({"error": "Quantity must be positive"}), 400

    db = get_db()
    item = db.execute(
        "SELECT id FROM menu_items WHERE id=?", (item_id,)
    ).fetchone()
    if not item:
        db.close()
        return jsonify({"error": "Food item not found"}), 404

    db.execute("""
        INSERT INTO cart_items (user_id,menu_item_id,quantity)
        VALUES (?,?,?)
        ON CONFLICT(user_id,menu_item_id)
        DO UPDATE SET quantity=quantity+excluded.quantity
    """, (g.user["id"], item_id, quantity))
    db.commit()
    db.close()
    return jsonify({"message": "Item added to cart"}), 201


@app.route("/cart/remove/<int:item_id>", methods=["DELETE"])
@roles_required("Customer")
def remove_from_cart(item_id):
    db = get_db()
    cur = db.execute(
        "DELETE FROM cart_items WHERE user_id=? AND menu_item_id=?",
        (g.user["id"], item_id)
    )
    db.commit()
    db.close()
    if not cur.rowcount:
        return jsonify({"error": "Cart item not found"}), 404
    return jsonify({"message": "Item removed"})


# ---------------- ORDERS ----------------

@app.route("/orders", methods=["POST"])
@roles_required("Customer")
def place_order():
    data = request.get_json(silent=True) or {}
    address_id = data.get("address_id")
    db = get_db()

    address = db.execute(
        "SELECT id FROM addresses WHERE id=? AND user_id=?",
        (address_id, g.user["id"])
    ).fetchone()
    if not address:
        db.close()
        return jsonify({"error": "Select a valid saved address"}), 400

    try:
        cart = db.execute("""
            SELECT menu_items.name, menu_items.price, cart_items.quantity
            FROM cart_items JOIN menu_items
            ON cart_items.menu_item_id=menu_items.id
            WHERE cart_items.user_id=?
        """, (g.user["id"],)).fetchall()

        if not cart:
            db.close()
            return jsonify({"error": "Your cart is empty"}), 400

        total = sum(r["price"] * r["quantity"] for r in cart)
        cur = db.execute("""
            INSERT INTO orders (user_id,total,address_id)
            VALUES (?,?,?)
        """, (g.user["id"], total, address_id))
        order_id = cur.lastrowid

        for item in cart:
            db.execute("""
                INSERT INTO order_items
                (order_id,item_name,price,quantity)
                VALUES (?,?,?,?)
            """, (order_id, item["name"], item["price"], item["quantity"]))

        db.execute("DELETE FROM cart_items WHERE user_id=?", (g.user["id"],))
        db.commit()
        return jsonify({
            "message": "Order placed",
            "order_id": order_id,
            "total": round(total, 2),
            "status": "Placed"
        }), 201
    except Exception:
        db.rollback()
        return jsonify({"error": "Could not place order"}), 500
    finally:
        db.close()


@app.route("/orders", methods=["GET"])
@roles_required("Customer")
def get_orders():
    db = get_db()
    orders = db.execute(
        "SELECT * FROM orders WHERE user_id=? ORDER BY id DESC",
        (g.user["id"],)
    ).fetchall()
    result = []
    for order in orders:
        items = db.execute(
            "SELECT item_name,price,quantity FROM order_items WHERE order_id=?",
            (order["id"],)
        ).fetchall()
        result.append({**dict(order), "items": [dict(i) for i in items]})
    db.close()
    return jsonify({"orders": result})


@app.route("/orders/<int:order_id>", methods=["GET"])
@roles_required("Customer")
def get_order(order_id):
    db = get_db()
    order = db.execute(
        "SELECT * FROM orders WHERE id=? AND user_id=?",
        (order_id, g.user["id"])
    ).fetchone()
    if not order:
        db.close()
        return jsonify({"error": "Order not found"}), 404
    items = db.execute(
        "SELECT * FROM order_items WHERE order_id=?", (order_id,)
    ).fetchall()
    db.close()
    return jsonify({"order": dict(order), "items": [dict(i) for i in items]})


# ---------------- RESTAURANT ORDER MANAGEMENT ----------------

@app.route("/restaurant/orders", methods=["GET"])
@roles_required("Restaurant", "Admin")
def restaurant_orders():
    db = get_db()
    if g.user["role"] == "Admin":
        rows = db.execute("""
            SELECT DISTINCT orders.* FROM orders
            JOIN order_items ON orders.id=order_items.order_id
        """).fetchall()
    else:
        rows = db.execute("""
            SELECT DISTINCT orders.* FROM orders
            JOIN order_items ON orders.id=order_items.order_id
            JOIN menu_items ON menu_items.name=order_items.item_name
            JOIN restaurants ON restaurants.id=menu_items.restaurant_id
            WHERE restaurants.owner_id=?
        """, (g.user["id"],)).fetchall()
    db.close()
    return jsonify({"orders": [dict(r) for r in rows]})


@app.route("/restaurant/orders/<int:order_id>/status", methods=["PUT"])
@roles_required("Restaurant", "Admin")
def restaurant_update_order(order_id):
    data = request.get_json(silent=True) or {}
    status = data.get("status")
    allowed = ["Confirmed", "Preparing", "Ready", "Cancelled"]
    if status not in allowed:
        return jsonify({"error": "Invalid status", "allowed": allowed}), 400

    db = get_db()
    if g.user["role"] == "Admin":
        order = db.execute("SELECT id FROM orders WHERE id=?", (order_id,)).fetchone()
    else:
        order = db.execute("""
            SELECT DISTINCT orders.id FROM orders
            JOIN order_items ON orders.id=order_items.order_id
            JOIN menu_items ON menu_items.name=order_items.item_name
            JOIN restaurants ON restaurants.id=menu_items.restaurant_id
            WHERE orders.id=? AND restaurants.owner_id=?
        """, (order_id, g.user["id"])).fetchone()

    if not order:
        db.close()
        return jsonify({"error": "Order not found for your restaurant"}), 404

    db.execute("UPDATE orders SET status=? WHERE id=?", (status, order_id))
    db.commit()
    db.close()
    return jsonify({"message": "Order status updated", "status": status})


# ---------------- DELIVERY PARTNER ----------------

@app.route("/delivery/orders", methods=["GET"])
@roles_required("Delivery Partner", "Admin")
def delivery_orders():
    db = get_db()
    if g.user["role"] == "Admin":
        rows = db.execute(
            "SELECT * FROM orders WHERE delivery_partner_id IS NOT NULL"
        ).fetchall()
    else:
        rows = db.execute(
            "SELECT * FROM orders WHERE delivery_partner_id=?",
            (g.user["id"],)
        ).fetchall()
    db.close()
    return jsonify({"orders": [dict(r) for r in rows]})


@app.route("/admin/orders/<int:order_id>/assign-delivery", methods=["PUT"])
@roles_required("Admin")
def assign_delivery(order_id):
    data = request.get_json(silent=True) or {}
    partner_id = data.get("delivery_partner_id")
    db = get_db()
    partner = db.execute(
        "SELECT id FROM users WHERE id=? AND role='Delivery Partner'",
        (partner_id,)
    ).fetchone()
    if not partner:
        db.close()
        return jsonify({"error": "Delivery partner not found"}), 404
    cur = db.execute(
        "UPDATE orders SET delivery_partner_id=? WHERE id=?",
        (partner_id, order_id)
    )
    db.commit()
    db.close()
    if not cur.rowcount:
        return jsonify({"error": "Order not found"}), 404
    return jsonify({"message": "Delivery partner assigned"})


@app.route("/delivery/orders/<int:order_id>/status", methods=["PUT"])
@roles_required("Delivery Partner", "Admin")
def update_delivery_status(order_id):
    data = request.get_json(silent=True) or {}
    status = data.get("delivery_status")
    allowed = ["Picked Up", "On the Way", "Delivered"]
    if status not in allowed:
        return jsonify({"error": "Invalid delivery status", "allowed": allowed}), 400

    db = get_db()
    if g.user["role"] == "Admin":
        order = db.execute("SELECT id FROM orders WHERE id=?", (order_id,)).fetchone()
    else:
        order = db.execute("""
            SELECT id FROM orders
            WHERE id=? AND delivery_partner_id=?
        """, (order_id, g.user["id"])).fetchone()

    if not order:
        db.close()
        return jsonify({"error": "Assigned order not found"}), 404

    db.execute("""
        UPDATE orders SET delivery_status=? WHERE id=?
    """, (status, order_id))
    if status == "Delivered":
        db.execute("UPDATE orders SET status='Delivered' WHERE id=?", (order_id,))
    db.commit()
    db.close()
    return jsonify({"message": "Delivery status updated", "delivery_status": status})


# ---------------- DEMO PAYMENT ----------------

@app.route("/orders/<int:order_id>/pay", methods=["POST"])
@roles_required("Customer")
def make_payment(order_id):
    db = get_db()
    order = db.execute(
        "SELECT * FROM orders WHERE id=? AND user_id=?",
        (order_id, g.user["id"])
    ).fetchone()
    if not order:
        db.close()
        return jsonify({"error": "Order not found"}), 404
    if order["payment_status"] == "Paid":
        db.close()
        return jsonify({"error": "Already paid"}), 400
    db.execute("UPDATE orders SET payment_status='Paid' WHERE id=?", (order_id,))
    db.commit()
    db.close()
    return jsonify({"message": "Demo payment successful", "payment_status": "Paid"})


# ---------------- START ----------------

init_db()

if __name__ == "__main__":
    app.run()







