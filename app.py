from flask import Flask, jsonify, render_template, request, session, redirect, url_for
from flask_socketio import SocketIO, emit
import sqlite3
from datetime import datetime, timedelta
import random
import time
from threading import Thread, Event

app = Flask(__name__)
app.secret_key = 'your_secret_key_here'
socketio = SocketIO(app)

thread = None
thread_lock = None

def init_db():
    conn = sqlite3.connect('customer_service.db')
    c = conn.cursor()
    
    c.execute('''CREATE TABLE IF NOT EXISTS customers
                 (id TEXT PRIMARY KEY, name TEXT, email TEXT, phone TEXT, 
                 plan TEXT, status TEXT, join_date TEXT)''')
    
    c.execute('''CREATE TABLE IF NOT EXISTS tickets
                 (id TEXT PRIMARY KEY, customer_id TEXT, title TEXT, 
                 description TEXT, status TEXT, priority TEXT, 
                 created_at TEXT, updated_at TEXT, assigned_to TEXT)''')
    
    c.execute('''CREATE TABLE IF NOT EXISTS messages
                 (id INTEGER PRIMARY KEY AUTOINCREMENT, ticket_id TEXT, 
                 sender TEXT, message TEXT, sent_at TEXT)''')
    
    c.execute('''CREATE TABLE IF NOT EXISTS agents
                 (id TEXT PRIMARY KEY, name TEXT, email TEXT, 
                 role TEXT, active INTEGER, password TEXT)''')
    
    c.execute('''CREATE TABLE IF NOT EXISTS notes
                 (id INTEGER PRIMARY KEY AUTOINCREMENT, ticket_id TEXT,
                 agent_id TEXT, note TEXT, created_at TEXT)''')
    
    if not c.execute("SELECT COUNT(*) FROM customers").fetchone()[0]:
        sample_customers = [
            ('C1001', 'Maria Rodriguez', 'maria@email.com', '555-0101', 'Premium 100Mbps', 'active', '2023-01-15'),
            ('C1002', 'Robert Johnson', 'robert@email.com', '555-0102', 'Standard 50Mbps', 'pending', '2023-02-20'),
            ('C1003', 'Sarah Williams', 'sarah@email.com', '555-0103', 'Basic 20Mbps', 'active', '2023-03-10'),
            ('C1004', 'David Brown', 'david@email.com', '555-0104', 'Premium 100Mbps', 'suspended', '2023-01-05')
        ]
        c.executemany("INSERT INTO customers VALUES (?, ?, ?, ?, ?, ?, ?)", sample_customers)
    
    if not c.execute("SELECT COUNT(*) FROM tickets").fetchone()[0]:
        sample_tickets = [
            ('TKT-2023-001', 'C1001', 'Internet connection down', 'No internet since morning', 'open', 'high', 
             (datetime.now() - timedelta(hours=2)).isoformat(), (datetime.now() - timedelta(hours=2)).isoformat(), 'A1002'),
            ('TKT-2023-002', 'C1002', 'Billing inquiry', 'Unexpected charges on bill', 'pending', 'medium', 
             (datetime.now() - timedelta(days=1)).isoformat(), (datetime.now() - timedelta(hours=3)).isoformat(), 'A1001'),
            ('TKT-2023-003', 'C1003', 'Slow internet speed', 'Speed drops during evenings', 'resolved', 'low', 
             (datetime.now() - timedelta(days=3)).isoformat(), (datetime.now() - timedelta(days=1)).isoformat(), 'A1003'),
            ('TKT-2023-004', 'C1004', 'Router configuration', 'Need help setting up new router', 'closed', 'low', 
             (datetime.now() - timedelta(weeks=1)).isoformat(), (datetime.now() - timedelta(days=5)).isoformat(), 'A1002')
        ]
        c.executemany("INSERT INTO tickets VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)", sample_tickets)
    
    if not c.execute("SELECT COUNT(*) FROM messages").fetchone()[0]:
        sample_messages = [
            ('TKT-2023-001', 'customer', 'Hello, I\'m having issues with my internet connection. It\'s been down for about an hour now. I\'ve already tried restarting the router but it didn\'t help.', 
             (datetime.now() - timedelta(hours=2)).isoformat()),
            ('TKT-2023-001', 'agent', 'Hello Maria, I\'m sorry to hear about your connection issues. I\'ve checked our system and there appears to be an outage in your area. Our technicians are already working on it.', 
             (datetime.now() - timedelta(hours=1)).isoformat()),
            ('TKT-2023-001', 'customer', 'Thank you for the update. Do you have an estimated time for when the service will be restored?', 
             (datetime.now() - timedelta(minutes=45)).isoformat()),
            ('TKT-2023-002', 'customer', 'I noticed some unexpected charges on my last bill. Can you explain what these are for?', 
             (datetime.now() - timedelta(days=1)).isoformat()),
            ('TKT-2023-002', 'agent', 'I\'ve reviewed your bill and the additional charges are for premium channels added last month. Would you like me to remove them?', 
             (datetime.now() - timedelta(hours=12)).isoformat())
        ]
        c.executemany("INSERT INTO messages (ticket_id, sender, message, sent_at) VALUES (?, ?, ?, ?)", sample_messages)
    
    if not c.execute("SELECT COUNT(*) FROM agents").fetchone()[0]:
        sample_agents = [
            ('A1001', 'John Doe', 'john@isp.com', 'supervisor', 1, 'password123'),
            ('A1002', 'Jane Smith', 'jane@isp.com', 'agent', 1, 'password123'),
            ('A1003', 'Mike Johnson', 'mike@isp.com', 'agent', 1, 'password123')
        ]
        c.executemany("INSERT INTO agents VALUES (?, ?, ?, ?, ?, ?)", sample_agents)
    
    if not c.execute("SELECT COUNT(*) FROM notes").fetchone()[0]:
        sample_notes = [
            ('TKT-2023-001', 'A1001', 'Customer is VIP, prioritize this ticket', (datetime.now() - timedelta(hours=1)).isoformat()),
            ('TKT-2023-002', 'A1002', 'Customer needs callback after billing adjustment', (datetime.now() - timedelta(hours=12)).isoformat())
        ]
        c.executemany("INSERT INTO notes (ticket_id, agent_id, note, created_at) VALUES (?, ?, ?, ?)", sample_notes)
    
    conn.commit()
    conn.close()

