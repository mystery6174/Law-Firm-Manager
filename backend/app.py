import psycopg2
from flask import Flask, jsonify, request, g, send_from_directory, Response
from flask_cors import CORS
import jwt
import datetime
from functools import wraps
from werkzeug.security import generate_password_hash, check_password_hash
import os
import sys
from werkzeug.utils import secure_filename

sys.path.append(os.path.dirname(os.path.abspath(__file__)))
from storage_helper import (
    is_cloud_storage_enabled,
    save_uploaded_file,
    fetch_cloud_file,
    delete_stored_file,
)

FRONTEND_FOLDER = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'frontend')
app = Flask(__name__, static_folder=FRONTEND_FOLDER, static_url_path='')
CORS(app, resources={r"/*": {"origins": "*"}}, allow_headers="*")
app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY', 'super-secret-law-firm-key-32-bytes-long-for-jwt-security')

@app.route('/')
def serve_index():
    return send_from_directory(app.static_folder, 'index.html')

# Upload settings
UPLOAD_FOLDER = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'uploads')
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
app.config['MAX_CONTENT_LENGTH'] = 50 * 1024 * 1024  # 50 MB limit

# Ensure uploads directory exists
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

# Helper to determine file category
def get_file_type(filename):
    ext = filename.rsplit('.', 1)[-1].lower() if '.' in filename else ''
    if ext in ['png', 'jpg', 'jpeg', 'gif', 'webp', 'svg', 'bmp']:
        return 'image'
    elif ext in ['mp4', 'webm', 'ogg', 'avi', 'mov', 'mkv']:
        return 'video'
    else:
        return 'document'

# Database configuration
DATABASE_URL = os.environ.get('DATABASE_URL')
if DATABASE_URL:
    def get_db_connection():
        return psycopg2.connect(DATABASE_URL)
else:
    DB_HOST = os.environ.get('DB_HOST', "127.0.0.1")
    DB_PORT = os.environ.get('DB_PORT', "5433")
    DB_NAME = os.environ.get('DB_NAME', "law_firm_db")
    DB_USER = os.environ.get('DB_USER', "postgres")
    DB_PASS = os.environ.get('DB_PASS', "root123")

    def get_db_connection():
        return psycopg2.connect(
            host=DB_HOST, 
            port=DB_PORT, 
            database=DB_NAME, 
            user=DB_USER, 
            password=DB_PASS
        )

def token_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        token = None
        if 'Authorization' in request.headers:
            auth_header = request.headers['Authorization']
            if auth_header.startswith('Bearer '):
                token = auth_header.split(" ")[1]
        
        if not token:
            token = request.args.get('token')
            
        if not token:
            return jsonify({'error': 'Token is missing!'}), 401
        
        try:
            token = token.strip('"\'')
            data = jwt.decode(token, app.config['SECRET_KEY'], algorithms=["HS256"])
            conn = get_db_connection()
            import psycopg2.extras
            cursor = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
            cursor.execute("SELECT user_id, full_name, email, role, phone, COALESCE(approval_status, 'Approved') AS approval_status FROM users WHERE user_id = %s;", (data['user_id'],))
            current_user = cursor.fetchone()
            cursor.close()
            conn.close()
            
            if not current_user:
                return jsonify({'error': 'User not found!'}), 401
            
            if current_user.get('approval_status') in ['Revoked', 'Rejected', 'Blocked']:
                return jsonify({'error': 'Access revoked by Senior Managing Partner.'}), 403

            g.current_user = current_user
        except jwt.ExpiredSignatureError:
            return jsonify({'error': 'Token has expired!'}), 401
        except jwt.InvalidTokenError:
            return jsonify({'error': 'Token is invalid!'}), 401
        except Exception as e:
            return jsonify({'error': f'Auth error: {str(e)}'}), 401
            
        return f(*args, **kwargs)
        
    return decorated

def senior_partner_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        current_user = getattr(g, 'current_user', None)
        if not current_user:
            return jsonify({'error': 'Authentication required!'}), 401
            
        role = (current_user.get('role') or '').lower()
        if 'partner' not in role and 'senior' not in role and 'admin' not in role:
            return jsonify({'error': 'Access Denied: Account approval and rejection privileges are strictly restricted to Senior Managing Partners.'}), 403
            
        return f(*args, **kwargs)
    return decorated

# --- AUTH ROUTES ---

@app.route('/api/auth/register', methods=['POST'])
def register():
    data = request.json
    full_name = data.get('full_name')
    email = data.get('email')
    password = data.get('password')
    role = data.get('role', 'Advocate')
    phone = data.get('phone')
    
    if not full_name or not email or not password:
        return jsonify({'error': 'Name, email, and password are required'}), 400
        
    hashed_password = generate_password_hash(password)
    
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        
        # First user created in system is Senior Partner and auto-approved; subsequent users require approval
        cursor.execute("SELECT COUNT(*) FROM users;")
        user_count = cursor.fetchone()[0]
        initial_status = 'Approved' if user_count == 0 else 'Pending'

        cursor.execute(
            "INSERT INTO users (full_name, email, password_hash, role, phone, approval_status) VALUES (%s, %s, %s, %s, %s, %s) RETURNING user_id;",
            (full_name, email, hashed_password, role, phone, initial_status)
        )
        user_id = cursor.fetchone()[0]
        conn.commit()
        cursor.close()
        conn.close()
        
        if initial_status == 'Pending':
            return jsonify({
                'message': 'Registration successful! Your account is pending approval by the Senior Managing Partner.',
                'user_id': user_id,
                'approval_status': 'Pending'
            }), 201
        else:
            return jsonify({'message': 'Senior Partner account created and approved successfully', 'user_id': user_id, 'approval_status': 'Approved'}), 201
    except psycopg2.errors.UniqueViolation:
        return jsonify({'error': 'Email already exists'}), 400
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/auth/login', methods=['POST'])
def login():
    data = request.json
    email = data.get('email')
    password = data.get('password')
    
    if not email or not password:
        return jsonify({'error': 'Email and password are required'}), 400
        
    email = email.strip()
    if isinstance(password, str):
        password = password.strip()
        
    try:
        conn = get_db_connection()
        import psycopg2.extras
        cursor = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
        cursor.execute("SELECT * FROM users WHERE LOWER(email) = LOWER(%s);", (email,))
        user = cursor.fetchone()
        cursor.close()
        conn.close()
        
        if not user or not check_password_hash(user['password_hash'], password):
            return jsonify({'error': 'Invalid email or password'}), 401
            
        approval_status = user.get('approval_status') or 'Approved'
        if approval_status == 'Pending':
            return jsonify({
                'error': 'ACCOUNT_PENDING_APPROVAL',
                'message': 'Your account registration is currently awaiting approval by the Senior Managing Partner. Access will be granted once approved.'
            }), 403
        elif approval_status in ['Rejected', 'Revoked', 'Blocked']:
            return jsonify({
                'error': 'ACCOUNT_REVOKED',
                'message': 'Your advocate account access has been revoked by the Senior Managing Partner.'
            }), 403

        token = jwt.encode({
            'user_id': user['user_id'],
            'exp': datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=24)
        }, app.config['SECRET_KEY'], algorithm="HS256")
        
        return jsonify({
            'token': token,
            'user': {
                'user_id': user['user_id'],
                'full_name': user['full_name'],
                'email': user['email'],
                'role': user['role'],
                'phone': user['phone'],
                'approval_status': approval_status
            }
        }), 200
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/auth/me', methods=['GET'])
@token_required
def get_current_user_profile():
    try:
        user = getattr(g, 'current_user', None)
        return jsonify({'user': user}), 200
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/auth/profile', methods=['PUT', 'POST'])
@token_required
def update_user_profile():
    try:
        data = request.json or {}
        full_name = data.get('full_name')
        email = data.get('email')
        role = data.get('role')
        phone = data.get('phone')
        password = data.get('password')
        
        current_user = getattr(g, 'current_user', None)
        if not current_user:
            return jsonify({'error': 'User authentication required'}), 401
            
        user_id = current_user['user_id']
        
        if not full_name or not email:
            return jsonify({'error': 'Full name and email are required'}), 400

        conn = get_db_connection()
        import psycopg2.extras
        cursor = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)

        # Check if email belongs to another user
        cursor.execute("SELECT user_id FROM users WHERE LOWER(email) = LOWER(%s) AND user_id != %s;", (email.strip(), user_id))
        if cursor.fetchone():
            cursor.close()
            conn.close()
            return jsonify({'error': 'Email address is already in use by another account'}), 400

        if password and str(password).strip():
            hashed_password = generate_password_hash(str(password).strip())
            cursor.execute("""
                UPDATE users 
                SET full_name = %s, email = %s, role = %s, phone = %s, password_hash = %s 
                WHERE user_id = %s
                RETURNING user_id, full_name, email, role, phone;
            """, (full_name.strip(), email.strip(), role, phone, hashed_password, user_id))
        else:
            cursor.execute("""
                UPDATE users 
                SET full_name = %s, email = %s, role = %s, phone = %s 
                WHERE user_id = %s
                RETURNING user_id, full_name, email, role, phone;
            """, (full_name.strip(), email.strip(), role, phone, user_id))

        updated_user = cursor.fetchone()
        conn.commit()
        cursor.close()
        conn.close()

        return jsonify({'message': 'Profile updated successfully!', 'user': updated_user}), 200
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/users', methods=['GET'])
@token_required
def get_all_users():
    try:
        conn = get_db_connection()
        import psycopg2.extras
        cursor = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
        cursor.execute("""
            SELECT u.user_id, u.full_name, u.email, u.role, u.phone, u.approval_status,
                   COALESCE((SELECT COUNT(*) FROM cases WHERE lead_attorney_id = u.user_id), 0) AS active_cases_count,
                   0 AS pending_tasks_count
            FROM users u
            WHERE u.approval_status = 'Approved' OR u.approval_status IS NULL
            ORDER BY u.user_id DESC;
        """)
        users = cursor.fetchall()
        cursor.close()
        conn.close()
        return jsonify(users), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route('/api/admin/pending-approvals', methods=['GET'])
