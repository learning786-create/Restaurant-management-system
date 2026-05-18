from flask import Flask, render_template, request, jsonify, session, redirect, url_for
import mysql.connector
import hashlib
from datetime import datetime
import json

app = Flask(__name__)
app.secret_key = 'restaurant_secret_key_2024'

# ==================== DATABASE CONFIGURATION ====================
# UPDATE THIS WITH YOUR MYSQL PASSWORD!
DB_CONFIG = {
    'host': 'localhost',
    'database': 'restaurant_db',
    'user': 'root',
    'password': 'sajalasiya@9417'  # ← PUT YOUR MYSQL PASSWORD HERE
}

def get_db():
    """Get database connection"""
    return mysql.connector.connect(**DB_CONFIG)

def hash_password(password):
    """Hash password using SHA256"""
    return hashlib.sha256(password.encode()).hexdigest()

# ==================== LOGIN ROUTES ====================

@app.route('/')
def index():
    if 'user_id' in session:
        return redirect(url_for('dashboard'))
    return redirect(url_for('login'))

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        
        conn = get_db()
        cursor = conn.cursor(dictionary=True)
        
        password_hash = hash_password(password)
        cursor.execute("""
            SELECT u.user_id, u.username, u.role_id, r.role_name, u.is_active
            FROM users u
            JOIN roles r ON u.role_id = r.role_id
            WHERE u.username = %s AND u.password_hash = %s AND u.is_active = 1
        """, (username, password_hash))
        
        user = cursor.fetchone()
        cursor.close()
        conn.close()
        
        if user:
            session['user_id'] = user['user_id']
            session['username'] = user['username']
            session['role_id'] = user['role_id']
            session['role_name'] = user['role_name']
            return jsonify({'success': True, 'redirect': '/dashboard'})
        else:
            return jsonify({'success': False, 'message': 'Invalid credentials'})
    
    return render_template('login.html')

@app.route('/dashboard')
def dashboard():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    
    conn = get_db()
    cursor = conn.cursor(dictionary=True)
    
    # Get stats
    cursor.execute("SELECT COUNT(*) as total FROM menu_items WHERE is_available = 1")
    menu_count = cursor.fetchone()
    
    cursor.execute("""
        SELECT COUNT(*) as count, COALESCE(SUM(total_amount), 0) as total
        FROM orders WHERE DATE(order_date) = CURDATE() AND status = 'completed'
    """)
    today_sales = cursor.fetchone()
    
    cursor.execute("SELECT COUNT(*) as count FROM orders WHERE status IN ('pending', 'preparing')")
    active_orders = cursor.fetchone()
    
    cursor.execute("SELECT COUNT(*) as count FROM orders WHERE status = 'completed' AND DATE(order_date) = CURDATE()")
    completed_today = cursor.fetchone()
    
    # Get recent orders
    cursor.execute("""
        SELECT o.order_id, o.table_number, o.status, o.total_amount, o.order_date,
               u.username
        FROM orders o
        LEFT JOIN users u ON o.user_id = u.user_id
        ORDER BY o.order_date DESC LIMIT 10
    """)
    recent_orders = cursor.fetchall()
    
    cursor.close()
    conn.close()
    
    return render_template('dashboard.html', 
                         username=session['username'],
                         role=session['role_name'],
                         menu_count=menu_count['total'],
                         today_sales=today_sales,
                         active_orders=active_orders['count'],
                         completed_today=completed_today['count'],
                         recent_orders=recent_orders)

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('login'))

# ==================== MENU MANAGEMENT ROUTES ====================

@app.route('/menu')
def menu_page():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    
    conn = get_db()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT * FROM menu_items ORDER BY category, item_name")
    menu_items = cursor.fetchall()
    cursor.close()
    conn.close()
    
    return render_template('menu.html', username=session['username'], 
                         role=session['role_name'], menu_items=menu_items)

@app.route('/api/menu', methods=['GET'])
def get_menu():
    conn = get_db()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT * FROM menu_items WHERE is_available = 1 ORDER BY category")
    items = cursor.fetchall()
    cursor.close()
    conn.close()
    return jsonify({'success': True, 'items': items})

@app.route('/api/menu', methods=['POST'])
def add_menu_item():
    if 'user_id' not in session:
        return jsonify({'success': False, 'message': 'Not logged in'})
    
    data = request.json
    conn = get_db()
    cursor = conn.cursor()
    
    cursor.execute("""
        INSERT INTO menu_items (item_name, category, price, description, is_available)
        VALUES (%s, %s, %s, %s, 1)
    """, (data['name'], data['category'], data['price'], data.get('description', '')))
    
    conn.commit()
    item_id = cursor.lastrowid
    cursor.close()
    conn.close()
    
    return jsonify({'success': True, 'message': 'Item added', 'item_id': item_id})

