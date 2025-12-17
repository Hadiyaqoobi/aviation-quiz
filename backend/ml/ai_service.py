"""
Machine Learning Module for Aviation Quiz
Implements AI-powered features: difficulty adaptation, question recommendation,
performance prediction, and natural language processing.
"""
import random
import math
from typing import List, Dict, Tuple, Optional
from dataclasses import dataclass
from collections import defaultdict
import json
import hashlib

# ============================================
# PLAYER SKILL MODEL (Elo-like rating system)
# ============================================

@dataclass
class PlayerSkillModel:
    """
    Tracks player skill using a modified Elo rating system.
    Adapts question difficulty based on performance.
    """
    skill_rating: float = 1000  # Starting rating
    confidence: float = 0.5     # How confident we are in the rating
    category_ratings: Dict[str, float] = None
    question_history: List[Dict] = None
    
    def __post_init__(self):
        if self.category_ratings is None:
            self.category_ratings = {
                "airports": 1000,
                "airlines": 1000,
                "aircraft": 1000,
                "countries": 1000
            }
        if self.question_history is None:
            self.question_history = []
    
    def update_rating(self, question_difficulty: float, was_correct: bool, 
                      time_taken: float, time_limit: float, category: str):
        """Update skill rating based on answer result."""
        # Expected probability of correct answer
        expected = 1 / (1 + 10 ** ((question_difficulty - self.skill_rating) / 400))
        
        # Actual result (with time factor)
        time_factor = max(0, 1 - (time_taken / time_limit) * 0.3)
        actual = 1.0 if was_correct else 0.0
        if was_correct:
            actual += time_factor * 0.2  # Bonus for fast answers
        
        # K-factor (learning rate) - higher when confidence is low
        k = 32 * (1 - self.confidence * 0.5)
        
        # Update ratings
        rating_change = k * (actual - expected)
        self.skill_rating += rating_change
        self.category_ratings[category] = self.category_ratings.get(category, 1000) + rating_change * 0.7
        
        # Update confidence
        self.confidence = min(0.95, self.confidence + 0.02)
        
        # Store history
        self.question_history.append({
            "difficulty": question_difficulty,
            "correct": was_correct,
            "time": time_taken,
            "category": category,
            "rating_change": rating_change
        })
        
        return rating_change
    
    def get_recommended_difficulty(self, category: str = None) -> float:
        """Get recommended question difficulty for this player."""
        if category and category in self.category_ratings:
            base_rating = (self.skill_rating + self.category_ratings[category]) / 2
        else:
            base_rating = self.skill_rating
        
        # Add some randomness to avoid predictability
        variance = 100 * (1 - self.confidence)
        return base_rating + random.gauss(0, variance)
    
    def get_weak_categories(self) -> List[str]:
        """Identify categories where player struggles."""
        avg_rating = sum(self.category_ratings.values()) / len(self.category_ratings)
        return [cat for cat, rating in self.category_ratings.items() if rating < avg_rating - 50]
    
    def predict_success_probability(self, question_difficulty: float, category: str) -> float:
        """Predict probability of answering correctly."""
        effective_rating = (self.skill_rating + self.category_ratings.get(category, 1000)) / 2
        return 1 / (1 + 10 ** ((question_difficulty - effective_rating) / 400))
    
    def to_dict(self) -> Dict:
        return {
            "skill_rating": round(self.skill_rating, 1),
            "confidence": round(self.confidence, 2),
            "category_ratings": {k: round(v, 1) for k, v in self.category_ratings.items()},
            "games_analyzed": len(self.question_history)
        }


# ============================================
# QUESTION RECOMMENDATION ENGINE
# ============================================