@token_required
@senior_partner_required
def get_pending_approvals():
    try:
        conn = get_db_connection()
        import psycopg2.extras
        cursor = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
        cursor.execute("SELECT user_id, full_name, email, role, phone, approval_status FROM users WHERE approval_status = 'Pending' ORDER BY user_id DESC;")
        pending_users = cursor.fetchall()
        cursor.close()
        conn.close()
        return jsonify({'pending_users': pending_users}), 200
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/admin/approve-user', methods=['POST'])
@token_required
@senior_partner_required
def approve_or_reject_user():
    try:
        data = request.json or {}
        target_user_id = data.get('user_id')
        action = data.get('action')  # 'approve' or 'reject'
        
        if not target_user_id or action not in ['approve', 'reject']:
            return jsonify({'error': 'User ID and valid action (approve/reject) required'}), 400

        new_status = 'Approved' if action == 'approve' else 'Rejected'

        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("UPDATE users SET approval_status = %s WHERE user_id = %s;", (new_status, target_user_id))
        conn.commit()
        cursor.close()
        conn.close()

        return jsonify({'message': f'Advocate account status set to {new_status} successfully!'}), 200
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/admin/all-user-statuses', methods=['GET'])
@token_required
@senior_partner_required
def get_all_user_statuses():
    try:
        conn = get_db_connection()
        import psycopg2.extras
        cursor = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
        cursor.execute("""
            SELECT u.user_id, u.full_name, u.email, u.role, u.phone, COALESCE(u.approval_status, 'Approved') AS approval_status,
                   COALESCE((SELECT COUNT(*) FROM cases WHERE lead_attorney_id = u.user_id), 0) AS active_cases_count
            FROM users u
            ORDER BY CASE WHEN u.approval_status = 'Pending' THEN 1 WHEN u.approval_status = 'Revoked' THEN 2 WHEN u.approval_status = 'Rejected' THEN 3 ELSE 4 END, u.user_id DESC;
        """)
        users = cursor.fetchall()
        cursor.close()
        conn.close()
        return jsonify({'all_users': users}), 200
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/admin/users/<int:target_user_id>/approval', methods=['POST'])
@token_required
@senior_partner_required
def process_user_approval(target_user_id):
    data = request.json or {}
    action = data.get('action')  # 'approve', 'reject', or 'revoke'
    
    if action not in ['approve', 'reject', 'revoke']:
        return jsonify({'error': "Action must be 'approve', 'reject', or 'revoke'"}), 400
        
    if action == 'approve':
        new_status = 'Approved'
    elif action == 'revoke':
        new_status = 'Revoked'
    else:
        new_status = 'Rejected'
    
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("UPDATE users SET approval_status = %s WHERE user_id = %s;", (new_status, target_user_id))
        conn.commit()
        cursor.close()
        conn.close()
        return jsonify({'message': f"User status updated to {new_status} successfully!", 'approval_status': new_status}), 200
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/admin/users/<int:target_user_id>/role', methods=['POST'])
@token_required
@senior_partner_required
def update_user_role(target_user_id):
    try:
        data = request.json or {}
        new_role = data.get('role', '').strip()
        if not new_role:
            return jsonify({'error': 'Role string is required'}), 400

        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("UPDATE users SET role = %s WHERE user_id = %s;", (new_role, target_user_id))
        conn.commit()
        cursor.close()
        conn.close()
        return jsonify({'message': f'Advocate designation updated to {new_role} successfully!', 'role': new_role}), 200
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/auth/profile', methods=['PUT'])
@token_required
def update_own_profile():
    try:
        user_id = g.current_user['user_id']
        data = request.json or {}
        full_name = data.get('full_name', '').strip()
        email = data.get('email', '').strip()
        phone = data.get('phone', '').strip()
        new_password = data.get('password', '').strip()

        if not full_name or not email:
            return jsonify({'error': 'Full Name and Email are required'}), 400

        conn = get_db_connection()
        import psycopg2.extras
        cursor = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)

        # Check email uniqueness
        cursor.execute("SELECT user_id FROM users WHERE LOWER(email) = LOWER(%s) AND user_id != %s;", (email, user_id))
        if cursor.fetchone():
            cursor.close()
            conn.close()
            return jsonify({'error': 'Email address is already in use by another user'}), 400

        if new_password:
            pass_hash = generate_password_hash(new_password)
            cursor.execute("UPDATE users SET full_name = %s, email = %s, phone = %s, password_hash = %s WHERE user_id = %s;",
                           (full_name, email, phone, pass_hash, user_id))
        else:
            cursor.execute("UPDATE users SET full_name = %s, email = %s, phone = %s WHERE user_id = %s;",
                           (full_name, email, phone, user_id))

        conn.commit()

        cursor.execute("SELECT user_id, full_name, email, role, phone, COALESCE(approval_status, 'Approved') AS approval_status FROM users WHERE user_id = %s;", (user_id,))
        updated_user = cursor.fetchone()
        cursor.close()
        conn.close()

        return jsonify({'message': 'Profile updated successfully!', 'user': updated_user}), 200
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/admin/users/<int:target_user_id>/update', methods=['PUT'])
@token_required
@senior_partner_required
def update_lawyer_details(target_user_id):
    try:
        data = request.json or {}
        full_name = data.get('full_name', '').strip()
        email = data.get('email', '').strip()
        phone = data.get('phone', '').strip()
        role = data.get('role', '').strip()
        approval_status = data.get('approval_status', 'Approved').strip()

        if not full_name or not email or not role:
            return jsonify({'error': 'Full Name, Email, and Role are required'}), 400

        conn = get_db_connection()
        import psycopg2.extras
        cursor = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)

        # Check email uniqueness
        cursor.execute("SELECT user_id FROM users WHERE LOWER(email) = LOWER(%s) AND user_id != %s;", (email, target_user_id))
        if cursor.fetchone():
            cursor.close()
            conn.close()
            return jsonify({'error': 'Email address is already in use by another account'}), 400

        cursor.execute("""
            UPDATE users 
            SET full_name = %s, email = %s, phone = %s, role = %s, approval_status = %s 
            WHERE user_id = %s;
        """, (full_name, email, phone, role, approval_status, target_user_id))
        conn.commit()

        cursor.execute("""
            SELECT u.user_id, u.full_name, u.email, u.role, u.phone, COALESCE(u.approval_status, 'Approved') AS approval_status,
                   COALESCE((SELECT COUNT(*) FROM cases WHERE lead_attorney_id = u.user_id), 0) AS active_cases_count
            FROM users u WHERE u.user_id = %s;
        """, (target_user_id,))
        updated_user = cursor.fetchone()
        cursor.close()
        conn.close()

        return jsonify({'message': f'Advocate {full_name} details updated successfully!', 'user': updated_user}), 200
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/auth/forgot-password', methods=['POST'])
def forgot_password():
    data = request.json
    email = data.get('email', '').strip()
    
    if not email:
        return jsonify({'error': 'Email address is required'}), 400
        
    try:
        conn = get_db_connection()
        import psycopg2.extras
        cursor = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
        cursor.execute("SELECT user_id, full_name FROM users WHERE email = %s;", (email,))
        user = cursor.fetchone()
        
        if not user:
            cursor.close()
            conn.close()
            # For security, return success message even if email not found
            return jsonify({'message': 'If your email is registered, a security reset PIN has been generated.'}), 200
            
        import random
        pin = str(random.randint(100000, 999999))
        expiry = datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(minutes=15)
        
        cursor.execute("UPDATE users SET reset_token = %s, reset_token_expires = %s WHERE user_id = %s;", (pin, expiry, user['user_id']))
        conn.commit()
        cursor.close()
        conn.close()
        
        return jsonify({
            'message': 'Security reset PIN generated successfully!',
            'reset_pin_demo': pin  # Provided for seamless UI testing & demonstration
        }), 200
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/auth/reset-password', methods=['POST'])
def reset_password():
    data = request.json
    email = data.get('email', '').strip()
    reset_pin = data.get('reset_pin', '').strip()
    new_password = data.get('new_password', '').strip()
    
    if not email or not reset_pin or not new_password:
        return jsonify({'error': 'Email, security reset PIN, and new password are required'}), 400
        
    try:
        conn = get_db_connection()
        import psycopg2.extras
        cursor = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
        cursor.execute("SELECT user_id, reset_token, reset_token_expires FROM users WHERE email = %s;", (email,))
        user = cursor.fetchone()
        
        if not user or not user.get('reset_token'):
            cursor.close()
            conn.close()
            return jsonify({'error': 'Invalid reset request or PIN expired'}), 400
            
        if str(user['reset_token']).strip() != reset_pin:
            cursor.close()
            conn.close()
            return jsonify({'error': 'Incorrect security reset PIN'}), 400
            
        pw_hash = generate_password_hash(new_password)
        cursor.execute("UPDATE users SET password_hash = %s, reset_token = NULL, reset_token_expires = NULL WHERE user_id = %s;", (pw_hash, user['user_id']))
        conn.commit()
        cursor.close()
        conn.close()
        
        return jsonify({'message': 'Password reset successfully! You can now log in with your new password.'}), 200
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/auth/me', methods=['GET'])
@token_required
def get_current_user():
    return jsonify(g.current_user), 200

