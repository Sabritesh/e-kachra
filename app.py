# app.py
import os
from flask import Flask, render_template, request, redirect, url_for, session, flash
import mysql.connector
from mysql.connector import Error
from dotenv import load_dotenv
import firebase_admin
import firebase_admin.auth 
from firebase_admin import credentials
#auth = firebase_admin.auth
import os
from werkzeug.utils import secure_filename
from flask import send_from_directory
import bcrypt
import random
import string
load_dotenv()

app = Flask(__name__)
app.secret_key = os.getenv('SECRET_KEY', 'dev-secret-key-change-in-prod')  # REQUIRED for session

# ---------- Firebase ----------
cred = credentials.Certificate('firebase-adminsdk.json')
firebase_admin.initialize_app(cred)

# ---------- MySQL ----------
db_config = {
    'host': os.getenv('DB_HOST', 'localhost'),
    'user': os.getenv('DB_USER', 'root'),
    'password': os.getenv('DB_PASS', ''),
    'database': os.getenv('DB_NAME', 'ekachra')
}

def get_db():
    try:
        conn = mysql.connector.connect(
            host=os.getenv('DB_HOST', '127.0.0.1'),
            port=int(os.getenv('DB_PORT', 3306)),
            user=os.getenv('DB_USER', 'root'),
            password=os.getenv('DB_PASS', ''),  # ← BLANK
            database=os.getenv('DB_NAME', 'ekachra'),
        )
        print("DB Connected Successfully!")
        return conn
    except Error as e:
        print("DB Error:", e)
        return None
# ---------- Routes ----------
@app.route('/')
def index():
    user_points=0
    pickups = []
    if 'email' in session:
        conn = get_db()
        if conn:
            cur = conn.cursor(dictionary=True)
            cur.execute("SELECT * FROM pickups WHERE user_email = %s ORDER BY created_at DESC", (session['email'],))
            pickups = cur.fetchall()
            cur.execute("SELECT points FROM users WHERE email = %s", (session['email'],))
            row = cur.fetchone()
            user_points = row['points'] if row else 0
            cur.close()
            conn.close()
    return render_template('index.html', pickups=pickups,user_points=user_points)

@app.route('/login')
def login():
    return render_template('login.html')
@app.route('/auth')
def auth_route():
    id_token = request.args.get('token')
    if not id_token:
        flash("No token provided.")
        return redirect(url_for('login'))
    
    try:
        # Directly call verify_id_token from firebase_admin.auth
        decoded = firebase_admin.auth.verify_id_token(id_token)
        session['email'] = decoded['email']
        session['uid'] = decoded['uid']
        return redirect(url_for('pickup_form'))
    except Exception as e:
        flash(f'Login failed: {str(e)}')
        print("Firebase Error:", e)
        return redirect(url_for('login'))
@app.route('/pickup', methods=['GET', 'POST'])
def pickup_form():
    if 'email' not in session:
        return redirect(url_for('login'))

    if request.method == 'POST':
        name = request.form['name'].strip()
        phone = request.form['phone'].strip()
        address = request.form['address'].strip()
        item_type = request.form['item_type']
        quantity = request.form.get('quantity', '').strip()
        notes = request.form.get('notes', '').strip()
        
        if not all([name, phone, address, item_type]):
            flash('Fill all required fields!')
            return redirect(url_for('pickup_form'))

        user_email = session['email']
        
        conn = get_db()
        if conn:
            cur = conn.cursor()
            try:
                # AUTO-CREATE/UPDATE USER (Fixes FK error)
                cur.execute("""
                    INSERT INTO users (email, name, phone, points)
                    VALUES (%s, %s, %s, 0)
                    ON DUPLICATE KEY UPDATE
                        name = VALUES(name),
                        phone = VALUES(phone)
                """, (user_email, name, phone))
                
                # BOOK PICKUP
                cur.execute("""
                    INSERT INTO pickups 
                    (user_email, name, phone, address, item_type, quantity, notes, status, created_at)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, 'pending', NOW())
                """, (user_email, name, phone, address, item_type, quantity, notes))
                
                conn.commit()
                
                # +5 POINTS
                update_points(user_email, 5)
                flash('Pickup booked successfully! +5 points earned! 🎉')
                
            except Exception as e:
                conn.rollback()
                flash(f'Error: {str(e)}')
                print(e)  # Debug in console
            finally:
                cur.close()
                conn.close()
            
            return redirect(url_for('success'))
    
    return render_template('pickup_form.html')