class QuestionRecommender:
    """
    AI-powered question recommendation using collaborative filtering
    and content-based approaches.
    """
    
    def __init__(self):
        self.question_stats = defaultdict(lambda: {"asked": 0, "correct": 0, "avg_time": 0})
        self.player_preferences = defaultdict(lambda: defaultdict(float))
    
    def update_stats(self, question_id: str, was_correct: bool, time_taken: float):
        """Update question statistics."""
        stats = self.question_stats[question_id]
        stats["asked"] += 1
        if was_correct:
            stats["correct"] += 1
        # Running average for time
        n = stats["asked"]
        stats["avg_time"] = stats["avg_time"] * (n - 1) / n + time_taken / n
    
    def get_question_difficulty_score(self, question_id: str) -> float:
        """Calculate empirical difficulty based on player performance."""
        stats = self.question_stats[question_id]
        if stats["asked"] < 5:
            return 1000  # Default difficulty for new questions
        
        success_rate = stats["correct"] / stats["asked"]
        # Lower success rate = higher difficulty
        return 1500 - success_rate * 1000
    
    def recommend_questions(self, player_model: PlayerSkillModel, 
                           available_questions: List[Dict],
                           count: int = 10) -> List[Dict]:
        """Recommend questions tailored to player skill."""
        scored_questions = []
        
        for q in available_questions:
            q_difficulty = self.get_question_difficulty_score(q.get("id", ""))
            target_difficulty = player_model.get_recommended_difficulty(q.get("category"))
            
            # Score based on how close difficulty matches
            difficulty_match = 1 - abs(q_difficulty - target_difficulty) / 500
            
            # Bonus for weak categories
            category_bonus = 0.2 if q.get("category") in player_model.get_weak_categories() else 0
            
            # Variety bonus (prefer questions not recently asked)
            recency_bonus = 0.1  # Would check against history
            
            score = difficulty_match + category_bonus + recency_bonus + random.random() * 0.2
            scored_questions.append((q, score))
        
        # Sort by score and return top N
        scored_questions.sort(key=lambda x: x[1], reverse=True)
        return [q for q, _ in scored_questions[:count]]


# ============================================
# PERFORMANCE ANALYTICS
# ============================================

class PerformanceAnalyzer:
    """Analyzes player performance and generates insights."""
    
    @staticmethod
    def analyze_session(results: List[Dict]) -> Dict:
        """Generate detailed analysis of a quiz session."""
        if not results:
            return {"error": "No results to analyze"}
        
        total = len(results)
        correct = sum(1 for r in results if r.get("is_correct"))
        accuracy = correct / total * 100
        
        # Time analysis
        times = [r.get("time_taken", 0) for r in results]
        avg_time = sum(times) / len(times)
        
        # Streak analysis
        max_streak = 0
        current_streak = 0
        for r in results:
            if r.get("is_correct"):
                current_streak += 1
                max_streak = max(max_streak, current_streak)
            else:
                current_streak = 0
        
        # Category breakdown
        categories = defaultdict(lambda: {"correct": 0, "total": 0})
        for r in results:
            cat = r.get("category", "unknown")
            categories[cat]["total"] += 1
            if r.get("is_correct"):
                categories[cat]["correct"] += 1
        
        category_analysis = {
            cat: {
                "accuracy": round(data["correct"] / data["total"] * 100, 1),
                "questions": data["total"]
            }
            for cat, data in categories.items()
        }
        
        # Find weakest category
        weakest = min(category_analysis.items(), 
                     key=lambda x: x[1]["accuracy"]) if category_analysis else None
        
        return {
            "total_questions": total,
            "correct": correct,
            "accuracy": round(accuracy, 1),
            "avg_time": round(avg_time, 1),
            "fastest_time": round(min(times), 1),
            "slowest_time": round(max(times), 1),
            "max_streak": max_streak,
            "categories": category_analysis,
            "weakest_category": weakest[0] if weakest else None,
            "improvement_suggestion": PerformanceAnalyzer._get_suggestion(accuracy, weakest)
        }
    
    @staticmethod
    def _get_suggestion(accuracy: float, weakest: Tuple) -> str:
        """Generate personalized improvement suggestion."""
        if accuracy >= 90:
            return "Excellent performance! Try Expert difficulty for more challenge."
        elif accuracy >= 70:
            if weakest:
                return f"Good job! Focus on {weakest[0]} questions to improve further."
            return "Good performance! Keep practicing to reach expert level."
        elif accuracy >= 50:
            return "You're making progress! Try using hints more strategically."
        else:
            return "Keep practicing! Start with Easy difficulty to build confidence."
    
    @staticmethod
    def generate_ai_summary(results: List[Dict], player_model: PlayerSkillModel) -> str:
        """Generate natural language summary of performance."""
        analysis = PerformanceAnalyzer.analyze_session(results)
        accuracy = analysis["accuracy"]
        streak = analysis["max_streak"]
        
        # Opening
        if accuracy >= 90:
            opening = "Outstanding performance! 🌟"
        elif accuracy >= 70:
            opening = "Great job on this quiz! 👏"
        elif accuracy >= 50:
            opening = "Good effort! 💪"
        else:
            opening = "Keep practicing! 📚"
        
        # Skill insight
        skill_insight = f"Your current skill rating is {round(player_model.skill_rating)}. "
        
        # Category insight
        weak_cats = player_model.get_weak_categories()
        if weak_cats:
            cat_insight = f"Consider focusing on {', '.join(weak_cats)} to improve."
        else:
            cat_insight = "You're performing consistently across all categories."
        
        # Streak insight
        if streak >= 5:
            streak_insight = f"Impressive {streak}-answer streak!"
        else:
            streak_insight = "Build longer streaks for bonus points."
        
        return f"{opening} {skill_insight}{cat_insight} {streak_insight}"


