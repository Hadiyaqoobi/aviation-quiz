"""
Aviation Quiz REST API
Flask-based API with AI-powered features.
"""
from flask import Flask, request, jsonify, Blueprint
from flask_cors import CORS
from functools import wraps
import uuid
import os
from datetime import datetime

# Import our modules
import sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from models.quiz_models import (
    Question, QuizSession, User, QuizCategory, Difficulty, GameMode, ACHIEVEMENTS
)
from services.question_generator import QuestionGenerator
from ml.ai_service import quiz_ai

# Create Flask app
app = Flask(__name__)
CORS(app)
app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY', 'dev-secret-key')

# In-memory storage (use Redis/DB in production)
active_sessions = {}
users = {}
leaderboard = []

# Initialize question generator
question_gen = QuestionGenerator()


# ============================================
# DECORATORS
# ============================================

def require_session(f):
    """Require active quiz session."""
    @wraps(f)
    def decorated(*args, **kwargs):
        session_id = request.headers.get('X-Session-ID') or request.json.get('session_id')
        if not session_id or session_id not in active_sessions:
            return jsonify({"error": "No active session"}), 400
        return f(active_sessions[session_id], *args, **kwargs)
    return decorated


# ============================================
# QUIZ ENDPOINTS
# ============================================

@app.route('/api/quiz/start', methods=['POST'])
def start_quiz():
    """Start a new quiz session."""
    data = request.json or {}
    
    # Parse settings
    try:
        category = QuizCategory(data.get('category', 'mixed'))
    except ValueError:
        category = QuizCategory.MIXED
    
    try:
        difficulty = Difficulty(data.get('difficulty', 'medium'))
    except ValueError:
        difficulty = Difficulty.MEDIUM
    
    try:
        mode = GameMode(data.get('mode', 'classic'))
    except ValueError:
        mode = GameMode.CLASSIC
    
    # Get question count based on mode
    mode_counts = {'classic': 10, 'marathon': 25, 'survival': 50, 'daily': 10}
    question_count = mode_counts.get(mode.value, 10)
    
    # Generate questions (AI-adapted if player ID provided)
    player_id = data.get('player_id')
    if player_id and data.get('ai_enabled', True):
        # Use AI recommendation
        recommendation = quiz_ai.recommend_next_quiz(player_id)
        if data.get('use_recommendation'):
            category = QuizCategory(recommendation['recommended_category'])
    
    questions = question_gen.generate(category, difficulty, question_count)
    
    # Create session
    session_id = str(uuid.uuid4())
    session = QuizSession(
        id=session_id,
        user_id=player_id,
        category=category,
        difficulty=difficulty,
        mode=mode,
        questions=questions,
        lives=3 if mode == GameMode.SURVIVAL else 99
    )
    
    active_sessions[session_id] = session
    
    return jsonify({
        "session_id": session_id,
        "category": category.value,
        "difficulty": difficulty.value,
        "mode": mode.value,
        "total_questions": len(questions),
        "lives": session.lives,
        "first_question": questions[0].to_dict() if questions else None
    })


@app.route('/api/quiz/question', methods=['GET'])
@require_session
def get_question(session):
    """Get current question."""
    question = session.current_question
    
    if not question:
        return jsonify({
            "complete": True,
            "summary": session.get_summary()
        })
    
    return jsonify({
        "question_number": session.current_index + 1,
        "total_questions": len(session.questions),
        "question": question.to_dict(),
        "score": session.score,
        "lives": session.lives
    })


