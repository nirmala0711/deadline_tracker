import json
from flask import Flask, render_template
from datetime import datetime

app = Flask(__name__)

# --- Configuration for Priority Score Calculation ---

# Define the multiplier for difficulty levels
DIFFICULTY_MULTIPLIER = {
    "Low": 0.5,
    "Medium": 1.0,
    "High": 2.0
}
# Base date for calculating days remaining
TODAY = datetime(2025, 11, 19).date() # NOTE: Hardcoded to Nov 19 for consistency

# --- Core Logic ---

def load_assignments():
    """Loads assignment data from the JSON file."""
    try:
        with open('assignments.json', 'r') as f:
            return json.load(f)
    except FileNotFoundError:
        return []

def calculate_priority_score(assignment):
    """
    Calculates the Priority Score (The 'AI' component).
    
    The score prioritizes near deadlines and high-difficulty tasks.
    Formula: (Difficulty Multiplier * Estimated Hours) / (Days Until Deadline + 1)
    
    If the deadline is passed, the score is set very high to keep it at the top.
    """
    
    # 1. Parse Date and Calculate Days Remaining
    deadline_date = datetime.strptime(assignment['deadline'], '%Y-%m-%d').date()
    days_remaining = (deadline_date - TODAY).days
    
    assignment['days_remaining'] = days_remaining
    assignment['is_overdue'] = days_remaining < 0

    # 2. Get Risk/Difficulty Factors
    multiplier = DIFFICULTY_MULTIPLIER.get(assignment['difficulty'], 1.0)
    hours = assignment['hours_estimate']

    # 3. Calculate Score
    if assignment['is_overdue']:
        # Overdue assignments get the highest priority score
        priority_score = float('inf') 
    else:
        # Score increases as deadline approaches and difficulty/hours increase
        # Add 1 to days_remaining to avoid division by zero
        priority_score = (multiplier * hours) / (days_remaining + 1)
        
    assignment['priority_score'] = round(priority_score, 2)
    return assignment

@app.route('/')
def index():
    # 1. Load Data
    assignments = load_assignments()
    
    # 2. Process Data (Calculate Score)
    prioritized_assignments = [calculate_priority_score(a) for a in assignments]
    
    # 3. Sort Data (Highest score first)
    # The 'key=lambda...' function tells Python to sort by the 'priority_score' field
    prioritized_assignments.sort(key=lambda a: a['priority_score'], reverse=True)
    
    # 4. Render Template
    return render_template('index.html', assignments=prioritized_assignments)

if __name__ == '__main__':
    # Flask app will run on http://127.0.0.1:5000/
    app.run(debug=True)