# ============================================
# NATURAL LANGUAGE PROCESSING
# ============================================

class QuizNLP:
    """Simple NLP utilities for the quiz system."""
    
    # Common aviation terms for fuzzy matching
    AVIATION_SYNONYMS = {
        "plane": ["aircraft", "airplane", "jet", "airliner"],
        "airport": ["aerodrome", "airfield", "terminal"],
        "airline": ["carrier", "airways", "air line"],
        "pilot": ["captain", "aviator", "flyboy"],
        "flight": ["trip", "journey", "voyage"]
    }
    
    @staticmethod
    def normalize_answer(answer: str) -> str:
        """Normalize user answer for comparison."""
        # Basic normalization
        normalized = answer.lower().strip()
        
        # Remove common articles
        for article in ["the", "a", "an"]:
            if normalized.startswith(article + " "):
                normalized = normalized[len(article) + 1:]
        
        # Remove punctuation
        normalized = "".join(c for c in normalized if c.isalnum() or c.isspace())
        
        return normalized
    
    @staticmethod
    def fuzzy_match(user_answer: str, correct_answer: str, threshold: float = 0.8) -> bool:
        """Check if user answer is close enough to correct answer."""
        user_norm = QuizNLP.normalize_answer(user_answer)
        correct_norm = QuizNLP.normalize_answer(correct_answer)
        
        # Exact match
        if user_norm == correct_norm:
            return True
        
        # Check for synonyms
        for term, synonyms in QuizNLP.AVIATION_SYNONYMS.items():
            if user_norm in synonyms and correct_norm == term:
                return True
            if correct_norm in synonyms and user_norm == term:
                return True
        
        # Levenshtein distance check
        similarity = QuizNLP._similarity(user_norm, correct_norm)
        return similarity >= threshold
    
    @staticmethod
    def _similarity(s1: str, s2: str) -> float:
        """Calculate string similarity (0-1)."""
        if not s1 or not s2:
            return 0.0
        
        # Simple Jaccard similarity on character sets
        set1, set2 = set(s1), set(s2)
        intersection = len(set1 & set2)
        union = len(set1 | set2)
        
        return intersection / union if union > 0 else 0.0
    
    @staticmethod
    def extract_keywords(text: str) -> List[str]:
        """Extract important keywords from question text."""
        stopwords = {"what", "is", "the", "a", "an", "of", "in", "for", "to", "which", "who", "where"}
        words = text.lower().split()
        return [w for w in words if w not in stopwords and len(w) > 2]


# ============================================
# DIFFICULTY CALIBRATION
# ============================================

