import os
from flask import Flask, render_template, request, redirect, url_for, session, flash
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime, date
from flask_pymongo import PyMongo
from bson.objectid import ObjectId
from pymongo import MongoClient

# MongoDB Connection URI provided by the user
MONGO_URI = "mongodb+srv://skniru19_db_user:viJjige7Tua1IMXj@cluster0.6jsloii.mongodb.net/?appName=Cluster0"

#  APP AND DATABASE SETUP (MongoDB) ---
app = Flask(__name__)
app.secret_key = 'your_super_secret_key_metropolia' 
app.config["MONGO_URI"] = MONGO_URI

# Initialize PyMongo
mongo = PyMongo(app)

# Helper function to get direct MongoDB connection
def get_db():
    """Get MongoDB database connection."""
    if mongo.db is not None:
        return mongo.db
    # Fallback: create a direct connection
    try:
        client = MongoClient(MONGO_URI, serverSelectionTimeoutMS=5000)
        client.server_info()  # Test connection
        return client['Cluster0']
    except Exception as e:
        print(f"Failed to connect to MongoDB: {e}")
        return None

# Base date for calculation consistency
TODAY = date(2025, 11, 19)

# Flag to track if database has been initialized
_db_initialized = False

def ensure_db_initialized():
    """Initialize database on first access if not already done."""
    global _db_initialized
    if not _db_initialized:
        try:
            setup_database()
            _db_initialized = True
        except Exception as e:
            print(f"Failed to initialize database: {e}")
            raise

def calculate_priority_score(assignment_doc):
    """Calculates the Priority Score (The 'AI' component) based on urgency."""
    
    # Parse deadline string to date object
    deadline_date = datetime.strptime(assignment_doc['deadline'], '%Y-%m-%d').date()
    days_remaining = (deadline_date - TODAY).days
    status = assignment_doc.get('status', 'Pending')

    if status == 'Submitted':
        priority_score = -1 
        days_left_text = "Submitted"
        is_overdue = False
    elif days_remaining < 0:
        priority_score = float('inf') 
        days_left_text = f"OVERDUE ({days_remaining * -1} days ago)"
        is_overdue = True
    else:
        priority_score = 100 / (days_remaining + 1)
        days_left_text = f"{days_remaining} days"
        is_overdue = False

    return {
        'priority_score': round(priority_score, 2),
        'days_left_text': days_left_text,
        'is_overdue': is_overdue,
        'status': status
    }

#  INITIAL DATA SEEDING ---

def seed_data():
    """Seeds initial users and assignments into the MongoDB database."""
    
    user_data = {
        "Misra Shaikh": ("misra@metropolia.fi", "misra123"),
        "Shruti Adhikari": ("shruti@metropolia.fi", "shruti678"),
        "Ida Verma": ("ida@metropolia.fi", "ida123"),
        "Aashika Dhakal": ("aashika@metropolia.fi", "aashika123"),
        "Anzi Shrestha": ("anzi@metropolia.fi", "anzi@123"),
        "Newton Gurung": ("newton@metropolia.fi", "newton@123"),
        "Rashmika Nepal": ("rashmika@metropolia.fi", "rashmika123")
    }

    assignments_list = [
        ("Web Development", "Flask Project Setup", "2025-11-23", "Pending"),
        ("AI with Python", "Basic ML Model Draft", "2025-11-20", "Pending"), 
        ("Ethical Hacking", "VPN Research Paper", "2025-12-05", "Pending"),
        ("Python", "Final Exam Revision", "2025-12-10", "Pending"),
        ("Finnish Language Class", "Oral Presentation Prep", "2025-11-25", "Pending"),
    ]
    
    # 1. Create Users
    db = get_db()
    for name, (email, password) in user_data.items():
        if not db.users.find_one({"email": email}):
            hashed_pw = generate_password_hash(password)
            user_doc = {'name': name, 'email': email, 'password_hash': hashed_pw}
            db.users.insert_one(user_doc)
    
    # 2. Create Assignments (Assign to ALL students)
    students = db.users.find()
    
    for student in students:
        student_id = str(student['_id'])
        
        for course, title, deadline_str, status in assignments_list:
            if not db.assignments.find_one({"user_id": student_id, "assignment_title": title}):
                current_status = 'Submitted' if student['name'] == "Misra Shaikh" and title == "Flask Project Setup" else status
                
                assignment_doc = {
                    'course_name': course,
                    'assignment_title': title,
                    'deadline': deadline_str,
                    'status': current_status,
                    'user_id': student_id
                }
                db.assignments.insert_one(assignment_doc)
    
    print("MongoDB database seeded successfully with users and assignments.")