init_db()

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form['email']
        password = request.form['password']
        
        conn = sqlite3.connect('customer_service.db')
        c = conn.cursor()
        c.execute("SELECT * FROM agents WHERE email = ? AND password = ?", (email, password))
        agent = c.fetchone()
        conn.close()
        
        if agent:
            session['agent_id'] = agent[0]
            session['agent_name'] = agent[1]
            session['agent_email'] = agent[2]
            session['agent_role'] = agent[3]
            return redirect(url_for('dashboard'))
        else:
            return render_template('login.html', error='Invalid credentials')
    
    return render_template('login.html')

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('login'))

@app.route('/')
def index():
    if 'agent_id' not in session:
        return redirect(url_for('login'))
    return redirect(url_for('dashboard'))

@app.route('/dashboard')
def dashboard():
    if 'agent_id' not in session:
        return redirect(url_for('login'))
    return render_template('dashboard.html')

@app.route('/api/tickets', methods=['GET'])
def get_tickets():
    status = request.args.get('status', 'all')
    search = request.args.get('search', '')
    
    conn = sqlite3.connect('customer_service.db')
    c = conn.cursor()
    
    if status == 'all':
        if search:
            c.execute("SELECT * FROM tickets WHERE title LIKE ? OR description LIKE ? ORDER BY created_at DESC", 
                     (f'%{search}%', f'%{search}%'))
        else:
            c.execute("SELECT * FROM tickets ORDER BY created_at DESC")
    else:
        if search:
            c.execute("SELECT * FROM tickets WHERE status = ? AND (title LIKE ? OR description LIKE ?) ORDER BY created_at DESC", 
                     (status, f'%{search}%', f'%{search}%'))
        else:
            c.execute("SELECT * FROM tickets WHERE status = ? ORDER BY created_at DESC", (status,))
    
    tickets = []
    for row in c.fetchall():
        ticket = {
            'id': row[0],
            'customer_id': row[1],
            'title': row[2],
            'description': row[3],
            'status': row[4],
            'priority': row[5],
            'created_at': row[6],
            'updated_at': row[7],
            'assigned_to': row[8]
        }
        tickets.append(ticket)
    
    conn.close()
    return jsonify(tickets)