@app.route('/api/quiz/answer', methods=['POST'])
@require_session
def submit_answer(session):
    """Submit an answer."""
    data = request.json or {}
    
    answer = data.get('answer', '')
    time_taken = float(data.get('time_taken', 30))
    
    question = session.current_question
    if not question:
        return jsonify({"error": "No active question"}), 400
    
    # Process answer
    result = session.answer(answer, time_taken)
    
    response = {
        "is_correct": result.is_correct,
        "correct_answer": question.correct_answer,
        "points_earned": result.points_earned,
        "fact": question.fact,
        "score": session.score,
        "lives": session.lives,
        "progress": {
            "answered": session.current_index,
            "total": len(session.questions),
            "correct": session.correct_count
        }
    }
    
    # AI insights
    if session.user_id:
        ai_insight = quiz_ai.process_answer(
            session.user_id,
            question.to_dict(include_answer=True),
            result.is_correct,
            time_taken
        )
        response["ai_insight"] = ai_insight
    
    # Check completion
    if session.is_complete:
        response["complete"] = True
        response["summary"] = session.get_summary()
        
        # AI session analysis
        if session.user_id:
            results_data = [
                {
                    "is_correct": r.is_correct,
                    "time_taken": r.time_taken,
                    "category": session.questions[i].category.value if i < len(session.questions) else "unknown"
                }
                for i, r in enumerate(session.results)
            ]
            response["ai_analysis"] = quiz_ai.get_session_analysis(session.user_id, results_data)
        
        # Update leaderboard
        _update_leaderboard(session)
        
        # Clean up
        del active_sessions[session.id]
    else:
        # Include next question
        next_q = session.current_question
        if next_q:
            response["next_question"] = next_q.to_dict()
    
    return jsonify(response)


@app.route('/api/quiz/hint', methods=['GET'])
@require_session
def get_hint(session):
    """Get hint for current question."""
    question = session.current_question
    if not question:
        return jsonify({"error": "No active question"}), 400
    
    return jsonify({
        "hint": question.hint,
        "penalty": 5
    })


@app.route('/api/quiz/skip', methods=['POST'])
@require_session
def skip_question(session):
    """Skip current question."""
    question = session.current_question
    if not question:
        return jsonify({"error": "No active question"}), 400
    
    result = session.answer("", 0)
    
    return jsonify({
        "skipped": True,
        "correct_answer": question.correct_answer,
        "score": session.score
    })


@app.route('/api/quiz/quit', methods=['POST'])
@require_session
def quit_quiz(session):
    """End quiz early."""
    summary = session.get_summary()
    del active_sessions[session.id]
    return jsonify({"quit": True, "summary": summary})


# ============================================
# USER ENDPOINTS
# ============================================

@app.route('/api/user/register', methods=['POST'])
def register_user():
    """Register new user."""
    data = request.json or {}
    
    username = data.get('username', '').strip()
    if not username or len(username) < 3:
        return jsonify({"error": "Username must be 3+ characters"}), 400
    
    # Check if exists
    if any(u.username.lower() == username.lower() for u in users.values()):
        return jsonify({"error": "Username taken"}), 400
    
    user_id = str(uuid.uuid4())
    user = User(
        id=user_id,
        username=username,
        display_name=data.get('display_name', username),
        email=data.get('email')
    )
    users[user_id] = user
    
    return jsonify({"success": True, "user": user.to_dict()})


@app.route('/api/user/<user_id>', methods=['GET'])
def get_user(user_id):
    """Get user profile."""
    user = users.get(user_id)
    if not user:
        return jsonify({"error": "User not found"}), 404
    return jsonify(user.to_dict())


@app.route('/api/user/<user_id>/stats', methods=['GET'])
def get_user_stats(user_id):
    """Get detailed user stats."""
    user = users.get(user_id)
    if not user:
        return jsonify({"error": "User not found"}), 404
    
    # Get AI model data
    ai_model = quiz_ai.get_or_create_player_model(user_id)
    
    return jsonify({
        "user": user.to_dict(),
        "ai_model": ai_model.to_dict(),
        "recommendation": quiz_ai.recommend_next_quiz(user_id)
    })


# ============================================
# LEADERBOARD
# ============================================