@app.route('/success')
def success():
    return render_template('success.html')

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('index'))
@app.route('/history')
def history():
    pickups = []
    if 'email' in session:
        conn = get_db()
        if conn:
            cur = conn.cursor(dictionary=True)
            cur.execute("SELECT * FROM pickups WHERE user_email = %s ORDER BY created_at DESC", (session['email'],))
            pickups = cur.fetchall()
            cur.execute("SELECT points FROM users WHERE email = %s", (session['email'],))
            row = cur.fetchone()
            user_points = row['points'] if row else 0
            cur.close()
            conn.close()
    return render_template('history.html', pickups=pickups,user_points=user_points)

# ---------- ADMIN ----------
ADMIN_EMAIL = 'sabritesh2@gmail.com'  # CHANGE TO YOUR EMAIL
@app.route('/admin')
def admin():
    if 'email' not in session or session['email'] != ADMIN_EMAIL:
        return redirect(url_for('index'))
    
    conn = get_db()
    pickups = []
    users = []
    pickers = []
    if conn:
        cur = conn.cursor(dictionary=True)
        cur.execute("""
            SELECT p.*, pk.name as picker_name 
            FROM pickups p 
            LEFT JOIN pickers pk ON p.assigned_to = pk.id 
            ORDER BY p.created_at DESC
        """)
        pickups = cur.fetchall()
        
        cur.execute("SELECT * FROM users ORDER BY created_at DESC")
        users = cur.fetchall()
        
        cur.execute("""
            SELECT p.*, 
                   (SELECT COUNT(*) FROM pickups WHERE assigned_to = p.id) as assigned_count 
            FROM pickers p 
            ORDER BY p.created_at DESC
        """)
        pickers = cur.fetchall()
        cur.execute("SELECT cr.*, p.item_type FROM cancel_requests cr JOIN pickups p ON cr.pickup_id = p.id WHERE cr.status = 'pending' ORDER BY cr.requested_at DESC")
        cancel_requests = cur.fetchall()
        cur.close()
        conn.close()
    
    return render_template('admin.html', pickups=pickups, users=users, pickers=pickers,cancel_requests=cancel_requests)
# Pickers & Assignments
@app.route('/admin/pickers')
def admin_pickers():
    if 'email' not in session or session['email'] != ADMIN_EMAIL:
        return redirect(url_for('index'))
    conn = get_db()
    pickers = []
    if conn:
        cur = conn.cursor(dictionary=True)
        cur.execute("SELECT *, (SELECT COUNT(*) FROM pickups WHERE assigned_to = p.id) as assigned_count FROM pickers p ORDER BY created_at DESC")
        pickers = cur.fetchall()
        cur.close()
        conn.close()
    return render_template(ADMIN_PICKERS_TEMPLATE, pickers=pickers)  # Use string for simplicity

# Add picker
import string
import random

@app.route('/admin/add_picker', methods=['POST'])
def add_picker():
    if 'email' not in session or session['email'] != ADMIN_EMAIL:
        return 'Unauthorized', 403
    
    name = request.form['name'].strip().title()
    phone = request.form['phone'].strip()
    salary = float(request.form.get('salary', 0))
    
    # Secure Password = phone
    password_hash = bcrypt.hashpw(phone.encode('utf-8'), bcrypt.gensalt())
    
    # Unguessable ID: 12 random chars
    def generate_id():
        chars = string.ascii_uppercase + string.digits
        return ''.join(random.choice(chars) for _ in range(12))
    
    conn = get_db()
    picker_id = None
    if conn:
        cur = conn.cursor()
        while True:
            picker_id = generate_id()
            cur.execute("SELECT 1 FROM pickers WHERE picker_id = %s", (picker_id,))
            if not cur.fetchone():
                break
        
        try:
            cur.execute("""
                INSERT INTO pickers (name, phone, salary, picker_id, password_hash)
                VALUES (%s, %s, %s, %s, %s)
            """, (name, phone, salary, picker_id, password_hash))
            conn.commit()
            flash(f'Picker Added! 🔐\nID: {picker_id}\nPassword: {phone}\n👈 Give BOTH to picker!')
        except Exception as e:
            flash(f'Error: {str(e)}')
        finally:
            cur.close()
            conn.close()
    
    return redirect(url_for('admin'))