@app.route('/api/tickets/<ticket_id>', methods=['GET'])
def get_ticket(ticket_id):
    conn = sqlite3.connect('customer_service.db')
    c = conn.cursor()
    
    c.execute("SELECT * FROM tickets WHERE id = ?", (ticket_id,))
    ticket_row = c.fetchone()
    
    if not ticket_row:
        conn.close()
        return jsonify({'error': 'Ticket not found'}), 404
    
    c.execute("SELECT * FROM customers WHERE id = ?", (ticket_row[1],))
    customer_row = c.fetchone()
    
    c.execute("SELECT * FROM messages WHERE ticket_id = ? ORDER BY sent_at", (ticket_id,))
    messages = []
    for msg_row in c.fetchall():
        message = {
            'sender': msg_row[2],
            'message': msg_row[3],
            'sent_at': msg_row[4]
        }
        messages.append(message)
    
    c.execute("SELECT * FROM notes WHERE ticket_id = ? ORDER BY created_at DESC", (ticket_id,))
    notes = []
    for note_row in c.fetchall():
        note = {
            'id': note_row[0],
            'agent_id': note_row[2],
            'note': note_row[3],
            'created_at': note_row[4]
        }
        notes.append(note)
    
    conn.close()
    
    ticket = {
        'id': ticket_row[0],
        'customer': {
            'id': customer_row[0],
            'name': customer_row[1],
            'email': customer_row[2],
            'phone': customer_row[3],
            'plan': customer_row[4],
            'status': customer_row[5]
        },
        'title': ticket_row[2],
        'description': ticket_row[3],
        'status': ticket_row[4],
        'priority': ticket_row[5],
        'created_at': ticket_row[6],
        'updated_at': ticket_row[7],
        'assigned_to': ticket_row[8],
        'messages': messages,
        'notes': notes,
        'ai_suggestion': generate_ai_suggestion(ticket_row, customer_row)
    }
    
    return jsonify(ticket)

def generate_ai_suggestion(ticket, customer):
    issues = {
        'internet connection down': 'Network outage detected in the area. Check network status dashboard.',
        'billing inquiry': 'Customer has history of billing questions. Verify last 3 bills for discrepancies.',
        'slow internet speed': 'Common during peak hours. Suggest speed test and router reboot.',
        'router configuration': 'Standard configuration guide available in knowledge base.'
    }
    
    for keyword, suggestion in issues.items():
        if keyword in ticket[2].lower():
            return {
                'title': 'AI Suggestion',
                'content': suggestion,
                'confidence': f"{random.randint(70, 95)}%"
            }
    
    return {
        'title': 'AI Suggestion',
        'content': 'No specific pattern detected. Review customer history for clues.',
        'confidence': "65%"
    }

@app.route('/api/tickets/<ticket_id>/message', methods=['POST'])
def add_message(ticket_id):
    data = request.json
    if not data or 'message' not in data or 'sender' not in data:
        return jsonify({'error': 'Missing message or sender'}), 400
    
    conn = sqlite3.connect('customer_service.db')
    c = conn.cursor()
    
    sent_at = datetime.now().isoformat()
    c.execute("INSERT INTO messages (ticket_id, sender, message, sent_at) VALUES (?, ?, ?, ?)",
              (ticket_id, data['sender'], data['message'], sent_at))
    
    c.execute("UPDATE tickets SET updated_at = ? WHERE id = ?", 
              (sent_at, ticket_id))
    
    conn.commit()
    conn.close()
    
    socketio.emit('new_message', {
        'ticket_id': ticket_id,
        'sender': data['sender'],
        'message': data['message'],
        'sent_at': sent_at
    })
    
    return jsonify({'success': True})