@app.route('/api/auth/profile', methods=['PUT'])
@token_required
def update_profile():
    current_user = g.current_user
    data = request.json
    
    full_name = data.get('full_name')
    email = data.get('email')
    phone = data.get('phone', '')
    role = data.get('role')
    password = data.get('password')
    
    if not full_name or not email or not role:
        return jsonify({"error": "Full name, email, and role are required"}), 400
        
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        
        # Verify email uniqueness
        cursor.execute("SELECT user_id FROM users WHERE email = %s AND user_id != %s;", (email, current_user['user_id']))
        conflict = cursor.fetchone()
        if conflict:
            cursor.close()
            conn.close()
            return jsonify({"error": "Email is already in use by another user"}), 400
            
        # Update user details
        if password and password.strip():
            pw_hash = generate_password_hash(password)
            query = """
                UPDATE users 
                SET full_name = %s, email = %s, phone = %s, role = %s, password_hash = %s
                WHERE user_id = %s;
            """
            cursor.execute(query, (full_name, email, phone, role, pw_hash, current_user['user_id']))
        else:
            query = """
                UPDATE users 
                SET full_name = %s, email = %s, phone = %s, role = %s
                WHERE user_id = %s;
            """
            cursor.execute(query, (full_name, email, phone, role, current_user['user_id']))
            
        conn.commit()
        
        # Get updated user dict
        import psycopg2.extras
        cursor_dict = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
        cursor_dict.execute("SELECT user_id, full_name, email, role, phone FROM users WHERE user_id = %s;", (current_user['user_id'],))
        updated_user = cursor_dict.fetchone()
        
        cursor.close()
        cursor_dict.close()
        conn.close()
        
        return jsonify({
            "message": "Profile updated successfully!",
            "user": updated_user
        }), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500


# Our existing GET route
@app.route('/api/status', methods=['GET'])
def status_check():
    try:
        conn = get_db_connection()
        conn.close()
        return jsonify({"message": "Backend is running AND connected to PostgreSQL!"}), 200
    except Exception as e:
        return jsonify({"message": f"Server running, but database failed: {e}"}), 500

# --- LEGAL NOTICES MANAGEMENT ROUTES ---

@app.route('/api/legal-notices', methods=['GET'])
@token_required
def get_legal_notices():
    try:
        conn = get_db_connection()
        import psycopg2.extras
        cursor = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
        cursor.execute("SELECT notice_id, client_name, respondent_name, notice_date::text, tracking_number, document_filename, document_original_name, created_at::text FROM legal_notices ORDER BY notice_id DESC;")
        notices = cursor.fetchall()
        cursor.close()
        conn.close()
        return jsonify(notices), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500

import re

def parse_db_date(date_str):
    if not date_str:
        return None
    date_str = str(date_str).strip()
    if not date_str:
        return None
    if re.match(r'^\d{4}-\d{2}-\d{2}$', date_str):
        return date_str
    if re.match(r'^\d{4}-\d{2}-\d{2}T', date_str):
        return date_str.split('T')[0]
    cleaned = re.sub(r'\s*\([^)]*\)', '', date_str)
    cleaned = re.sub(r'GMT[+-]\d{4}', '', cleaned).strip()
    formats_to_try = ['%a %b %d %Y %H:%M:%S', '%a %b %d %Y', '%Y-%m-%d', '%d-%m-%Y', '%d/%m/%Y', '%m/%d/%Y']
    for fmt in formats_to_try:
        try:
            dt = datetime.datetime.strptime(cleaned, fmt)
            return dt.strftime('%Y-%m-%d')
        except ValueError:
            pass
    match = re.search(r'(\d{4})-(\d{2})-(\d{2})', date_str)
    if match:
        return match.group(0)
    return date_str[:10]

@app.route('/api/legal-notices', methods=['POST'])
@token_required
def add_legal_notice():
    try:
        client_name = request.form.get('client_name') or (request.json and request.json.get('client_name'))
        respondent_name = request.form.get('respondent_name') or (request.json and request.json.get('respondent_name'))
        notice_date = request.form.get('notice_date') or (request.json and request.json.get('notice_date'))
        tracking_number = request.form.get('tracking_number') or (request.json and request.json.get('tracking_number')) or ''

        notice_date = parse_db_date(notice_date)

        if not client_name or not respondent_name or not notice_date:
            return jsonify({'error': 'Client name, Respondent name, and Notice date are required'}), 400

        saved_filename = None
        original_filename = None

        if 'document' in request.files:
            file = request.files['document']
            if file and file.filename != '':
                original_filename = secure_filename(file.filename)
                import time
                filename_prefix = f"notice_{int(time.time())}_"
                saved_filename = filename_prefix + original_filename
                filepath = os.path.join(app.config['UPLOAD_FOLDER'], saved_filename)
                save_uploaded_file(file, saved_filename, filepath)

        conn = get_db_connection()
        import psycopg2.extras
        cursor = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
        cursor.execute("""
            INSERT INTO legal_notices (client_name, respondent_name, notice_date, tracking_number, document_filename, document_original_name)
            VALUES (%s, %s, %s, %s, %s, %s)
            RETURNING notice_id, client_name, respondent_name, notice_date::text, tracking_number, document_filename, document_original_name;
        """, (client_name, respondent_name, notice_date, tracking_number, saved_filename, original_filename))
        new_notice = cursor.fetchone()
        conn.commit()
        cursor.close()
        conn.close()
        return jsonify({'message': 'Legal notice dispatched and recorded successfully!', 'notice': new_notice}), 201
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/legal-notices/<int:notice_id>', methods=['DELETE'])
@token_required
def delete_legal_notice(notice_id):
    try:
        conn = get_db_connection()
        import psycopg2.extras
        cursor = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
        cursor.execute("SELECT document_filename FROM legal_notices WHERE notice_id = %s;", (notice_id,))
        notice = cursor.fetchone()
        if notice and notice['document_filename']:
            filepath = os.path.join(app.config['UPLOAD_FOLDER'], notice['document_filename'])
            try:
                delete_stored_file(notice['document_filename'], filepath)
            except Exception:
                pass

        cursor.execute("DELETE FROM legal_notices WHERE notice_id = %s;", (notice_id,))
        conn.commit()
        cursor.close()
        conn.close()
        return jsonify({'message': 'Legal notice deleted successfully!'}), 200
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/uploads/<path:filename>')
def serve_upload_file(filename):
    if is_cloud_storage_enabled():
        data, content_type = fetch_cloud_file(filename)
        if data is not None:
            return Response(
                data,
                mimetype=content_type,
                headers={"Content-Disposition": f'inline; filename="{os.path.basename(filename)}"'}
            )
    return send_from_directory(app.config['UPLOAD_FOLDER'], filename)

# NEW: Our POST route to add a client
@app.route('/api/clients', methods=['POST'])
@token_required
def add_client():
    # 1. Grab the data sent from the frontend
    new_client = request.json
    full_name = new_client.get('full_name')
    contact_number = new_client.get('contact_number')
    email = new_client.get('email')

    # Basic validation: ensure a name was provided
    if not full_name:
        return jsonify({"error": "Client full name is required"}), 400

    try:
        # 2. Open the database connection
        conn = get_db_connection()
        cursor = conn.cursor()

        # 3. Write the SQL insert command safely
        insert_query = """
            INSERT INTO clients (full_name, contact_number, email) 
            VALUES (%s, %s, %s) RETURNING client_id;
        """
        
        # 4. Execute the command and commit the changes
        cursor.execute(insert_query, (full_name, contact_number, email))
        new_id = cursor.fetchone()[0]
        conn.commit()

        # 5. Close the doors
        cursor.close()
        conn.close()

        return jsonify({
            "message": "Client added successfully!", 
            "client_id": new_id
        }), 201

    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route('/api/clients/<int:client_id>/payment-status', methods=['PUT'])
@token_required
def update_client_payment_status(client_id):
    data = request.json
    status = data.get('payment_status')
    
    if not status or status not in ['Pending', 'Paid']:
        return jsonify({"error": "Payment status must be 'Pending' or 'Paid'"}), 400
        
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("UPDATE clients SET payment_status = %s WHERE client_id = %s;", (status, client_id))
        conn.commit()
        cursor.close()
        conn.close()
        return jsonify({"message": f"Client payment status updated to {status}!"}), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500

# NEW: Our GET route to fetch all clients
@app.route('/api/clients', methods=['GET'])
@token_required
def get_clients():
    try:
        conn = get_db_connection()
        # The cursor needs to return data as a dictionary so it converts nicely to JSON
        import psycopg2.extras 
        cursor = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
        
        # Fetch clients, aggregated with billing balances and payment statuses
        query = """
            SELECT c.*, 
                   COALESCE(
                       (SELECT SUM(cb.rate * cb.hours) FROM case_billing cb JOIN cases ca ON cb.case_id = ca.case_id WHERE ca.client_id = c.client_id), 0
                   ) + COALESCE(
                       (SELECT SUM(ce.amount) FROM case_expenses ce JOIN cases ca ON ce.case_id = ca.case_id WHERE ca.client_id = c.client_id), 0
                   ) AS total_payment_amount
            FROM clients c
            ORDER BY c.client_id DESC;
        """
        cursor.execute(query)
        clients = cursor.fetchall()
        
        cursor.close()
        conn.close()
        
        return jsonify(clients), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500

# --- CASES ROUTES ---

@app.route('/api/cases', methods=['GET'])
@token_required
def get_cases():
    try:
        conn = get_db_connection()
        import psycopg2.extras
        cursor = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
        
        # We use a JOIN here to get the client's name and LEFT JOIN to get lead attorney's name
        query = """
            SELECT cases.*, clients.full_name as client_name, users.full_name as lead_attorney_name
            FROM cases 
            JOIN clients ON cases.client_id = clients.client_id
            LEFT JOIN users ON cases.lead_attorney_id = users.user_id
            ORDER BY cases.case_id DESC;
        """
        cursor.execute(query)
        cases = cursor.fetchall()
        
        cursor.close()
        conn.close()
        
        return jsonify(cases), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route('/api/cases', methods=['POST'])