# Edit picker salary
@app.route('/admin/edit_picker', methods=['POST'])
def edit_picker():
    if 'email' not in session or session['email'] != ADMIN_EMAIL:
        return 'Unauthorized', 403
    picker_id = request.form['picker_id']
    salary = request.form['salary']
    conn = get_db()
    if conn:
        cur = conn.cursor()
        cur.execute("UPDATE pickers SET salary = %s WHERE id = %s", (salary, picker_id))
        conn.commit()
        cur.close()
        conn.close()
    return 'OK'

# Remove picker
@app.route('/admin/remove_picker/<int:picker_id>')
def remove_picker(picker_id):
    if 'email' not in session or session['email'] != ADMIN_EMAIL:
        return 'Unauthorized', 403
    conn = get_db()
    if conn:
        cur = conn.cursor()
        cur.execute("DELETE FROM pickups WHERE assigned_to = %s", (picker_id,))  # Reassign or delete assignments
        cur.execute("DELETE FROM pickers WHERE id = %s", (picker_id,))
        conn.commit()
        cur.close()
        conn.close()
    return redirect(url_for('admin'))

# Cancel pickup
@app.route('/admin/cancel_pickup/<int:pickup_id>')
def cancel_pickup(pickup_id):
    if 'email' not in session or session['email'] != ADMIN_EMAIL:
        return 'Unauthorized', 403
    conn = get_db()
    if conn:
        cur = conn.cursor()
        cur.execute("UPDATE pickups SET status = 'cancelled' WHERE id = %s", (pickup_id,))
        conn.commit()
        cur.close()
        conn.close()
    return redirect(url_for('admin'))

# Assign pickup
@app.route('/admin/assign_pickup/<int:pickup_id>', methods=['POST'])
def assign_pickup(pickup_id):
    if 'email' not in session or session['email'] != ADMIN_EMAIL:
        return 'Unauthorized', 403
    picker_id = request.form['picker_id']
    conn = get_db()
    if conn:
        cur = conn.cursor()
        cur.execute("UPDATE pickups SET assigned_to = %s, status = 'assigned' WHERE id = %s", (picker_id, pickup_id))
        conn.commit()
        cur.close()
        conn.close()
    return redirect(url_for('admin'))

# Users (simple from pickups for now)
@app.route('/admin/users')
def admin_users():
    if 'email' not in session or session['email'] != ADMIN_EMAIL:
        return redirect(url_for('index'))
    conn = get_db()
    users = []
    if conn:
        cur = conn.cursor(dictionary=True)
        cur.execute("SELECT DISTINCT user_email as email, name, phone FROM pickups WHERE user_email IS NOT NULL ORDER BY user_email")
        users = cur.fetchall()
        cur.close()
        conn.close()
    return render_template(ADMIN_USERS_TEMPLATE, users=users)

# Add user (placeholder - Firebase users, but add to DB)
@app.route('/admin/add_user', methods=['POST'])
def add_user():
    if 'email' not in session or session['email'] != ADMIN_EMAIL:
        return 'Unauthorized', 403
    email = request.form['email']
    name = request.form['name']
    phone = request.form.get('phone', '')
    conn = get_db()
    if conn:
        cur = conn.cursor()
        cur.execute("""
            INSERT INTO users (email, name, phone) 
            VALUES (%s, %s, %s)
            ON DUPLICATE KEY UPDATE name=%s, phone=%s
        """, (email, name, phone, name, phone))
        conn.commit()
        cur.close()
        conn.close()
    return redirect(url_for('admin'))

# Edit user
@app.route('/admin/edit_user', methods=['POST'])
def edit_user():
    if 'email' not in session or session['email'] != ADMIN_EMAIL:
        return 'Unauthorized', 403
    email = request.form['email']
    name = request.form['name']
    phone = request.form.get('phone', '')
    conn = get_db()
    if conn:
        cur = conn.cursor()
        cur.execute("UPDATE users SET name = %s, phone = %s WHERE email = %s", (name, phone, email))
        conn.commit()
        cur.close()
        conn.close()
    return 'OK'

# Remove user
@app.route('/admin/remove_user/<email>')
def remove_user(email):
    if 'email' not in session or session['email'] != ADMIN_EMAIL:
        return 'Unauthorized', 403
    conn = get_db()
    if conn:
        cur = conn.cursor()
        cur.execute("DELETE FROM users WHERE email = %s", (email,))
        conn.commit()
        cur.close()
        conn.close()
    return redirect(url_for('admin'))