@app.route('/api/tickets/<ticket_id>/note', methods=['POST'])
def add_note(ticket_id):
    if 'agent_id' not in session:
        return jsonify({'error': 'Unauthorized'}), 401
    
    data = request.json
    if not data or 'note' not in data:
        return jsonify({'error': 'Missing note content'}), 400
    
    conn = sqlite3.connect('customer_service.db')
    c = conn.cursor()
    
    created_at = datetime.now().isoformat()
    c.execute("INSERT INTO notes (ticket_id, agent_id, note, created_at) VALUES (?, ?, ?, ?)",
              (ticket_id, session['agent_id'], data['note'], created_at))
    
    conn.commit()
    conn.close()
    
    socketio.emit('new_note', {
        'ticket_id': ticket_id,
        'agent_id': session['agent_id'],
        'agent_name': session['agent_name'],
        'note': data['note'],
        'created_at': created_at
    })
    
    return jsonify({'success': True})

@app.route('/api/tickets/<ticket_id>/assign', methods=['PUT'])
def assign_ticket(ticket_id):
    if 'agent_id' not in session:
        return jsonify({'error': 'Unauthorized'}), 401
    
    data = request.json
    if not data or 'agent_id' not in data:
        return jsonify({'error': 'Missing agent ID'}), 400
    
    conn = sqlite3.connect('customer_service.db')
    c = conn.cursor()
    
    c.execute("UPDATE tickets SET assigned_to = ?, updated_at = ? WHERE id = ?",
              (data['agent_id'], datetime.now().isoformat(), ticket_id))
    
    conn.commit()
    conn.close()
    
    socketio.emit('ticket_assigned', {
        'ticket_id': ticket_id,
        'assigned_to': data['agent_id']
    })
    
    return jsonify({'success': True})

@app.route('/api/tickets/<ticket_id>/status', methods=['PUT'])
def update_ticket_status(ticket_id):
    data = request.json
    if not data or 'status' not in data:
        return jsonify({'error': 'Missing status'}), 400
    
    conn = sqlite3.connect('customer_service.db')
    c = conn.cursor()
    
    updated_at = datetime.now().isoformat()
    c.execute("UPDATE tickets SET status = ?, updated_at = ? WHERE id = ?",
              (data['status'], updated_at, ticket_id))
    
    conn.commit()
    conn.close()
    
    socketio.emit('ticket_status_changed', {
        'ticket_id': ticket_id,
        'status': data['status'],
        'updated_at': updated_at
    })
    
    return jsonify({'success': True})

@app.route('/api/customers', methods=['GET'])
def get_customers():
    search = request.args.get('search', '')
    
    conn = sqlite3.connect('customer_service.db')
    c = conn.cursor()
    
    if search:
        c.execute("SELECT * FROM customers WHERE name LIKE ? OR email LIKE ? OR phone LIKE ? ORDER BY name", 
                 (f'%{search}%', f'%{search}%', f'%{search}%'))
    else:
        c.execute("SELECT * FROM customers ORDER BY name")
    
    customers = []
    for row in c.fetchall():
        customer = {
            'id': row[0],
            'name': row[1],
            'email': row[2],
            'phone': row[3],
            'plan': row[4],
            'status': row[5],
            'join_date': row[6]
        }
        customers.append(customer)
    
    conn.close()
    return jsonify(customers)

@app.route('/api/customers/<customer_id>', methods=['GET'])
def get_customer(customer_id):
    conn = sqlite3.connect('customer_service.db')
    c = conn.cursor()
    
    c.execute("SELECT * FROM customers WHERE id = ?", (customer_id,))
    customer_row = c.fetchone()
    
    if not customer_row:
        conn.close()
        return jsonify({'error': 'Customer not found'}), 404
    
    c.execute("SELECT * FROM tickets WHERE customer_id = ? ORDER BY created_at DESC", (customer_id,))
    tickets = []
    for row in c.fetchall():
        ticket = {
            'id': row[0],
            'title': row[2],
            'status': row[4],
            'created_at': row[6]
        }
        tickets.append(ticket)
    
    conn.close()
    
    customer = {
        'id': customer_row[0],
        'name': customer_row[1],
        'email': customer_row[2],
        'phone': customer_row[3],
        'plan': customer_row[4],
        'status': customer_row[5],
        'join_date': customer_row[6],
        'tickets': tickets,
        'erp_data': get_erp_data(customer_row[0]),
        'crm_data': get_crm_data(customer_row[0])
    }
    
    return jsonify(customer)