@token_required
def add_case():
    new_case = request.json
    client_id = new_case.get('client_id')
    case_title = new_case.get('case_title')
    cnr_number = new_case.get('cnr_number')
    court_name = new_case.get('court_name')
    lead_attorney_id = new_case.get('lead_attorney_id')
    opp_name = new_case.get('opposing_counsel_name')
    opp_phone = new_case.get('opposing_counsel_phone')
    opp_email = new_case.get('opposing_counsel_email')
    opp_firm = new_case.get('opposing_counsel_firm')
    opp_notes = new_case.get('opposing_notes')

    if not client_id or not case_title:
        return jsonify({"error": "Client and Case Title are required"}), 400

    try:
        conn = get_db_connection()
        cursor = conn.cursor()

        insert_query = """
            INSERT INTO cases (client_id, case_title, cnr_number, court_name, lead_attorney_id, opposing_counsel_name, opposing_counsel_phone, opposing_counsel_email, opposing_counsel_firm, opposing_notes) 
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s) RETURNING case_id;
        """
        att_id = lead_attorney_id if lead_attorney_id else None
        cursor.execute(insert_query, (client_id, case_title, cnr_number, court_name, att_id, opp_name, opp_phone, opp_email, opp_firm, opp_notes))
        new_id = cursor.fetchone()[0]
        conn.commit()

        cursor.close()
        conn.close()

        return jsonify({
            "message": "Case added successfully!", 
            "case_id": new_id
        }), 201

    except Exception as e:
        return jsonify({"error": str(e)}), 500

        

# --- CASE MEDIA & DETAILS ROUTES ---

@app.route('/api/cases/<int:case_id>/description', methods=['PUT'])
@token_required
def update_case_description(case_id):
    data = request.json
    description = data.get('description', '')
    
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("UPDATE cases SET description = %s WHERE case_id = %s;", (description, case_id))
        conn.commit()
        cursor.close()
        conn.close()
        return jsonify({"message": "Case description updated successfully!"}), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route('/api/cases/<int:case_id>/notes', methods=['POST'])
@token_required
def add_case_note(case_id):
    data = request.json
    note_text = data.get('note_text')
    is_internal = data.get('is_internal', False)
    
    if not note_text:
        return jsonify({"error": "Note text is required"}), 400
        
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute(
            "INSERT INTO case_notes (case_id, note_text, created_by, is_internal) VALUES (%s, %s, %s, %s) RETURNING note_id, created_at, is_internal;",
            (case_id, note_text, g.current_user['user_id'], is_internal)
        )
        note_id, created_at, is_internal_res = cursor.fetchone()
        conn.commit()
        cursor.close()
        conn.close()
        
        return jsonify({
            "message": "Note added successfully!",
            "note": {
                "note_id": note_id,
                "case_id": case_id,
                "note_text": note_text,
                "created_at": created_at.isoformat() if created_at else None,
                "created_by": g.current_user['user_id'],
                "is_internal": is_internal_res
            }
        }), 201
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route('/api/cases/<int:case_id>/notes', methods=['GET'])
@token_required
def get_case_notes(case_id):
    client_facing = request.args.get('client_facing', 'false').lower() == 'true'
    try:
        conn = get_db_connection()
        import psycopg2.extras
        cursor = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
        
        query = """
            SELECT cn.*, u.full_name as author_name 
            FROM case_notes cn
            LEFT JOIN users u ON cn.created_by = u.user_id
            WHERE cn.case_id = %s
        """
        if client_facing:
            query += " AND cn.is_internal = FALSE"
        query += " ORDER BY cn.created_at DESC;"
        
        cursor.execute(query, (case_id,))
        notes = cursor.fetchall()
        cursor.close()
        conn.close()
        return jsonify(notes), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route('/api/cases/<int:case_id>/files', methods=['POST'])
@token_required
def upload_case_file(case_id):
    if 'file' not in request.files:
        return jsonify({"error": "No file part in the request"}), 400
        
    file = request.files['file']
    category = request.form.get('category', 'General')
    
    if file.filename == '':
        return jsonify({"error": "No file selected for uploading"}), 400
        
    if file:
        filename = secure_filename(file.filename)
        import time
        unique_filename = f"{int(time.time())}_{filename}"
        
        case_upload_dir = os.path.join(app.config['UPLOAD_FOLDER'], str(case_id))
        file_path = os.path.join(case_upload_dir, unique_filename)
        relative_path = f"{case_id}/{unique_filename}"
        save_uploaded_file(file, relative_path, file_path)
        file_type = get_file_type(filename)
        
        try:
            conn = get_db_connection()
            cursor = conn.cursor()
            cursor.execute("""
                INSERT INTO case_files (case_id, file_name, file_path, file_type, uploaded_by, category) 
                VALUES (%s, %s, %s, %s, %s, %s) RETURNING file_id, uploaded_at;
            """, (case_id, filename, relative_path, file_type, g.current_user['user_id'], category))
            file_id, uploaded_at = cursor.fetchone()
            conn.commit()
            cursor.close()
            conn.close()
            
            return jsonify({
                "message": "File uploaded successfully!",
                "file": {
                    "file_id": file_id,
                    "case_id": case_id,
                    "file_name": filename,
                    "file_type": file_type,
                    "category": category,
                    "uploaded_at": uploaded_at.isoformat() if uploaded_at else None
                }
            }), 201
        except Exception as e:
            try:
                delete_stored_file(relative_path, file_path)
            except Exception:
                pass
            return jsonify({"error": str(e)}), 500

@app.route('/api/cases/<int:case_id>/files', methods=['GET'])
@token_required
def get_case_files(case_id):
    try:
        conn = get_db_connection()
        import psycopg2.extras
        cursor = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
        cursor.execute("""
            SELECT cf.*, u.full_name as uploader_name 
            FROM case_files cf
            LEFT JOIN users u ON cf.uploaded_by = u.user_id
            WHERE cf.case_id = %s
            ORDER BY cf.uploaded_at DESC;
        """, (case_id,))
        files = cursor.fetchall()
        cursor.close()
        conn.close()
        return jsonify(files), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route('/api/cases/<int:case_id>/details', methods=['GET'])
@token_required
def get_case_details(case_id):
    try:
        conn = get_db_connection()
        import psycopg2.extras
        cursor = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
        
        cursor.execute("""
            SELECT c.*, cl.full_name as client_name 
            FROM cases c 
            JOIN clients cl ON c.client_id = cl.client_id 
            WHERE c.case_id = %s;
        """, (case_id,))
        case_info = cursor.fetchone()
        
        if not case_info:
            cursor.close()
            conn.close()
            return jsonify({"error": "Case not found"}), 404
            
        cursor.close()
        conn.close()
        return jsonify(case_info), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route('/api/files/<int:file_id>', methods=['GET'])
@token_required
def serve_case_file(file_id):
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT file_path, file_name FROM case_files WHERE file_id = %s;", (file_id,))
        record = cursor.fetchone()
        cursor.close()
        conn.close()
        
        if not record:
            return jsonify({"error": "File not found"}), 404
            
        relative_path, original_filename = record
        if is_cloud_storage_enabled():
            data, content_type = fetch_cloud_file(relative_path)
            if data is not None:
                return Response(
                    data,
                    mimetype=content_type,
                    headers={"Content-Disposition": f'inline; filename="{original_filename}"'}
                )
        folder_id, saved_filename = relative_path.split('/', 1)
        directory = os.path.join(app.config['UPLOAD_FOLDER'], folder_id)
        
        return send_from_directory(
            directory, 
            saved_filename, 
            download_name=original_filename,
            as_attachment=False
        )
    except Exception as e:
        return jsonify({"error": str(e)}), 500

# --- NOTE ACTIONS & CALENDAR EVENTS ---

@app.route('/api/notes/<int:note_id>', methods=['PUT'])
@token_required
def edit_case_note(note_id):
    data = request.json
    note_text = data.get('note_text')
    
    if not note_text:
        return jsonify({"error": "Note text is required"}), 400
        
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("UPDATE case_notes SET note_text = %s WHERE note_id = %s;", (note_text, note_id))
        conn.commit()
        cursor.close()
        conn.close()
        return jsonify({"message": "Note updated successfully!"}), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route('/api/notes/<int:note_id>', methods=['DELETE'])
@token_required
def delete_case_note(note_id):
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("DELETE FROM case_notes WHERE note_id = %s;", (note_id,))
        conn.commit()
        cursor.close()
        conn.close()
        return jsonify({"message": "Note deleted successfully!"}), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route('/api/calendar/events', methods=['GET'])
@token_required
def get_calendar_events():
    try:
        conn = get_db_connection()
        import psycopg2.extras
        cursor = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
        
        # 1. Fetch hearings
        cursor.execute("""
            SELECT h.hearing_date as event_date, 
                   'hearing' as event_type, 
                   c.case_title,
                   h.purpose,
                   c.case_id,
                   'Hearing: ' || c.case_title || ' (' || COALESCE(h.purpose, 'General') || ')' as title
            FROM hearings h
            JOIN cases c ON h.case_id = c.case_id;
        """)
        hearings = cursor.fetchall()
        
        # 2. Fetch tasks
        cursor.execute("""
            SELECT t.task_id,
                   t.status,
                   t.due_date as event_date, 
                   'task' as event_type, 
                   c.case_title,
                   t.title as purpose,
                   c.case_id,
                   'Task: ' || t.title || ' (Case: ' || c.case_title || ')' as title
            FROM tasks t
            JOIN cases c ON t.case_id = c.case_id;
        """)
        tasks = cursor.fetchall()
        
        # 3. Fetch cases filed dates
        cursor.execute("""
            SELECT filed_date as event_date, 
                   'case_filed' as event_type, 
                   case_title,
                   'Case Filed' as purpose,
                   case_id,
                   'Case Filed: ' || case_title as title
            FROM cases
            WHERE filed_date IS NOT NULL;
        """)
        cases_filed = cursor.fetchall()
        
        cursor.close()
        conn.close()
        
        events = []
        for e in hearings + tasks + cases_filed:
            events.append({
                "date": e["event_date"].isoformat() if e["event_date"] else None,
                "type": e["event_type"],
                "case_title": e["case_title"],
                "purpose": e["purpose"],
                "case_id": e["case_id"],
                "title": e["title"],
                "task_id": e.get("task_id"),
                "status": e.get("status")
            })
            
        return jsonify(events), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route('/api/cases/<int:case_id>/hearings', methods=['POST'])