#  FLASK ROUTES (Authentication and Dashboard) ---

def setup_database():
    
    """Seeds data only on the first run if collections are empty."""
    db = get_db()
    if db is None:
        raise Exception("MongoDB connection not initialized. Check your MONGO_URI and network connection.")
    
    try:
        if db.users.count_documents({}) == 0:
            seed_data()
        else:
            print("MongoDB collections already contain data. Skipping seeding.")
    except Exception as e:
        print(f"Database setup error: {e}")
        raise

@app.route('/login', methods=['GET', 'POST'])
def login():
    ensure_db_initialized()
    
    if request.method == 'POST':
        email = request.form['email']
        password = request.form['password']
        
        db = get_db()
        try:
            user = db.users.find_one({"email": email})
        except Exception as e:
            flash(f'Database error: {e}', 'error')
            return render_template('login.html')
        
        if user and check_password_hash(user['password_hash'], password):
            session['user_id'] = str(user['_id'])
            session['user_name'] = user['name']
            flash(f'Welcome back, {user["name"]}!', 'success')
            return redirect(url_for('index'))
        else:
            flash('Invalid username or password.', 'error')
    
    return render_template('login.html')

@app.route('/')
def index():
    if 'user_id' not in session:
        flash('Please log in to view your dashboard.', 'info')
        return redirect(url_for('login'))
        
    user_id = session['user_id']
    user_name = session['user_name']
    
    # 1. Get ONLY assignments for the logged-in user
    db = get_db()
    all_assignments = db.assignments.find({"user_id": user_id})
    
    # 2. Process Data (Calculate Score and prepare data for HTML)
    prioritized_assignments_data = []
    for assignment_doc in all_assignments:
        data = calculate_priority_score(assignment_doc)
        data.update({
            'id': str(assignment_doc['_id']),
            'course_name': assignment_doc['course_name'],
            'assignment_title': assignment_doc['assignment_title'],
            'deadline': assignment_doc['deadline'],
            'status': assignment_doc['status']
        })
        prioritized_assignments_data.append(data)
        
    # 3. Sort Data (Highest score/most urgent first)
    prioritized_assignments_data.sort(
        key=lambda a: a['priority_score'],
        reverse=True
    )
    
    return render_template('index.html', assignments=prioritized_assignments_data, student_name=user_name)

@app.route('/submit/<assignment_id>')
def submit_assignment(assignment_id):
    """Marks an assignment as 'Submitted' in the MongoDB database."""
    if 'user_id' not in session:
        flash('Please log in to update status.', 'error')
        return redirect(url_for('login'))
    
    current_user_id = session['user_id']
    
    db = get_db()
    try:
        # Update the status for the specific assignment and ensure it belongs to the user
        result = db.assignments.update_one(
            {'_id': ObjectId(assignment_id), 'user_id': current_user_id},
            {'$set': {'status': 'Submitted'}}
        )
        
        if result.matched_count == 1:
            flash('Assignment successfully marked as Submitted!', 'success')
        else:
            # This handles cases where the ID is invalid or the assignment belongs to another user
            flash('Assignment not found or update failed.', 'error')
            
    except Exception as e:
        flash(f'Invalid Assignment ID format: {e}', 'error')

    return redirect(url_for('index'))

@app.route('/logout')
def logout():
    session.pop('user_id', None)
    session.pop('user_name', None)
    flash('You have been logged out.', 'info')
    return redirect(url_for('login'))

if __name__ == '__main__':
    app.run(debug=True)