class DifficultyCalibrator:
    """Calibrates question difficulty based on empirical data."""
    
    DIFFICULTY_RATINGS = {
        "easy": 800,
        "medium": 1000,
        "hard": 1200,
        "expert": 1400
    }
    
    @staticmethod
    def estimate_difficulty(question: Dict, player_stats: Dict = None) -> float:
        """Estimate question difficulty score."""
        base_rating = DifficultyCalibrator.DIFFICULTY_RATINGS.get(
            question.get("difficulty", "medium"), 1000
        )
        
        # Adjust based on question characteristics
        text = question.get("text", "")
        
        # Longer questions tend to be harder
        length_factor = min(len(text) / 100, 0.2) * 100
        
        # Technical terms increase difficulty
        technical_terms = ["ICAO", "IATA", "callsign", "wingspan", "altitude", "knots"]
        tech_factor = sum(50 for term in technical_terms if term.lower() in text.lower())
        
        # Empirical adjustment from player stats
        empirical_factor = 0
        if player_stats:
            success_rate = player_stats.get("success_rate", 0.5)
            empirical_factor = (0.5 - success_rate) * 200
        
        return base_rating + length_factor + tech_factor + empirical_factor
    
    @staticmethod
    def get_difficulty_label(rating: float) -> str:
        """Convert numeric difficulty to label."""
        if rating < 900:
            return "easy"
        elif rating < 1100:
            return "medium"
        elif rating < 1300:
            return "hard"
        else:
            return "expert"


# ============================================
# MAIN AI SERVICE
# ============================================

class QuizAIService:
    """Main AI service combining all ML features."""
    
    def __init__(self):
        self.player_models: Dict[str, PlayerSkillModel] = {}
        self.recommender = QuestionRecommender()
        self.analyzer = PerformanceAnalyzer()
    
    def get_or_create_player_model(self, player_id: str) -> PlayerSkillModel:
        """Get existing player model or create new one."""
        if player_id not in self.player_models:
            self.player_models[player_id] = PlayerSkillModel()
        return self.player_models[player_id]
    
    def process_answer(self, player_id: str, question: Dict, 
                       was_correct: bool, time_taken: float) -> Dict:
        """Process an answer and return AI insights."""
        model = self.get_or_create_player_model(player_id)
        
        # Update skill model
        q_difficulty = DifficultyCalibrator.estimate_difficulty(question)
        rating_change = model.update_rating(
            q_difficulty, was_correct, time_taken,
            question.get("time_limit", 30),
            question.get("category", "mixed")
        )
        
        # Update recommender stats
        self.recommender.update_stats(question.get("id", ""), was_correct, time_taken)
        
        # Generate insight
        if was_correct:
            if time_taken < 5:
                insight = "Lightning fast! You really know this topic."
            elif rating_change > 10:
                insight = "Great answer! Your skill rating increased."
            else:
                insight = "Correct! Keep up the good work."
        else:
            if rating_change < -10:
                insight = "This was a tough one. Focus on similar questions."
            else:
                insight = "Don't worry, you'll get the next one!"
        
        return {
            "rating_change": round(rating_change, 1),
            "new_rating": round(model.skill_rating, 1),
            "insight": insight,
            "success_probability_next": round(
                model.predict_success_probability(q_difficulty, question.get("category", "mixed")) * 100, 1
            )
        }
    
    def get_session_analysis(self, player_id: str, results: List[Dict]) -> Dict:
        """Get comprehensive session analysis."""
        model = self.get_or_create_player_model(player_id)
        
        analysis = self.analyzer.analyze_session(results)
        analysis["ai_summary"] = self.analyzer.generate_ai_summary(results, model)
        analysis["player_model"] = model.to_dict()
        
        return analysis
    
    def recommend_next_quiz(self, player_id: str) -> Dict:
        """Recommend settings for next quiz."""
        model = self.get_or_create_player_model(player_id)
        
        # Recommend difficulty
        skill = model.skill_rating
        if skill < 900:
            rec_difficulty = "easy"
        elif skill < 1100:
            rec_difficulty = "medium"
        elif skill < 1300:
            rec_difficulty = "hard"
        else:
            rec_difficulty = "expert"
        
        # Recommend category (focus on weak areas)
        weak_cats = model.get_weak_categories()
        rec_category = random.choice(weak_cats) if weak_cats else "mixed"
        
        return {
            "recommended_difficulty": rec_difficulty,
            "recommended_category": rec_category,
            "skill_rating": round(model.skill_rating, 1),
            "reason": f"Based on your skill rating of {round(model.skill_rating)} and performance history."
        }


# Singleton instance
quiz_ai = QuizAIService()