@token_required
def add_case_hearing(case_id):
    data = request.json
    hearing_date = data.get('hearing_date')
    purpose = data.get('purpose', '')
    
    if not hearing_date:
        return jsonify({"error": "Hearing date is required"}), 400
        
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        
        # 1. Insert hearing
        cursor.execute(
            "INSERT INTO hearings (case_id, hearing_date, purpose) VALUES (%s, %s, %s) RETURNING hearing_id;",
            (case_id, hearing_date, purpose)
        )
        hearing_id = cursor.fetchone()[0]
        
        # 2. Query lead attorney ID to assign tasks to
        cursor.execute("SELECT lead_attorney_id FROM cases WHERE case_id = %s;", (case_id,))
        case_row = cursor.fetchone()
        lead_attorney_id = case_row[0] if case_row else None
        
        assigned_by = g.current_user['user_id']
        assigned_to = lead_attorney_id if lead_attorney_id else assigned_by
        
        # 3. Calculate relative due dates
        try:
            h_dateObj = datetime.datetime.strptime(hearing_date.split('T')[0], "%Y-%m-%d").date()
        except:
            h_dateObj = datetime.date.fromisoformat(hearing_date.split('T')[0])
            
        due_date_3 = (h_dateObj - datetime.timedelta(days=3)).isoformat()
        due_date_2 = (h_dateObj - datetime.timedelta(days=2)).isoformat()
        due_date_1 = (h_dateObj - datetime.timedelta(days=1)).isoformat()
        
        # 4. Insert 3 default pre-hearing checklist tasks
        cursor.execute(
            "INSERT INTO tasks (case_id, assigned_by, assigned_to, title, due_date, status) VALUES (%s, %s, %s, %s, %s, 'Pending');",
            (case_id, assigned_by, assigned_to, 'Review case pleadings and facts summary', due_date_3)
        )
        cursor.execute(
            "INSERT INTO tasks (case_id, assigned_by, assigned_to, title, due_date, status) VALUES (%s, %s, %s, %s, %s, 'Pending');",
            (case_id, assigned_by, assigned_to, 'Coordinate exhibit files and evidence documents', due_date_2)
        )
        cursor.execute(
            "INSERT INTO tasks (case_id, assigned_by, assigned_to, title, due_date, status) VALUES (%s, %s, %s, %s, %s, 'Pending');",
            (case_id, assigned_by, assigned_to, 'Conduct pre-hearing consultation with client', due_date_1)
        )
        
        conn.commit()
        cursor.close()
        conn.close()
        return jsonify({"message": "Hearing date added and preparatory checklist seeded successfully!", "hearing_id": hearing_id}), 201
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route('/api/cases/<int:case_id>/tasks', methods=['GET'])
@token_required
def get_case_tasks(case_id):
    try:
        conn = get_db_connection()
        import psycopg2.extras
        cursor = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
        cursor.execute("""
            SELECT t.*, u.full_name as assignee_name 
            FROM tasks t
            LEFT JOIN users u ON t.assigned_to = u.user_id
            WHERE t.case_id = %s
            ORDER BY t.due_date ASC;
        """, (case_id,))
        tasks = cursor.fetchall()
        cursor.close()
        conn.close()
        return jsonify(tasks), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route('/api/cases/<int:case_id>/tasks', methods=['POST'])
@token_required
def add_case_task(case_id):
    data = request.json
    title = data.get('title')
    due_date = data.get('due_date')
    assigned_to = data.get('assigned_to')
    
    if not title or not due_date:
        return jsonify({"error": "Title and due date are required"}), 400
        
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        ass_by = g.current_user['user_id']
        ass_to = assigned_to if assigned_to else ass_by
        
        cursor.execute(
            "INSERT INTO tasks (case_id, assigned_by, assigned_to, title, due_date, status) VALUES (%s, %s, %s, %s, %s, 'Pending') RETURNING task_id;",
            (case_id, ass_by, ass_to, title, due_date)
        )
        task_id = cursor.fetchone()[0]
        conn.commit()
        cursor.close()
        conn.close()
        return jsonify({"message": "Task added successfully!", "task_id": task_id}), 201
    except Exception as e:
        return jsonify({"error": str(e)}), 500

# --- CRM UPGRADES & WORK ALLOCATION ROUTES ---

@app.route('/api/dashboard/stats', methods=['GET'])
@token_required
def get_dashboard_stats():
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        
        # 1. Active Cases Count
        cursor.execute("SELECT COUNT(*) FROM cases WHERE case_status = 'Active' OR case_status IS NULL;")
        active_cases = cursor.fetchone()[0]
        
        # 2. Total Clients Count
        cursor.execute("SELECT COUNT(*) FROM clients;")
        clients_count = cursor.fetchone()[0]
        
        # 3. Upcoming Hearings Count (scheduled today or in the future)
        cursor.execute("SELECT COUNT(*) FROM hearings WHERE hearing_date >= CURRENT_DATE;")
        upcoming_hearings = cursor.fetchone()[0]
        
        # 4. Pending Tasks Count
        cursor.execute("SELECT COUNT(*) FROM tasks WHERE status = 'Pending';")
        pending_tasks = cursor.fetchone()[0]
        
        cursor.close()
        conn.close()
        
        return jsonify({
            "active_cases": active_cases,
            "total_clients": clients_count,
            "upcoming_hearings": upcoming_hearings,
            "pending_tasks": pending_tasks
        }), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route('/api/users', methods=['GET'])
@token_required
def get_users_directory():
    try:
        conn = get_db_connection()
        import psycopg2.extras
        cursor = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
        
        query = """
            SELECT u.user_id, u.full_name, u.email, u.role, u.phone,
                   (SELECT COUNT(*) FROM cases WHERE lead_attorney_id = u.user_id AND (case_status = 'Active' OR case_status IS NULL)) as active_cases_count,
                   (SELECT COUNT(*) FROM tasks WHERE assigned_to = u.user_id AND status = 'Pending') as pending_tasks_count
            FROM users u
            ORDER BY u.full_name;
        """
        cursor.execute(query)
        users = cursor.fetchall()
        cursor.close()
        conn.close()
        return jsonify(users), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route('/api/cases/<int:case_id>/assign', methods=['PUT'])
@token_required
def assign_case_attorney(case_id):
    data = request.json
    lead_attorney_id = data.get('lead_attorney_id')
    
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        att_id = lead_attorney_id if lead_attorney_id else None
        cursor.execute("UPDATE cases SET lead_attorney_id = %s WHERE case_id = %s;", (att_id, case_id))
        conn.commit()
        cursor.close()
        conn.close()
        return jsonify({"message": "Lead attorney assigned successfully!"}), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route('/api/cases/<int:case_id>/status', methods=['PUT'])
@token_required
def update_case_status(case_id):
    data = request.json
    status = data.get('case_status')
    
    if not status:
        return jsonify({"error": "Status is required"}), 400
        
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("UPDATE cases SET case_status = %s WHERE case_id = %s;", (status, case_id))
        conn.commit()
        cursor.close()
        conn.close()
        return jsonify({"message": f"Case status updated to {status}!"}), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route('/api/tasks/<int:task_id>/status', methods=['PUT'])
@token_required
def update_task_status(task_id):
    data = request.json
    status = data.get('status')
    
    if not status or status not in ['Pending', 'Completed']:
        return jsonify({"error": "Status must be 'Pending' or 'Completed'"}), 400
        
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("UPDATE tasks SET status = %s WHERE task_id = %s;", (status, task_id))
        conn.commit()
        cursor.close()
        conn.close()
        return jsonify({"message": f"Task status updated to {status}!"}), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500


# --- CRM ADDITIONS: CASES PROCEDURAL STAGES, BILLING, & EXPENSES ---

@app.route('/api/cases/<int:case_id>/stage', methods=['PUT'])
@token_required
def update_case_stage(case_id):
    data = request.json
    stage = data.get('current_stage')
    
    if not stage:
        return jsonify({"error": "Stage name is required"}), 400
        
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("UPDATE cases SET current_stage = %s WHERE case_id = %s;", (stage, case_id))
        conn.commit()
        cursor.close()
        conn.close()
        return jsonify({"message": f"Case stage updated to {stage}!"}), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route('/api/cases/<int:case_id>/payment-status', methods=['PUT'])
@token_required
def update_case_payment_status(case_id):
    data = request.json
    status = data.get('payment_status')
    
    if not status or status not in ['Pending', 'Paid']:
        return jsonify({"error": "Payment status must be 'Pending' or 'Paid'"}), 400
        
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("UPDATE cases SET payment_status = %s WHERE case_id = %s;", (status, case_id))
        conn.commit()
        cursor.close()
        conn.close()
        return jsonify({"message": f"Case payment status updated to {status}!"}), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route('/api/cases/<int:case_id>/billing', methods=['GET'])
@token_required
def get_case_billing(case_id):
    try:
        conn = get_db_connection()
        import psycopg2.extras
        cursor = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
        cursor.execute("""
            SELECT cb.*, u.full_name as billed_by_name 
            FROM case_billing cb
            LEFT JOIN users u ON cb.billed_by = u.user_id
            WHERE cb.case_id = %s
            ORDER BY cb.created_at DESC;
        """, (case_id,))
        items = cursor.fetchall()
        
        # Calculate total billing
        total = sum(float(item['rate']) * float(item['hours']) for item in items)
        
        cursor.close()
        conn.close()
        return jsonify({"items": items, "total": total}), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route('/api/cases/<int:case_id>/billing', methods=['POST'])