ADMIN_USERS_TEMPLATE = """
<!-- Simple users template -->
<div id="users" class="tab-content">
  <h2>Manage Users</h2>
  <form method="POST" action="/admin/add_user">
    <input type="email" name="email" placeholder="Email" required>
    <input type="text" name="name" placeholder="Name" required>
    <input type="tel" name="phone" placeholder="Phone">
    <button type="submit">Add</button>
  </form>
  <table>
    <tr><th>Email</th><th>Name</th><th>Phone</th><th>Actions</th></tr>
    {% for u in users %}
    <tr>
      <td>{{ u.email }}</td>
      <td>{{ u.name }}</td>
      <td>{{ u.phone }}</td>
      <td>
        <button onclick="editUser('{{ u.email }}')">Edit</button>
        <a href="/admin/remove_user/{{ u.email }}" onclick="return confirm('Remove?')">Remove</a>
      </td>
    </tr>
    {% endfor %}
  </table>
</div>
<script>
function editUser(email) {
  const name = prompt('New name');
  const phone = prompt('New phone');
  if (name) {
    fetch('/admin/edit_user', {method: 'POST', body: `email=${email}&name=${name}&phone=${phone}`});
    location.reload();
  }
}
</script>
"""

ADMIN_PICKERS_TEMPLATE = """
<!-- Simple pickers template -->
<div id="pickers" class="tab-content">
  <h2>Manage Pickers</h2>
  <form method="POST" action="/admin/add_picker">
    <input type="text" name="name" placeholder="Name" required>
    <input type="tel" name="phone" placeholder="Phone" required>
    <input type="number" name="salary" placeholder="Salary" step="0.01">
    <button type="submit">Add</button>
  </form>
  <table>
    <tr><th>Name</th><th>Phone</th><th>Salary</th><th>Assigned</th><th>Actions</th></tr>
    {% for p in pickers %}
    <tr>
      <td>{{ p.name }}</td>
      <td>{{ p.phone }}</td>
      <td>₹{{ p.salary }}</td>
      <td>{{ p.assigned_count }}</td>
      <td>
        <button onclick="editPicker('{{ p.id }}')">Edit Salary</button>
        <a href="/admin/remove_picker/{{ p.id }}" onclick="return confirm('Remove?')">Remove</a>
      </td>
    </tr>
    {% endfor %}
  </table>
</div>
<script>
function editPicker(id) {
  const salary = prompt('New salary');
  if (salary) {
    fetch('/admin/edit_picker', {method: 'POST', body: `picker_id=${id}&salary=${salary}`});
    location.reload();
  }
}
</script>
"""

UPLOAD_FOLDER = 'static/uploads'
ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg'}
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

# Picker login (simple phone check)
@app.route('/picker_login', methods=['POST'])
def picker_login():
    picker_id = request.form['picker_id'].strip()
    password = request.form['password'].strip()
    
    conn = get_db()
    picker = None
    if conn:
        cur = conn.cursor(dictionary=True)
        cur.execute("SELECT * FROM pickers WHERE picker_id = %s", (picker_id,))
        picker = cur.fetchone()
        cur.close()
        conn.close()
    
    if picker and bcrypt.checkpw(password.encode('utf-8'), picker['password_hash'].encode('utf-8')):
        session['picker_id'] = picker['id']
        session['picker_name'] = picker['name']
        session['picker_login_id'] = picker['picker_id']
        session['is_picker'] = True
        return redirect(url_for('picker_dashboard'))
    
    flash('Wrong ID or Password!')
    return redirect(url_for('index'))
# Picker dashboard
@app.route('/picker')
def picker_dashboard():
    if 'picker_id' not in session:
        return redirect(url_for('picker_login'))
    conn = get_db()
    pickups = []
    if conn:
        cur = conn.cursor(dictionary=True)
        cur.execute("""
            SELECT p.*, u.name as user_name 
            FROM pickups p 
            LEFT JOIN users u ON p.user_email = u.email 
            WHERE p.assigned_to = %s AND p.status = 'assigned'
            ORDER BY p.created_at DESC
        """, (session['picker_id'],))
        pickups = cur.fetchall()
        cur.close()
        conn.close()
    return render_template('picker_dashboard.html', pickups=pickups)

