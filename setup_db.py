import mysql.connector
import hashlib

# UPDATE THIS WITH YOUR MYSQL PASSWORD
MYSQL_PASSWORD = 'sajalasiya@9417'  # ← PUT YOUR MYSQL PASSWORD INSIDE THE QUOTES

def hash_password(password):
    return hashlib.sha256(password.encode()).hexdigest()

print("Setting up database...")

try:
    # Connect to MySQL
    conn = mysql.connector.connect(
        host='localhost',
        user='root',
        password=MYSQL_PASSWORD
    )
    cursor = conn.cursor()
    
    # Create database
    cursor.execute("CREATE DATABASE IF NOT EXISTS restaurant_db")
    cursor.execute("USE restaurant_db")
    
    # Create roles table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS roles (
            role_id INT PRIMARY KEY AUTO_INCREMENT,
            role_name VARCHAR(50) UNIQUE NOT NULL
        )
    """)
    
    # Create users table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS users (
            user_id INT PRIMARY KEY AUTO_INCREMENT,
            username VARCHAR(50) UNIQUE NOT NULL,
            password_hash VARCHAR(255) NOT NULL,
            email VARCHAR(100),
            role_id INT,
            is_active BOOLEAN DEFAULT TRUE,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (role_id) REFERENCES roles(role_id)
        )
    """)
    
    # Create menu_items table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS menu_items (
            item_id INT PRIMARY KEY AUTO_INCREMENT,
            item_name VARCHAR(100) NOT NULL,
            category VARCHAR(50),
            price DECIMAL(10, 2) NOT NULL,
            description TEXT,
            is_available BOOLEAN DEFAULT TRUE
        )
    """)
    
    # Create orders table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS orders (
            order_id INT PRIMARY KEY AUTO_INCREMENT,
            user_id INT,
            table_number INT,
            order_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            total_amount DECIMAL(10, 2),
            status VARCHAR(20) DEFAULT 'pending',
            FOREIGN KEY (user_id) REFERENCES users(user_id)
        )
    """)
    
    # Create order_items table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS order_items (
            order_item_id INT PRIMARY KEY AUTO_INCREMENT,
            order_id INT,
            item_id INT,
            quantity INT NOT NULL,
            unit_price DECIMAL(10, 2),
            subtotal DECIMAL(10, 2),
            FOREIGN KEY (order_id) REFERENCES orders(order_id),
            FOREIGN KEY (item_id) REFERENCES menu_items(item_id)
        )
    """)
    
    # Insert roles
    cursor.execute("DELETE FROM roles")
    cursor.execute("INSERT INTO roles (role_id, role_name) VALUES (1, 'admin'), (2, 'manager'), (3, 'staff')")
    
    # Insert admin user
    password_hash = hash_password('admin123')
    cursor.execute("DELETE FROM users WHERE username = 'admin'")
    cursor.execute("""
        INSERT INTO users (username, password_hash, email, role_id, is_active)
        VALUES ('admin', %s, 'admin@restaurant.com', 1, 1)
    """, (password_hash,))
    
    # Insert sample menu items
    cursor.execute("DELETE FROM menu_items")
    menu_data = [
        (1, 'Margherita Pizza', 'Pizza', 12.99, 'Fresh mozzarella, tomatoes, basil'),
        (2, 'Pepperoni Pizza', 'Pizza', 14.99, 'Pepperoni, mozzarella, tomato sauce'),
        (3, 'Caesar Salad', 'Salads', 8.99, 'Romaine lettuce, parmesan, croutons'),
        (4, 'Grilled Chicken', 'Main Course', 15.99, 'Grilled chicken breast with vegetables'),
        (5, 'Chocolate Cake', 'Desserts', 5.99, 'Rich chocolate cake with ganache'),
    ]
    
    for item in menu_data:
        cursor.execute("""
            INSERT INTO menu_items (item_id, item_name, category, price, description)
            VALUES (%s, %s, %s, %s, %s)
        """, item)
    
    conn.commit()
    
    print("=" * 50)
    print("DATABASE SETUP SUCCESSFUL!")
    print("=" * 50)
    print("You can now login with:")
    print("   Username: admin")
    print("   Password: admin123")
    print("=" * 50)
    
    cursor.close()
    conn.close()
    
except mysql.connector.Error as e:
    print(f"MySQL Error: {e}")
    print("\nMake sure:")
    print("1. MySQL is installed and running")
    print("2. Your password is correct in MYSQL_PASSWORD")
    
except Exception as e:
    print(f"Error: {e}")

input("\nPress Enter to exit...")