@token_required
def add_case_billing(case_id):
    data = request.json
    description = data.get('description')
    amount = data.get('amount')
    rate = data.get('rate')
    hours = data.get('hours')
    billed_by = data.get('billed_by')
    
    if not description:
        return jsonify({"error": "Description is required"}), 400
        
    if amount is None:
        if rate is not None and hours is not None:
            amount = float(rate) * float(hours)
        else:
            return jsonify({"error": "Amount (or rate and hours) is required"}), 400
        
    try:
        if not billed_by:
            billed_by = g.current_user['user_id']
            
        conn = get_db_connection()
        cursor = conn.cursor()
        
        cursor.execute("SELECT full_name FROM users WHERE user_id = %s;", (int(billed_by),))
        user_row = cursor.fetchone()
        lawyer_name = user_row[0] if user_row else g.current_user['full_name']
        
        cursor.execute("""
            INSERT INTO case_billing (case_id, description, rate, hours, billed_by) 
            VALUES (%s, %s, %s, 1.0, %s) RETURNING billing_id, created_at;
        """, (case_id, description, amount, billed_by))
        billing_id, created_at = cursor.fetchone()
        conn.commit()
        cursor.close()
        conn.close()
        
        return jsonify({
            "message": "Billing entry added successfully!",
            "billing_item": {
                "billing_id": billing_id,
                "case_id": case_id,
                "description": description,
                "rate": float(amount),
                "hours": 1.0,
                "billed_by_name": lawyer_name,
                "created_at": created_at.isoformat()
            }
        }), 201
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route('/api/billing/<int:billing_id>', methods=['DELETE'])
@token_required
def delete_case_billing(billing_id):
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("DELETE FROM case_billing WHERE billing_id = %s;", (billing_id,))
        conn.commit()
        cursor.close()
        conn.close()
        return jsonify({"message": "Billing entry deleted successfully!"}), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route('/api/cases/<int:case_id>/expenses', methods=['GET'])
@token_required
def get_case_expenses(case_id):
    try:
        conn = get_db_connection()
        import psycopg2.extras
        cursor = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
        cursor.execute("""
            SELECT * FROM case_expenses 
            WHERE case_id = %s 
            ORDER BY incurred_date DESC, created_at DESC;
        """, (case_id,))
        items = cursor.fetchall()
        
        # Calculate total expenses
        total = sum(float(item['amount']) for item in items)
        
        # Convert date objects to strings
        for item in items:
            if item.get('incurred_date'):
                item['incurred_date'] = item['incurred_date'].isoformat()
                
        cursor.close()
        conn.close()
        return jsonify({"items": items, "total": total}), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route('/api/cases/<int:case_id>/expenses', methods=['POST'])
@token_required
def add_case_expense(case_id):
    data = request.json
    description = data.get('description')
    amount = data.get('amount')
    incurred_date = data.get('incurred_date')
    
    if not description or not amount:
        return jsonify({"error": "Description and amount are required"}), 400
        
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        
        if incurred_date:
            cursor.execute("""
                INSERT INTO case_expenses (case_id, description, amount, incurred_date) 
                VALUES (%s, %s, %s, %s) RETURNING expense_id, incurred_date, created_at;
            """, (case_id, description, amount, incurred_date))
        else:
            cursor.execute("""
                INSERT INTO case_expenses (case_id, description, amount) 
                VALUES (%s, %s, %s) RETURNING expense_id, incurred_date, created_at;
            """, (case_id, description, amount))
            
        expense_id, inc_date, created_at = cursor.fetchone()
        conn.commit()
        cursor.close()
        conn.close()
        
        return jsonify({
            "message": "Expense record logged successfully!",
            "expense_item": {
                "expense_id": expense_id,
                "case_id": case_id,
                "description": description,
                "amount": float(amount),
                "incurred_date": inc_date.isoformat(),
                "created_at": created_at.isoformat()
            }
        }), 201
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route('/api/expenses/<int:expense_id>', methods=['DELETE'])
@token_required
def delete_case_expense(expense_id):
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("DELETE FROM case_expenses WHERE expense_id = %s;", (expense_id,))
        conn.commit()
        cursor.close()
        conn.close()
        return jsonify({"message": "Expense entry deleted successfully!"}), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route('/api/cases/<int:case_id>/opposing-counsel', methods=['PUT'])
@token_required
def update_opposing_counsel(case_id):
    data = request.json
    opp_name = data.get('opposing_counsel_name')
    opp_phone = data.get('opposing_counsel_phone')
    opp_email = data.get('opposing_counsel_email')
    opp_firm = data.get('opposing_counsel_firm')
    opp_notes = data.get('opposing_notes')
    
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("""
            UPDATE cases 
            SET opposing_counsel_name = %s,
                opposing_counsel_phone = %s,
                opposing_counsel_email = %s,
                opposing_counsel_firm = %s,
                opposing_notes = %s
            WHERE case_id = %s;
        """, (opp_name, opp_phone, opp_email, opp_firm, opp_notes, case_id))
        conn.commit()
        cursor.close()
        conn.close()
        return jsonify({"message": "Opposing counsel details updated successfully!"}), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route('/api/dashboard/analytics', methods=['GET'])
@token_required
def get_dashboard_analytics():
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        
        # 1. Matter Stages Breakdown
        cursor.execute("""
            SELECT COALESCE(current_stage, 'Filing') as stage, COUNT(*) as count 
            FROM cases 
            GROUP BY COALESCE(current_stage, 'Filing');
        """)
        stage_rows = cursor.fetchall()
        
        standard_stages = ['Filing', 'Admission', 'Notice', 'Pleadings', 'Evidence', 'Arguments', 'Judgment']
        stages_breakdown = {stage: 0 for stage in standard_stages}
        for row in stage_rows:
            stage_name = row[0]
            stage_count = row[1]
            if stage_name in stages_breakdown:
                stages_breakdown[stage_name] = stage_count
            else:
                stages_breakdown['Filing'] += stage_count
                
        # 2. Financial Collections Analysis
        cursor.execute("""
            SELECT 
                COALESCE(c.payment_status, 'Pending') as payment_status,
                COALESCE(
                    (SELECT SUM(cb.rate * cb.hours) FROM case_billing cb JOIN cases ca ON cb.case_id = ca.case_id WHERE ca.client_id = c.client_id), 0
                ) + COALESCE(
                    (SELECT SUM(ce.amount) FROM case_expenses ce JOIN cases ca ON ce.case_id = ca.case_id WHERE ca.client_id = c.client_id), 0
                ) AS balance
            FROM clients c;
        """)
        client_rows = cursor.fetchall()
        
        total_outstanding = 0.0
        total_settled = 0.0
        
        for row in client_rows:
            status = row[0]
            balance = float(row[1])
            if status == 'Paid':
                total_settled += balance
            else:
                total_outstanding += balance
                
        total_collections = total_settled + total_outstanding
        settle_percentage = round((total_settled / total_collections * 100), 1) if total_collections > 0 else 100.0
        
        cursor.close()
        conn.close()
        
        return jsonify({
            "stages_breakdown": stages_breakdown,
            "billing_summary": {
                "total_outstanding": total_outstanding,
                "total_settled": total_settled,
                "settle_percentage": settle_percentage
            }
        }), 200
        
    except Exception as e:
        return jsonify({"error": str(e)}), 500





@app.route('/api/client-portal/<string:access_token>', methods=['GET'])
def get_client_portal_data(access_token):
    try:
        conn = get_db_connection()
        import psycopg2.extras
        cursor = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
        
        cursor.execute("SELECT * FROM clients WHERE portal_token = %s;", (access_token,))
        client = cursor.fetchone()
        
        if not client:
            cursor.close()
            conn.close()
            return jsonify({"error": "Invalid or expired client portal link"}), 404
            
        client_id = client['client_id']
        
        cursor.execute("""
            SELECT c.*, u.full_name as lead_attorney_name 
            FROM cases c
            LEFT JOIN users u ON c.lead_attorney_id = u.user_id
            WHERE c.client_id = %s
            ORDER BY c.case_id DESC;
        """, (client_id,))
        cases = cursor.fetchall()
        
        cursor.execute("""
            SELECT h.*, c.case_title
            FROM hearings h
            JOIN cases c ON h.case_id = c.case_id
            WHERE c.client_id = %s AND h.hearing_date >= CURRENT_DATE
            ORDER BY h.hearing_date ASC;
        """, (client_id,))
        hearings = cursor.fetchall()
        
        cursor.execute("""
            SELECT 
                COALESCE((SELECT SUM(cb.rate * cb.hours) FROM case_billing cb JOIN cases ca ON cb.case_id = ca.case_id WHERE ca.client_id = %s), 0) as total_fees,
                COALESCE((SELECT SUM(ce.amount) FROM case_expenses ce JOIN cases ca ON ce.case_id = ca.case_id WHERE ca.client_id = %s), 0) as total_expenses;
        """, (client_id, client_id))
        financials = cursor.fetchone()
        
        cursor.close()
        conn.close()
        
        return jsonify({
            "client": {
                "client_id": client["client_id"],
                "full_name": client["full_name"],
                "email": client["email"],
                "contact_number": client["contact_number"],
                "payment_status": client.get("payment_status", "Unpaid")
            },
            "cases": cases,
            "upcoming_hearings": hearings,
            "financials": financials
        }), 200

    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route('/api/clients/<int:client_id>/portal-link', methods=['GET'])
@token_required
def get_client_portal_link(client_id):
    try:
        import secrets
        conn = get_db_connection()
        import psycopg2.extras
        cursor = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
        cursor.execute("SELECT portal_token FROM clients WHERE client_id = %s;", (client_id,))
        row = cursor.fetchone()
        
        if not row:
            cursor.close()
            conn.close()
            return jsonify({"error": "Client not found"}), 404
            
        token = row['portal_token']
        if not token:
            token = secrets.token_hex(16)
            cursor.execute("UPDATE clients SET portal_token = %s WHERE client_id = %s;", (token, client_id))
            conn.commit()
            
        cursor.close()
        conn.close()
        return jsonify({"portal_token": token}), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500




# --- CASE STRATEGY & SOLVER MODULE ROUTES ---

@app.route('/api/cases/<int:case_id>/strategy', methods=['GET'])
@token_required
def get_case_strategy(case_id):
    try:
        conn = get_db_connection()
        import psycopg2.extras
        cursor = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
        cursor.execute("SELECT * FROM case_strategies WHERE case_id = %s;", (case_id,))
        strategy = cursor.fetchone()
        cursor.close()
        conn.close()
        
        if not strategy:
            return jsonify({
                "case_id": case_id,
                "theory_of_case": "",
                "key_arguments": "",
                "weaknesses_risks": "",
                "applicable_sections": "",
                "ai_argument_summary": ""
            }), 200
            
        return jsonify(strategy), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route('/api/cases/<int:case_id>/strategy', methods=['PUT'])