def _update_leaderboard(session: QuizSession):
    """Update leaderboard with session result."""
    entry = {
        "user_id": session.user_id or "anonymous",
        "username": users.get(session.user_id, User("", "Anonymous", "Anonymous")).display_name,
        "score": session.score,
        "accuracy": session.accuracy,
        "category": session.category.value,
        "difficulty": session.difficulty.value,
        "timestamp": datetime.now().isoformat()
    }
    
    leaderboard.append(entry)
    leaderboard.sort(key=lambda x: x["score"], reverse=True)
    
    # Keep top 100
    while len(leaderboard) > 100:
        leaderboard.pop()


@app.route('/api/leaderboard', methods=['GET'])
def get_leaderboard():
    """Get global leaderboard."""
    limit = request.args.get('limit', 20, type=int)
    category = request.args.get('category')
    
    results = leaderboard
    if category:
        results = [e for e in results if e["category"] == category]
    
    return jsonify({
        "type": "global",
        "entries": results[:limit]
    })


# ============================================
# AI ENDPOINTS
# ============================================

@app.route('/api/ai/recommend', methods=['POST'])
def ai_recommend():
    """Get AI recommendation for next quiz."""
    data = request.json or {}
    player_id = data.get('player_id')
    
    if not player_id:
        return jsonify({"error": "Player ID required"}), 400
    
    return jsonify(quiz_ai.recommend_next_quiz(player_id))


@app.route('/api/ai/analyze', methods=['POST'])
def ai_analyze():
    """Analyze quiz results."""
    data = request.json or {}
    player_id = data.get('player_id')
    results = data.get('results', [])
    
    if not results:
        return jsonify({"error": "Results required"}), 400
    
    return jsonify(quiz_ai.get_session_analysis(player_id or "anonymous", results))


# ============================================
# UTILITY ENDPOINTS
# ============================================

@app.route('/api/categories', methods=['GET'])
def get_categories():
    """Get available categories."""
    return jsonify({
        "categories": [
            {"value": c.value, "label": c.value.replace("_", " ").title()}
            for c in QuizCategory
        ]
    })


@app.route('/api/difficulties', methods=['GET'])
def get_difficulties():
    """Get difficulty levels."""
    settings = {
        "easy": {"time": 45, "points": 10},
        "medium": {"time": 30, "points": 15},
        "hard": {"time": 20, "points": 20},
        "expert": {"time": 15, "points": 30}
    }
    return jsonify({
        "difficulties": [
            {"value": d.value, "label": d.value.title(), **settings.get(d.value, {})}
            for d in Difficulty
        ]
    })


@app.route('/api/achievements', methods=['GET'])
def get_achievements():
    """Get all achievements."""
    return jsonify({
        "achievements": [a.to_dict() for a in ACHIEVEMENTS]
    })


@app.route('/api/practice', methods=['POST'])
def practice_mode():
    """Get practice questions without tracking."""
    data = request.json or {}
    
    try:
        category = QuizCategory(data.get('category', 'mixed'))
    except ValueError:
        category = QuizCategory.MIXED
    
    try:
        difficulty = Difficulty(data.get('difficulty', 'medium'))
    except ValueError:
        difficulty = Difficulty.MEDIUM
    
    count = min(max(int(data.get('count', 5)), 1), 20)
    questions = question_gen.generate(category, difficulty, count)
    
    return jsonify({
        "practice": True,
        "questions": [q.to_dict(include_answer=True) for q in questions]
    })


@app.route('/api/health', methods=['GET'])
def health_check():
    """Health check."""
    return jsonify({
        "status": "healthy",
        "service": "SkyTrivia Aviation Quiz API",
        "version": "1.0.0",
        "active_sessions": len(active_sessions),
        "registered_users": len(users)
    })


# ============================================
# MAIN
# ============================================

if __name__ == '__main__':
    port = int(os.environ.get('PORT', 5000))
    debug = os.environ.get('FLASK_ENV') == 'development'
    app.run(host='0.0.0.0', port=port, debug=debug)
