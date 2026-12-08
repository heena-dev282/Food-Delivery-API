# Food Delivery API

A backend REST API for a food delivery application built using Python, Flask, and SQLite.

## Technologies Used
- Python
- Flask
- SQLite
- REST API
- GitHub
- Render

## Features
1. User Registration and Login
2. User Authentication
3. Restaurant Management
4. Menu Management
5. Food Categories
6. Cart Management
7. Order Creation
8. Order Status Management
9. Customer Order History
10. Address Management
11. Delivery Status Management
12. Search and Filtering
13. Role-Based Access Control
14. Restaurant Order Management

## User Roles
- Customer
- Restaurant
- Delivery Partner
- Admin

## API Endpoints

| Method | Endpoint | Description |
|---|---|---|
| GET | / | API home |
| GET | /restaurants | Get restaurants |
| GET | /categories | Get food categories |
| GET | /restaurants/1/menu | Get restaurant menu |
| POST | /register | Register user |
| POST | /login | User login |
| POST | /logout | User logout |
| GET | /profile | User profile |

## Database
The project uses SQLite to store:
- Users
- Authentication tokens
- Restaurants
- Food categories
- Menu items
- Cart items
- Orders
- Order items
- Addresses

## Live API
https://food-delivery-api-57s1.onrender.com

## GitHub Repository
https://github.com/heena-dev282/Food-Delivery-API

## Installation

1. Clone the repository.
2. Install dependencies:

```bash
pip install -r requirements.txt
```

3. Run the application:

```bash
python app.py
```

## Developed As
InternStudio Backend Development Internship – Project 2