@app.route('/api/menu/<int:item_id>', methods=['PUT'])
def update_menu_item(item_id):
    if 'user_id' not in session:
        return jsonify({'success': False, 'message': 'Not logged in'})
    
    data = request.json
    conn = get_db()
    cursor = conn.cursor()
    
    cursor.execute("""
        UPDATE menu_items 
        SET item_name = %s, category = %s, price = %s, description = %s
        WHERE item_id = %s
    """, (data['name'], data['category'], data['price'], data.get('description', ''), item_id))
    
    conn.commit()
    cursor.close()
    conn.close()
    
    return jsonify({'success': True, 'message': 'Item updated'})

@app.route('/api/menu/<int:item_id>', methods=['DELETE'])
def delete_menu_item(item_id):
    if 'user_id' not in session:
        return jsonify({'success': False, 'message': 'Not logged in'})
    
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM menu_items WHERE item_id = %s", (item_id,))
    conn.commit()
    cursor.close()
    conn.close()
    
    return jsonify({'success': True, 'message': 'Item deleted'})

# ==================== ORDER MANAGEMENT ROUTES ====================

@app.route('/orders')
def orders_page():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    
    conn = get_db()
    cursor = conn.cursor(dictionary=True)
    
    cursor.execute("""
        SELECT o.*, u.username
        FROM orders o
        LEFT JOIN users u ON o.user_id = u.user_id
        ORDER BY o.order_date DESC
    """)
    orders = cursor.fetchall()
    
    cursor.close()
    conn.close()
    
    return render_template('orders.html', username=session['username'],
                         role=session['role_name'], orders=orders)

@app.route('/new-order')
def new_order_page():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    
    conn = get_db()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT * FROM menu_items WHERE is_available = 1 ORDER BY category")
    menu_items = cursor.fetchall()
    cursor.close()
    conn.close()
    
    return render_template('new_order.html', username=session['username'],
                         role=session['role_name'], menu_items=menu_items)

@app.route('/api/order/create', methods=['POST'])
def create_order():
    if 'user_id' not in session:
        return jsonify({'success': False, 'message': 'Not logged in'})
    
    data = request.json
    conn = get_db()
    cursor = conn.cursor()
    
    # Create order
    cursor.execute("""
        INSERT INTO orders (user_id, table_number, status, order_date)
        VALUES (%s, %s, 'pending', NOW())
    """, (session['user_id'], data['table_number']))
    
    order_id = cursor.lastrowid
    total = 0
    
    # Add items
    for item in data['items']:
        cursor.execute("SELECT price FROM menu_items WHERE item_id = %s", (item['item_id'],))
        price = cursor.fetchone()[0]
        subtotal = price * item['quantity']
        total += subtotal
        
        cursor.execute("""
            INSERT INTO order_items (order_id, item_id, quantity, unit_price, subtotal)
            VALUES (%s, %s, %s, %s, %s)
        """, (order_id, item['item_id'], item['quantity'], price, subtotal))
    
    # Update total
    cursor.execute("UPDATE orders SET total_amount = %s WHERE order_id = %s", (total, order_id))
    conn.commit()
    cursor.close()
    conn.close()
    
    return jsonify({'success': True, 'order_id': order_id, 'total': total})

@app.route('/api/order/complete/<int:order_id>', methods=['POST'])
def complete_order(order_id):
    if 'user_id' not in session:
        return jsonify({'success': False, 'message': 'Not logged in'})
    
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("UPDATE orders SET status = 'completed' WHERE order_id = %s", (order_id,))
    conn.commit()
    cursor.close()
    conn.close()
    
    return jsonify({'success': True, 'message': 'Order completed'})

@app.route('/api/order/cancel/<int:order_id>', methods=['POST'])
def cancel_order(order_id):
    if 'user_id' not in session:
        return jsonify({'success': False, 'message': 'Not logged in'})
    
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("UPDATE orders SET status = 'cancelled' WHERE order_id = %s", (order_id,))
    conn.commit()
    cursor.close()
    conn.close()
    
    return jsonify({'success': True, 'message': 'Order cancelled'})

# ==================== REPORT ROUTES ====================