@token_required
def update_case_strategy(case_id):
    data = request.json
    theory = data.get('theory_of_case', '')
    arguments = data.get('key_arguments', '')
    weaknesses = data.get('weaknesses_risks', '')
    sections = data.get('applicable_sections', '')
    ai_summary = data.get('ai_argument_summary', '')
    
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        query = """
            INSERT INTO case_strategies (case_id, theory_of_case, key_arguments, weaknesses_risks, applicable_sections, ai_argument_summary, updated_at)
            VALUES (%s, %s, %s, %s, %s, %s, CURRENT_TIMESTAMP)
            ON CONFLICT (case_id) 
            DO UPDATE SET 
                theory_of_case = EXCLUDED.theory_of_case,
                key_arguments = EXCLUDED.key_arguments,
                weaknesses_risks = EXCLUDED.weaknesses_risks,
                applicable_sections = EXCLUDED.applicable_sections,
                ai_argument_summary = EXCLUDED.ai_argument_summary,
                updated_at = CURRENT_TIMESTAMP;
        """
        cursor.execute(query, (case_id, theory, arguments, weaknesses, sections, ai_summary))
        conn.commit()
        cursor.close()
        conn.close()
        return jsonify({"message": "Case strategy updated successfully!"}), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route('/api/cases/<int:case_id>/strategy/generate', methods=['POST'])
@token_required
def generate_case_strategy(case_id):
    try:
        conn = get_db_connection()
        import psycopg2.extras
        cursor = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
        
        cursor.execute("SELECT c.*, cl.full_name as client_name FROM cases c JOIN clients cl ON c.client_id = cl.client_id WHERE c.case_id = %s;", (case_id,))
        case_info = cursor.fetchone()
        
        cursor.execute("SELECT * FROM case_strategies WHERE case_id = %s;", (case_id,))
        strat_info = cursor.fetchone()
        
        cursor.execute("SELECT * FROM case_precedents WHERE case_id = %s;", (case_id,))
        precedents = cursor.fetchall()
        
        cursor.execute("SELECT * FROM case_chronology WHERE case_id = %s ORDER BY event_date ASC;", (case_id,))
        chronology = cursor.fetchall()

        cursor.close()
        conn.close()
        
        if not case_info:
            return jsonify({"error": "Case not found"}), 404
            
        case_title = case_info.get('case_title', 'Legal Case')
        court_name = case_info.get('court_name', 'Hon\'ble Court')
        cnr_num = case_info.get('cnr_number', 'N/A')
        desc = case_info.get('description') or 'Standard legal proceeding'
        
        # Build intelligent legal strategy outline
        theory = (strat_info.get('theory_of_case') if strat_info and strat_info.get('theory_of_case') else 
                 f"The primary legal defense for {case_title} relies on establishing lack of intent/mens rea, procedural non-compliance, and highlighting key evidentiary gaps.")
        
        args_list = (strat_info.get('key_arguments') if strat_info and strat_info.get('key_arguments') else 
                     f"1. Maintain that the burden of proof rests strictly on the opposing side.\n2. Challenge admissibility of unverified digital or hearsay evidence under relevant statutory sections.\n3. Rely on established judicial precedents safeguarding due process before {court_name}.")
        
        weak_list = (strat_info.get('weaknesses_risks') if strat_info and strat_info.get('weaknesses_risks') else 
                     "1. Potential delayed presentation of documentary evidence.\n2. Inconsistency in witness statements during preliminary proceedings.")
        
        sec_list = (strat_info.get('applicable_sections') if strat_info and strat_info.get('applicable_sections') else 
                    "BNS / IPC relevant sections, Evidence Act provisions, Civil Procedure Code / CrPC / BNSS compliance guidelines.")

        prec_summary = ""
        if precedents:
            prec_summary = "\n\nKEY PRECEDENTS RELIED UPON:\n" + "\n".join([f"- {p['title']} ({p.get('citation', '')}): {p.get('ratio_decidendi', '')}" for p in precedents])
            
        ai_outline = f"=== STRATEGIC CASE RESOLUTION PLAN ===\nCase: {case_title} (CNR: {cnr_num})\nCourt: {court_name}\n\n1. CORE LEGAL THEORY:\n{theory}\n\n2. PRIMARY ARGUMENT SUBMISSIONS:\n{args_list}\n\n3. RISK MITIGATION & DEFENSE STRATEGY:\n{weak_list}\n\n4. APPLICABLE STATUTORY SECTIONS:\n{sec_list}{prec_summary}\n\n5. ADVOCATE ACTION STEPS:\n- File formal list of reliance documents.\n- Prepare cross-examination targeted at material witnesses.\n- Submit written synopsis of arguments citing binding Supreme Court / High Court decisions."

        # Auto-update the generated AI summary back to the case strategy table
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO case_strategies (case_id, theory_of_case, key_arguments, weaknesses_risks, applicable_sections, ai_argument_summary, updated_at)
            VALUES (%s, %s, %s, %s, %s, %s, CURRENT_TIMESTAMP)
            ON CONFLICT (case_id) 
            DO UPDATE SET 
                theory_of_case = COALESCE(NULLIF(EXCLUDED.theory_of_case, ''), case_strategies.theory_of_case),
                key_arguments = COALESCE(NULLIF(EXCLUDED.key_arguments, ''), case_strategies.key_arguments),
                weaknesses_risks = COALESCE(NULLIF(EXCLUDED.weaknesses_risks, ''), case_strategies.weaknesses_risks),
                applicable_sections = COALESCE(NULLIF(EXCLUDED.applicable_sections, ''), case_strategies.applicable_sections),
                ai_argument_summary = EXCLUDED.ai_argument_summary,
                updated_at = CURRENT_TIMESTAMP;
        """, (case_id, theory, args_list, weak_list, sec_list, ai_outline))
        conn.commit()
        cursor.close()
        conn.close()

        return jsonify({
            "message": "Legal Strategy & Argument Outline Generated!",
            "ai_argument_summary": ai_outline,
            "theory_of_case": theory,
            "key_arguments": args_list,
            "weaknesses_risks": weak_list,
            "applicable_sections": sec_list
        }), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500

# Precedents Routes
@app.route('/api/cases/<int:case_id>/precedents', methods=['GET'])
@token_required
def get_case_precedents(case_id):
    try:
        conn = get_db_connection()
        import psycopg2.extras
        cursor = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
        cursor.execute("SELECT * FROM case_precedents WHERE case_id = %s ORDER BY precedent_id DESC;", (case_id,))
        precedents = cursor.fetchall()
        cursor.close()
        conn.close()
        return jsonify(precedents), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route('/api/cases/<int:case_id>/precedents', methods=['POST'])
@token_required
def add_case_precedent(case_id):
    data = request.json
    title = data.get('title')
    citation = data.get('citation', '')
    court = data.get('court', '')
    ratio = data.get('ratio_decidendi', '')
    relevance = data.get('relevance', '')
    favorability = data.get('favorability', 'Favorable')
    
    if not title:
        return jsonify({"error": "Precedent title / case name is required"}), 400
        
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO case_precedents (case_id, title, citation, court, ratio_decidendi, relevance, favorability)
            VALUES (%s, %s, %s, %s, %s, %s, %s) RETURNING precedent_id, created_at;
        """, (case_id, title, citation, court, ratio, relevance, favorability))
        prec_id, created_at = cursor.fetchone()
        conn.commit()
        cursor.close()
        conn.close()
        return jsonify({
            "message": "Precedent added successfully!",
            "precedent_id": prec_id,
            "created_at": created_at.isoformat() if created_at else None
        }), 201
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route('/api/precedents/<int:precedent_id>', methods=['DELETE'])
@token_required
def delete_case_precedent(precedent_id):
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("DELETE FROM case_precedents WHERE precedent_id = %s;", (precedent_id,))
        conn.commit()
        cursor.close()
        conn.close()
        return jsonify({"message": "Precedent removed successfully!"}), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500

# Chronology Routes
@app.route('/api/cases/<int:case_id>/chronology', methods=['GET'])
@token_required
def get_case_chronology(case_id):
    try:
        conn = get_db_connection()
        import psycopg2.extras
        cursor = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
        cursor.execute("SELECT * FROM case_chronology WHERE case_id = %s ORDER BY event_date ASC, chronology_id ASC;", (case_id,))
        chronology = cursor.fetchall()
        cursor.close()
        conn.close()
        return jsonify(chronology), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route('/api/cases/<int:case_id>/chronology', methods=['POST'])
