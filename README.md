Food Delivery Management API

1. Project Overview

The Food Delivery Management API is a backend application developed using Python and Flask. It allows users to register, log in, browse restaurants, view food menus, add food items to their cart, place orders, track order status, and make demo payments.

2. Technologies Used

- Python
- Flask
- SQLite
- REST API
- Werkzeug Security
- Visual Studio Code

3. Features

- User Registration and Login
- Secure Password Hashing
- Token-Based Authentication
- User Profile Management
- Restaurant Management
- Food Menu Management
- Shopping Cart Management
- Order Placement
- Order Tracking
- Order Status Updates
- Demo Payment
- User Logout

4. API Endpoints

Method| Endpoint| Description
POST| /register| Register a new user
POST| /login| User login
GET| /profile| View user profile
POST| /logout| User logout
GET| /restaurants| View restaurants
POST| /restaurants| Add restaurant
GET| /restaurants/1/menu| View restaurant menu
POST| /menu| Add food item
DELETE| /menu/1| Delete food item
GET| /cart| View cart
POST| /cart/add| Add item to cart
DELETE| /cart/remove/1| Remove cart item
POST| /orders| Place order
GET| /orders| View all orders
GET| /orders/1| View single order
PUT| /orders/1/status| Update order status
POST| /orders/1/pay| Make demo payment

5. Database

The project uses SQLite with the following tables:

- Users
- Tokens
- Restaurants
- Menu Items
- Cart Items
- Orders
- Order Items

6. Authentication

The API uses token-based authentication. Passwords are securely hashed using Werkzeug. Protected endpoints require a valid Bearer token.

7. How to Run the Project

1. Install Python.
2. Install Flask:
   "pip install flask"
3. Open the project folder in VS Code.
4. Run:
   "python app.py"
5. Open the API at:
   "http://127.0.0.1:5000/"

8. Testing

The API endpoints were tested using PowerShell commands in the VS Code terminal.

Successful tests include registration, login, profile retrieval, restaurant and menu operations, cart management, order placement, order tracking, payment simulation, and logout.

9. Conclusion

The Food Delivery Management API provides backend functionality for a food ordering system. It demonstrates REST API development, database connectivity, authentication, CRUD operations, and order management using Python and Flask.

Project: InternStudio Backend Development Internship – Project 2