@app.route('/reports')
def reports_page():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    
    conn = get_db()
    cursor = conn.cursor(dictionary=True)
    
    # Today's sales
    cursor.execute("""
        SELECT 
            COUNT(*) as order_count,
            COALESCE(SUM(total_amount), 0) as total_sales,
            COALESCE(AVG(total_amount), 0) as avg_order
        FROM orders
        WHERE DATE(order_date) = CURDATE() AND status = 'completed'
    """)
    today = cursor.fetchone()
    
    # Weekly sales - FIXED
    cursor.execute("""
        SELECT 
            DATE(order_date) as date,
            COUNT(*) as orders,
            COALESCE(SUM(total_amount), 0) as sales
        FROM orders
        WHERE order_date >= DATE_SUB(CURDATE(), INTERVAL 7 DAY) AND status = 'completed'
        GROUP BY DATE(order_date)
        ORDER BY date
    """)
    weekly = cursor.fetchall()
    
    # Add day names to weekly results
    for day in weekly:
        if day['date']:
            day['day'] = day['date'].strftime('%A')
    
    # Popular items - FIXED
    cursor.execute("""
        SELECT 
            m.item_name,
            m.category,
            COALESCE(SUM(oi.quantity), 0) as total_sold,
            COALESCE(SUM(oi.subtotal), 0) as revenue
        FROM menu_items m
        LEFT JOIN order_items oi ON m.item_id = oi.item_id
        LEFT JOIN orders o ON oi.order_id = o.order_id AND o.status = 'completed'
        GROUP BY m.item_id, m.item_name, m.category
        ORDER BY total_sold DESC
        LIMIT 10
    """)
    popular = cursor.fetchall()
    
    # Category sales - FIXED
    cursor.execute("""
        SELECT 
            m.category,
            COUNT(DISTINCT oi.order_id) as order_count,
            COALESCE(SUM(oi.quantity), 0) as items_sold,
            COALESCE(SUM(oi.subtotal), 0) as revenue
        FROM menu_items m
        LEFT JOIN order_items oi ON m.item_id = oi.item_id
        LEFT JOIN orders o ON oi.order_id = o.order_id AND o.status = 'completed'
        GROUP BY m.category
        ORDER BY revenue DESC
    """)
    categories = cursor.fetchall()
    
    cursor.close()
    conn.close()
    
    return render_template('reports.html', username=session['username'],
                         role=session['role_name'], today=today, weekly=weekly,
                         popular=popular, categories=categories)
# ==================== USER MANAGEMENT ROUTES (Admin Only) ====================

@app.route('/users')
def users_page():
    if 'user_id' not in session or session.get('role_name') != 'admin':
        return redirect(url_for('dashboard'))
    
    conn = get_db()
    cursor = conn.cursor(dictionary=True)
    
    cursor.execute("""
        SELECT u.user_id, u.username, u.email, r.role_name, u.is_active, u.created_at
        FROM users u
        JOIN roles r ON u.role_id = r.role_id
        ORDER BY u.user_id
    """)
    users = cursor.fetchall()
    
    cursor.execute("SELECT * FROM roles")
    roles = cursor.fetchall()
    
    cursor.close()
    conn.close()
    
    return render_template('users.html', username=session['username'],
                         role=session['role_name'], users=users, roles=roles)

@app.route('/api/user/create', methods=['POST'])
def create_user():
    if 'user_id' not in session or session.get('role_name') != 'admin':
        return jsonify({'success': False, 'message': 'Admin access required'})
    
    data = request.json
    conn = get_db()
    cursor = conn.cursor()
    
    password_hash = hash_password(data['password'])
    
    try:
        cursor.execute("""
            INSERT INTO users (username, password_hash, email, role_id, is_active)
            VALUES (%s, %s, %s, %s, 1)
        """, (data['username'], password_hash, data.get('email', ''), data['role_id']))
        conn.commit()
        cursor.close()
        conn.close()
        return jsonify({'success': True, 'message': 'User created'})
    except:
        return jsonify({'success': False, 'message': 'Username already exists'})

@app.route('/api/user/<int:user_id>/toggle', methods=['POST'])
def toggle_user_status(user_id):
    if 'user_id' not in session or session.get('role_name') != 'admin':
        return jsonify({'success': False, 'message': 'Admin access required'})
    
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("UPDATE users SET is_active = NOT is_active WHERE user_id = %s", (user_id,))
    conn.commit()
    cursor.close()
    conn.close()
    
    return jsonify({'success': True, 'message': 'User status updated'})

# ==================== RUN THE APP ====================

if __name__ == '__main__':
    print("=" * 50)
    print("🍽️ RESTAURANT MANAGEMENT SYSTEM - FULL VERSION")
    print("=" * 50)
    print("Server running at: http://127.0.0.1:5000")
    print("Login: admin / admin123")
    print("=" * 50)
    app.run(debug=True, host='127.0.0.1', port=5000)