@token_required
def add_case_chronology(case_id):
    data = request.json
    event_date = data.get('event_date')
    event_title = data.get('event_title')
    description = data.get('description', '')
    exhibit_ref = data.get('exhibit_ref', '')
    witness_ref = data.get('witness_ref', '')
    is_disputed = data.get('is_disputed', False)
    
    if not event_title:
        return jsonify({"error": "Event title is required"}), 400
        
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO case_chronology (case_id, event_date, event_title, description, exhibit_ref, witness_ref, is_disputed)
            VALUES (%s, %s, %s, %s, %s, %s, %s) RETURNING chronology_id;
        """, (case_id, event_date if event_date else None, event_title, description, exhibit_ref, witness_ref, is_disputed))
        chron_id = cursor.fetchone()[0]
        conn.commit()
        cursor.close()
        conn.close()
        return jsonify({"message": "Chronology event added!", "chronology_id": chron_id}), 201
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route('/api/chronology/<int:chronology_id>', methods=['DELETE'])
@token_required
def delete_case_chronology(chronology_id):
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("DELETE FROM case_chronology WHERE chronology_id = %s;", (chronology_id,))
        conn.commit()
        cursor.close()
        conn.close()
        return jsonify({"message": "Chronology event deleted!"}), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500

# Witness & Cross Examination Routes
@app.route('/api/cases/<int:case_id>/witnesses', methods=['GET'])
@token_required
def get_case_witnesses(case_id):
    try:
        conn = get_db_connection()
        import psycopg2.extras
        cursor = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
        cursor.execute("SELECT * FROM case_witnesses WHERE case_id = %s ORDER BY witness_id DESC;", (case_id,))
        witnesses = cursor.fetchall()
        cursor.close()
        conn.close()
        return jsonify(witnesses), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route('/api/cases/<int:case_id>/witnesses', methods=['POST'])
@token_required
def add_case_witness(case_id):
    data = request.json
    witness_name = data.get('witness_name')
    witness_type = data.get('witness_type', 'Prosecution')
    key_testimony = data.get('key_testimony', '')
    cross_questions = data.get('cross_examination_questions', '')
    
    if not witness_name:
        return jsonify({"error": "Witness name is required"}), 400
        
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO case_witnesses (case_id, witness_name, witness_type, key_testimony, cross_examination_questions)
            VALUES (%s, %s, %s, %s, %s) RETURNING witness_id;
        """, (case_id, witness_name, witness_type, key_testimony, cross_questions))
        w_id = cursor.fetchone()[0]
        conn.commit()
        cursor.close()
        conn.close()
        return jsonify({"message": "Witness added!", "witness_id": w_id}), 201
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route('/api/witnesses/<int:witness_id>', methods=['DELETE'])
@token_required
def delete_case_witness(witness_id):
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("DELETE FROM case_witnesses WHERE witness_id = %s;", (witness_id,))
        conn.commit()
        cursor.close()
        conn.close()
        return jsonify({"message": "Witness deleted!"}), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500


# --- OFFICIAL E-COURTS JUDGMENTS & LANDMARK PRECEDENTS SEARCH ---

def fetch_live_kanoon_judgments(query, max_results=10):
    if not query:
        return []
    import requests
    import urllib.parse
    import re
    url = f"https://indiankanoon.org/search/?formInput={urllib.parse.quote(query)}"
    headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
        'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
        'Accept-Language': 'en-US,en;q=0.9'
    }
    try:
        res = requests.get(url, headers=headers, timeout=8)
        if res.status_code != 200:
            return []
        html = res.text
    except Exception as e:
        print("Live legal search error:", e)
        return []

    results = []
    articles = re.findall(r'<article class="result".*?</article>', html, re.DOTALL)
    for index, art in enumerate(articles, 1):
        title_match = re.search(r'<h4 class="result_title">\s*<a href="([^"]+)">(.*?)</a>', art, re.DOTALL)
        headline_match = re.search(r'<div class="headline">(.*?)</div>', art, re.DOTALL)
        
        if title_match:
            fragment_url = title_match.group(1)
            raw_title = title_match.group(2)
            clean_title = re.sub(r'<.*?>', '', raw_title).strip()
            clean_title = clean_title.replace('&nbsp;', ' ').replace('&quot;', '"').replace('&#39;', "'")
            
            doc_id_match = re.search(r'/(\d+)/', fragment_url)
            doc_id = doc_id_match.group(1) if doc_id_match else str(index)
            full_doc_url = f"https://indiankanoon.org/doc/{doc_id}/"
            
            clean_headline = ""
            if headline_match:
                clean_headline = re.sub(r'<.*?>', '', headline_match.group(1)).strip()
                clean_headline = re.sub(r'\s+', ' ', clean_headline)
                clean_headline = clean_headline.replace('&nbsp;', ' ').replace('&quot;', '"').replace('&#39;', "'")
            
            court = "Supreme Court of India" if ("Supreme Court" in clean_title or "vs The State" in clean_title) else "High Court / Tribunal"
            year = "Recent Ruling"
            year_match = re.search(r'\b(19\d\d|20\d\d)\b', clean_title)
            if year_match:
                year = year_match.group(1)
                
            results.append({
                'landmark_id': f"live_{doc_id}",
                'title': clean_title,
                'citation': f"IK Doc #{doc_id}",
                'court': court,
                'year': year,
                'category': 'Live Online Kanoon Search',
                'act_section': f"Query: {query}",
                'ratio_decidendi': clean_headline[:300] if clean_headline else clean_title,
                'summary': f"Live Authority from Indian Kanoon Judgments Database. Full Text Link: {full_doc_url}",
                'external_url': full_doc_url,
                'is_live': True
            })
            if len(results) >= max_results:
                break
                
    return results

@app.route('/api/ecourts/landmark-judgments', methods=['GET'])
@token_required
def get_landmark_judgments():
    query_str = request.args.get('q', '').strip()
    category = request.args.get('category', '').strip()
    court = request.args.get('court', '').strip()
    
    try:
        conn = get_db_connection()
        import psycopg2.extras
        cursor = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
        
        sql = "SELECT * FROM landmark_precedents WHERE 1=1"
        params = []
        
        if query_str:
            words = [w.strip() for w in query_str.split() if len(w.strip()) > 1]
            if words:
                for w in words:
                    sql += " AND (title ILIKE %s OR citation ILIKE %s OR act_section ILIKE %s OR ratio_decidendi ILIKE %s OR summary ILIKE %s OR category ILIKE %s)"
                    pattern = f"%{w}%"
                    params.extend([pattern, pattern, pattern, pattern, pattern, pattern])
            else:
                sql += " AND (title ILIKE %s OR citation ILIKE %s OR act_section ILIKE %s OR ratio_decidendi ILIKE %s OR summary ILIKE %s OR category ILIKE %s)"
                pattern = f"%{query_str}%"
                params.extend([pattern, pattern, pattern, pattern, pattern, pattern])
            
        if category:
            sql += " AND category ILIKE %s"
            params.append(f"%{category}%")
            
        if court:
            sql += " AND court ILIKE %s"
            params.append(f"%{court}%")
            
        sql += " ORDER BY year DESC, landmark_id DESC;"
        
        cursor.execute(sql, tuple(params))
        db_results = cursor.fetchall()
        cursor.close()
        conn.close()

        live_search_term = query_str
        if category:
            live_search_term = f"{live_search_term} {category}".strip()
        if court:
            live_search_term = f"{live_search_term} {court}".strip()

        live_results = []
        if live_search_term:
            live_results = fetch_live_kanoon_judgments(live_search_term, max_results=10)
        else:
            live_results = fetch_live_kanoon_judgments("Supreme Court landmark ruling", max_results=5)
            
        all_results = list(db_results) + live_results
        
        return jsonify({
            "official_portal_url": "https://judgments.ecourts.gov.in/pdfsearch/index.php",
            "query": query_str,
            "total": len(all_results),
            "results": all_results
        }), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route('/api/cases/<int:case_id>/import-landmark-precedent', methods=['POST'])
@token_required
def import_landmark_precedent(case_id):
    data = request.json
    landmark_id = data.get('landmark_id')
    
    title = data.get('title')
    citation = data.get('citation')
    court = data.get('court', 'High Court / Supreme Court')
    ratio = data.get('ratio_decidendi', '')
    act_sec = data.get('act_section', 'Relevant Law')
    
    try:
        conn = get_db_connection()
        import psycopg2.extras
        cursor = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)

        if not title and landmark_id:
            cursor.execute("SELECT * FROM landmark_precedents WHERE landmark_id::text = %s;", (str(landmark_id),))
            landmark = cursor.fetchone()
            if landmark:
                title = landmark['title']
                citation = landmark['citation']
                court = landmark['court']
                ratio = landmark['ratio_decidendi']
                act_sec = landmark.get('act_section', 'relevant act')
        
        if not title:
            cursor.close()
            conn.close()
            return jsonify({"error": "Precedent details or valid landmark_id required"}), 404
            
        # Insert into case_precedents table
        cursor_ins = conn.cursor()
        cursor_ins.execute("""
            INSERT INTO case_precedents (case_id, title, citation, court, ratio_decidendi, relevance, favorability)
            VALUES (%s, %s, %s, %s, %s, %s, %s) RETURNING precedent_id;
        """, (
            case_id,
            title,
            citation,
            court,
            ratio,
            f"Statutory authority on {act_sec}",
            'Favorable'
        ))
        prec_id = cursor_ins.fetchone()[0]
        conn.commit()
        
        cursor.close()
        cursor_ins.close()
        conn.close()
        
        return jsonify({
            "message": f"Precedent '{title}' successfully imported into case #{case_id}!",
            "precedent_id": prec_id
        }), 201
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route('/api/dashboard/trigger-reminders', methods=['POST'])
@token_required
def trigger_event_reminders():
    try:
        from send_reminders import send_all_reminders
        sent_h, sent_t = send_all_reminders(force_send=True)
        return jsonify({
            "message": "Reminder scan and dispatch successfully completed!",
            "hearings_count": len(sent_h),
            "tasks_count": len(sent_t),
            "hearings": sent_h,
            "tasks": sent_t
        }), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500

import threading
import time

def start_automated_reminder_daemon():
    def run_scheduler():
        print("[Auto-Scheduler] LexManager Automatic Email Reminder Background Daemon initialized.")
        time.sleep(5) # Brief 5s startup delay
        while True:
            try:
                from send_reminders import send_all_reminders
                print("[Auto-Scheduler] Scanning for hearings and tasks scheduled for tomorrow...")
                h_sent, t_sent = send_all_reminders(force_send=False)
                print(f"[Auto-Scheduler] Scan complete: Dispatched {len(h_sent)} hearing reminders and {len(t_sent)} task reminders.")
            except Exception as e:
                print("[Auto-Scheduler] Error during background reminder scan:", e)
            
            # Run scan periodically every 4 hours
            time.sleep(14400)

    daemon_thread = threading.Thread(target=run_scheduler, daemon=True)
    daemon_thread.start()

start_automated_reminder_daemon()

if __name__ == '__main__':
    port = int(os.environ.get('PORT', 5000))
    debug = os.environ.get('FLASK_DEBUG', 'false').lower() == 'true'
    app.run(debug=debug, host='0.0.0.0', port=port)