@app.route('/api/customers', methods=['POST'])
def create_customer():
    if 'agent_id' not in session:
        return jsonify({'error': 'Unauthorized'}), 401
    
    data = request.json
    if not data or not all(key in data for key in ['name', 'email', 'phone', 'plan', 'status']):
        return jsonify({'error': 'Missing required fields'}), 400
    
    customer_id = f"C{random.randint(1000, 9999)}"
    join_date = datetime.now().isoformat()
    
    conn = sqlite3.connect('customer_service.db')
    c = conn.cursor()
    
    try:
        c.execute("INSERT INTO customers (id, name, email, phone, plan, status, join_date) VALUES (?, ?, ?, ?, ?, ?, ?)",
                  (customer_id, data['name'], data['email'], data['phone'], data['plan'], data['status'], join_date))
        conn.commit()
    except sqlite3.IntegrityError:
        conn.close()
        return jsonify({'error': 'Customer with this email already exists'}), 400
    
    conn.close()
    return jsonify({'success': True, 'customer_id': customer_id})

@app.route('/api/customers/<customer_id>', methods=['PUT'])
def update_customer(customer_id):
    if 'agent_id' not in session:
        return jsonify({'error': 'Unauthorized'}), 401
    
    data = request.json
    if not data:
        return jsonify({'error': 'No data provided'}), 400
    
    conn = sqlite3.connect('customer_service.db')
    c = conn.cursor()
    
    c.execute("SELECT * FROM customers WHERE id = ?", (customer_id,))
    if not c.fetchone():
        conn.close()
        return jsonify({'error': 'Customer not found'}), 404
    
    update_fields = []
    update_values = []
    for field in ['name', 'email', 'phone', 'plan', 'status']:
        if field in data:
            update_fields.append(f"{field} = ?")
            update_values.append(data[field])
    
    if not update_fields:
        conn.close()
        return jsonify({'error': 'No valid fields to update'}), 400
    
    update_values.append(customer_id)
    update_query = f"UPDATE customers SET {', '.join(update_fields)} WHERE id = ?"
    
    c.execute(update_query, update_values)
    conn.commit()
    conn.close()
    
    return jsonify({'success': True})

@app.route('/api/profile', methods=['PUT'])
def update_profile():
    if 'agent_id' not in session:
        return jsonify({'error': 'Unauthorized'}), 401
    
    data = request.json
    if not data or not all(key in data for key in ['name', 'email']):
        return jsonify({'error': 'Missing required fields'}), 400
    
    conn = sqlite3.connect('customer_service.db')
    c = conn.cursor()
    
    update_values = [data['name'], data['email']]
    update_query = "UPDATE agents SET name = ?, email = ?"
    
    if 'password' in data and data['password']:
        update_query += ", password = ?"
        update_values.append(data['password'])
    
    update_query += " WHERE id = ?"
    update_values.append(session['agent_id'])
    
    c.execute(update_query, update_values)
    conn.commit()
    
    c.execute("SELECT * FROM agents WHERE id = ?", (session['agent_id'],))
    agent = c.fetchone()
    conn.close()
    
    session['agent_name'] = agent[1]
    session['agent_email'] = agent[2]
    
    return jsonify({'success': True})

def get_erp_data(customer_id):
    return {
        'account_balance': random.randint(-100, 500),
        'last_payment_date': (datetime.now() - timedelta(days=random.randint(0, 30))).strftime('%Y-%m-%d'),
        'payment_method': ['Credit Card', 'Bank Transfer', 'Cash'][random.randint(0, 2)],
        'service_history': [
            {'date': (datetime.now() - timedelta(days=random.randint(30, 365))).strftime('%Y-%m-%d'), 'service': 'Installation'},
            {'date': (datetime.now() - timedelta(days=random.randint(30, 365))).strftime('%Y-%m-%d'), 'service': 'Router Replacement'}
        ]
    }

