# Database Schema – Food Delivery API

The project uses SQLite as its database.

## 1. Users
- id – Primary Key
- name – User name
- email – User email
- password – Hashed password
- role – Customer, Restaurant, Delivery Partner, or Admin

## 2. Tokens
- token – Authentication token
- user_id – Foreign Key referencing Users

## 3. Restaurants
- id – Primary Key
- name – Restaurant name
- address – Restaurant address
- owner_id – Restaurant owner

## 4. Categories
- id – Primary Key
- name – Food category name

## 5. Menu Items
- id – Primary Key
- restaurant_id – Foreign Key referencing Restaurants
- category_id – Foreign Key referencing Categories
- name – Food item name
- description – Item description
- price – Item price

## 6. Addresses
- id – Primary Key
- user_id – Foreign Key referencing Users
- address – Customer delivery address

## 7. Cart Items
- id – Primary Key
- user_id – Foreign Key referencing Users
- menu_item_id – Foreign Key referencing Menu Items
- quantity – Item quantity

## 8. Orders
- id – Primary Key
- user_id – Foreign Key referencing Users
- address_id – Delivery address
- status – Order status

## 9. Order Items
- id – Primary Key
- order_id – Foreign Key referencing Orders
- menu_item_id – Foreign Key referencing Menu Items
- quantity – Ordered quantity
- price – Item price

## Relationships
- One user can have multiple addresses.
- One restaurant can have multiple menu items.
- One category can contain multiple menu items.
- One user can place multiple orders.
- One order can contain multiple order items.