# Upload photo & confirm collection
@app.route('/picker/collect/<int:pickup_id>', methods=['POST'])
def collect_pickup(pickup_id):
    if 'picker_id' not in session:
        return 'Unauthorized', 403
    if 'photo' not in request.files:
        flash('No photo uploaded')
        return redirect(url_for('picker_dashboard'))
    file = request.files['photo']
    if file and allowed_file(file.filename):
        filename = secure_filename(f"pickup_{pickup_id}_{file.filename}")
        file.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))
        
        conn = get_db()
        if conn:
            cur = conn.cursor()
            cur.execute("""
                UPDATE pickups 
                SET status = 'collected', photo_path = %s, collected_at = NOW()
                WHERE id = %s AND assigned_to = %s
            """, (filename, pickup_id, session['picker_id']))
            conn.commit()
            cur.close()
            conn.close()
            update_points(pickup_id, 50)  # +50 for collection
            flash('Collected! +50 points to user!')
        flash('Pickup confirmed! Photo uploaded.')
    return redirect(url_for('picker_dashboard'))

# Serve uploads
@app.route('/uploads/<filename>')
def uploaded_file(filename):
    return send_from_directory(app.config['UPLOAD_FOLDER'], filename)

# Logout picker
@app.route('/picker_logout')
def picker_logout():
    session.pop('picker_id', None)
    session.pop('picker_name', None)
    return redirect(url_for('index'))

# Helper: Update points
def update_points(email, delta):
    conn = get_db()
    if conn:
        cur = conn.cursor()
        cur.execute("UPDATE users SET points = points + %s WHERE email = %s", (delta, email))
        conn.commit()
        cur.close()
        conn.close()



# User cancel request
@app.route('/cancel_request/<int:pickup_id>', methods=['POST'])
def cancel_request(pickup_id):
    if 'email' not in session:
        return redirect(url_for('login'))
    
    reason = request.form['reason'].strip()
    if not reason:
        flash('Select a reason!')
        return redirect(url_for('index'))
    
    conn = get_db()
    if conn:
        cur = conn.cursor()
        try:
            # Check if pickup exists & is pending
            cur.execute("SELECT status FROM pickups WHERE id = %s AND user_email = %s", (pickup_id, session['email']))
            pickup = cur.fetchone()
            if not pickup or pickup[0] != 'pending':
                flash('Cannot cancel: Already processed!')
                return redirect(url_for('index'))
            
            # Insert cancel request
            cur.execute("""
                INSERT INTO cancel_requests (pickup_id, user_email, reason)
                VALUES (%s, %s, %s)
            """, (pickup_id, session['email'], reason))
            
            # Update status SAFELY
            cur.execute("""
                UPDATE pickups 
                SET status = 'cancel_pending' 
                WHERE id = %s AND user_email = %s
            """, (pickup_id, session['email']))
            
            conn.commit()
            flash('Cancel requested! Waiting for admin.')
        except Exception as e:
            conn.rollback()
            flash(f'Error: {str(e)}')
        finally:
            cur.close()
            conn.close()
    
    return redirect(url_for('index'))

# Admin approve cancel
@app.route('/admin/approve_cancel/<int:request_id>')
def approve_cancel(request_id):
    if 'email' not in session or session['email'] != ADMIN_EMAIL:
        return 'Unauthorized', 403
    
    conn = get_db()
    if conn:
        cur = conn.cursor(dictionary=True)
        cur.execute("""
            SELECT cr.*, p.user_email 
            FROM cancel_requests cr 
            JOIN pickups p ON cr.pickup_id = p.id 
            WHERE cr.id = %s AND cr.status = 'pending'
        """, (request_id,))
        req = cur.fetchone()
        if req:
            cur.execute("UPDATE cancel_requests SET status = 'approved' WHERE id = %s", (request_id,))
            cur.execute("UPDATE pickups SET status = 'cancelled' WHERE id = %s", (req['pickup_id'],))
            update_points(req['user_email'], -30)  # -30 points
            conn.commit()
            flash(f'Cancel approved. -30 points to {req["user_email"]}')
        cur.close()
        conn.close()
    return redirect(url_for('admin'))

# Admin reject
@app.route('/admin/reject_cancel/<int:request_id>')
def reject_cancel(request_id):
    if 'email' not in session or session['email'] != ADMIN_EMAIL:
        return 'Unauthorized', 403
    
    conn = get_db()
    if conn:
        cur = conn.cursor()
        cur.execute("UPDATE cancel_requests SET status = 'rejected' WHERE id = %s", (request_id,))
        cur.execute("UPDATE pickups SET status = 'pending' WHERE id = (SELECT pickup_id FROM cancel_requests WHERE id = %s)", (request_id,))
        conn.commit()
        cur.close()
        conn.close()
        flash('Cancel rejected.')
    return redirect(url_for('admin'))

if __name__ == '__main__':
    app.run(debug=True)