def get_crm_data(customer_id):
    return {
        'customer_segment': ['Residential', 'Business'][random.randint(0, 1)],
        'satisfaction_score': random.randint(1, 5),
        'last_interaction': (datetime.now() - timedelta(days=random.randint(0, 60))).strftime('%Y-%m-%d'),
        'interaction_history': [
            {'date': (datetime.now() - timedelta(days=random.randint(30, 365))).strftime('%Y-%m-%d'), 'type': 'Support Call'},
            {'date': (datetime.now() - timedelta(days=random.randint(30, 365))).strftime('%Y-%m-%d'), 'type': 'Service Upgrade'}
        ]
    }

@app.route('/api/dashboard', methods=['GET'])
def get_dashboard():
    conn = sqlite3.connect('customer_service.db')
    c = conn.cursor()
    
    c.execute("SELECT COUNT(*) FROM tickets WHERE status = 'open'")
    open_tickets = c.fetchone()[0]
    
    c.execute("SELECT COUNT(*) FROM tickets WHERE status = 'pending'")
    pending_tickets = c.fetchone()[0]
    
    c.execute("SELECT COUNT(*) FROM tickets WHERE status = 'resolved' AND created_at >= ?",
              ((datetime.now() - timedelta(days=1)).isoformat(),))
    resolved_tickets = c.fetchone()[0]
    
    sla_compliance = random.randint(85, 98)
    
    c.execute("SELECT * FROM tickets ORDER BY created_at DESC LIMIT 5")
    recent_tickets = []
    for row in c.fetchall():
        ticket = {
            'id': row[0],
            'title': row[2],
            'status': row[4],
            'created_at': row[6]
        }
        recent_tickets.append(ticket)
    
    conn.close()
    
    return jsonify({
        'open_tickets': open_tickets,
        'pending_tickets': pending_tickets,
        'resolved_tickets': resolved_tickets,
        'sla_compliance': sla_compliance,
        'recent_tickets': recent_tickets
    })

@app.route('/api/knowledge', methods=['GET'])
def get_knowledge():
    search = request.args.get('search', '')
    
    articles = [
        {
            'title': 'Internet Connection Issues',
            'content': 'Troubleshooting steps for when customers report no internet connection.',
            'tags': ['internet', 'connection', 'troubleshooting']
        },
        {
            'title': 'Slow Internet Speed',
            'content': 'How to diagnose and resolve slow internet speed complaints.',
            'tags': ['speed', 'performance', 'troubleshooting']
        },
        {
            'title': 'Billing Questions',
            'content': 'Common billing questions and how to explain charges to customers.',
            'tags': ['billing', 'payment', 'charges']
        },
        {
            'title': 'Router Configuration',
            'content': 'Step-by-step guide for common router configuration issues.',
            'tags': ['router', 'setup', 'configuration']
        }
    ]
    
    if search:
        articles = [article for article in articles 
                   if search.lower() in article['title'].lower() 
                   or search.lower() in article['content'].lower()
                   or any(search.lower() in tag.lower() for tag in article['tags'])]
    
    return jsonify(articles)

@app.route('/api/agents', methods=['GET'])
def get_agents():
    conn = sqlite3.connect('customer_service.db')
    c = conn.cursor()
    
    c.execute("SELECT id, name, email, role FROM agents WHERE active = 1")
    agents = []
    for row in c.fetchall():
        agent = {
            'id': row[0],
            'name': row[1],
            'email': row[2],
            'role': row[3]
        }
        agents.append(agent)
    
    conn.close()
    return jsonify(agents)

@socketio.on('connect')
def handle_connect():
    print('Client connected')

@socketio.on('disconnect')
def handle_disconnect():
    print('Client disconnected')

if __name__ == '__main__':
    socketio.run(app, debug=True)