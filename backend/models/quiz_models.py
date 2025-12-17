"""Quiz Models - Data structures for the aviation quiz."""
from dataclasses import dataclass, field
from typing import List, Dict, Optional
from datetime import datetime
from enum import Enum
import uuid

class QuizCategory(Enum):
    AIRPORTS = "airports"
    AIRLINES = "airlines"
    AIRCRAFT = "aircraft"
    COUNTRIES = "countries"
    MIXED = "mixed"

class Difficulty(Enum):
    EASY = "easy"
    MEDIUM = "medium"
    HARD = "hard"
    EXPERT = "expert"

class GameMode(Enum):
    CLASSIC = "classic"
    MARATHON = "marathon"
    SURVIVAL = "survival"
    DAILY = "daily"

@dataclass
class Question:
    id: str
    category: QuizCategory
    difficulty: Difficulty
    text: str
    correct_answer: str
    options: List[str]
    hint: str = ""
    fact: str = ""
    points: int = 10
    time_limit: int = 30
    
    def to_dict(self, include_answer: bool = False) -> Dict:
        result = {
            "id": self.id,
            "category": self.category.value,
            "difficulty": self.difficulty.value,
            "question": self.text,
            "options": self.options,
            "points": self.points,
            "time_limit": self.time_limit
        }
        if include_answer:
            result["correct_answer"] = self.correct_answer
            result["hint"] = self.hint
            result["fact"] = self.fact
        return result
    
    def check(self, answer: str) -> bool:
        return answer.strip().lower() == self.correct_answer.strip().lower()

@dataclass
class QuizResult:
    question_id: str
    user_answer: str
    correct_answer: str
    is_correct: bool
    points_earned: int
    time_taken: float
    timestamp: datetime = field(default_factory=datetime.now)

@dataclass
class QuizSession:
    id: str
    user_id: Optional[str]
    category: QuizCategory
    difficulty: Difficulty
    mode: GameMode
    questions: List[Question]
    results: List[QuizResult] = field(default_factory=list)
    lives: int = 3
    started_at: datetime = field(default_factory=datetime.now)
    ended_at: Optional[datetime] = None
    
    @property
    def current_index(self) -> int:
        return len(self.results)
    
    @property
    def current_question(self) -> Optional[Question]:
        if self.current_index < len(self.questions):
            return self.questions[self.current_index]
        return None
    
    @property
    def is_complete(self) -> bool:
        if self.mode == GameMode.SURVIVAL and self.lives <= 0:
            return True
        return self.current_index >= len(self.questions)
    
    @property
    def score(self) -> int:
        return sum(r.points_earned for r in self.results)
    
    @property
    def correct_count(self) -> int:
        return sum(1 for r in self.results if r.is_correct)
    
    @property
    def accuracy(self) -> float:
        if not self.results:
            return 0.0
        return (self.correct_count / len(self.results)) * 100
    
    def answer(self, user_answer: str, time_taken: float) -> QuizResult:
        question = self.current_question
        if not question:
            raise ValueError("No more questions")
        
        is_correct = question.check(user_answer)
        points = 0
        
        if is_correct:
            points = question.points
            # Time bonus
            if time_taken < question.time_limit * 0.5:
                points += int(question.points * 0.5)
            elif time_taken < question.time_limit * 0.75:
                points += int(question.points * 0.25)
        else:
            if self.mode == GameMode.SURVIVAL:
                self.lives -= 1
        
        result = QuizResult(
            question_id=question.id,
            user_answer=user_answer,
            correct_answer=question.correct_answer,
            is_correct=is_correct,
            points_earned=points,
            time_taken=time_taken
        )
        self.results.append(result)
        
        if self.is_complete:
            self.ended_at = datetime.now()
        
        return result
    
    def get_summary(self) -> Dict:
        return {
            "session_id": self.id,
            "category": self.category.value,
            "difficulty": self.difficulty.value,
            "mode": self.mode.value,
            "total_questions": len(self.questions),
            "answered": len(self.results),
            "correct": self.correct_count,
            "score": self.score,
            "max_score": sum(q.points for q in self.questions),
            "accuracy": round(self.accuracy, 1),
            "avg_time": round(sum(r.time_taken for r in self.results) / max(len(self.results), 1), 1),
            "is_complete": self.is_complete
        }

@dataclass
class User:
    id: str
    username: str
    display_name: str
    email: Optional[str] = None
    total_score: int = 0
    total_games: int = 0
    total_correct: int = 0
    total_questions: int = 0
    best_score: int = 0
    best_streak: int = 0
    level: int = 1
    xp: int = 0
    created_at: datetime = field(default_factory=datetime.now)
    
    def to_dict(self) -> Dict:
        return {
            "id": self.id,
            "username": self.username,
            "display_name": self.display_name,
            "total_score": self.total_score,
            "total_games": self.total_games,
            "accuracy": round(self.total_correct / max(self.total_questions, 1) * 100, 1),
            "best_score": self.best_score,
            "best_streak": self.best_streak,
            "level": self.level,
            "xp": self.xp
        }
    
    def add_game(self, score: int, correct: int, total: int):
        self.total_score += score
        self.total_games += 1
        self.total_correct += correct
        self.total_questions += total
        self.best_score = max(self.best_score, score)
        self.xp += score
        self._update_level()
    
    def _update_level(self):
        # Level up every 500 XP with increasing requirement
        level = 1
        xp_needed = 500
        remaining = self.xp
        while remaining >= xp_needed:
            remaining -= xp_needed
            level += 1
            xp_needed = int(xp_needed * 1.2)
        self.level = level

@dataclass
class Achievement:
    id: str
    code: str
    name: str
    description: str
    icon: str
    points: int
    requirement_type: str
    requirement_value: int
    
    def to_dict(self) -> Dict:
        return {
            "id": self.id,
            "code": self.code,
            "name": self.name,
            "description": self.description,
            "icon": self.icon,
            "points": self.points
        }

# Default achievements
ACHIEVEMENTS = [
    Achievement("1", "first_flight", "First Flight", "Complete your first quiz", "✈️", 10, "games", 1),
    Achievement("2", "perfect", "Perfect Landing", "Score 100% on any quiz", "⭐", 50, "perfect", 1),
    Achievement("3", "speed", "Speed Demon", "Complete quiz in under 60s", "⚡", 30, "speed", 60),
    Achievement("4", "streak5", "On a Roll", "5 correct answers in a row", "🔥", 20, "streak", 5),
    Achievement("5", "streak10", "Unstoppable", "10 correct answers in a row", "💥", 50, "streak", 10),
    Achievement("6", "games10", "Regular Flyer", "Complete 10 quizzes", "🎯", 25, "games", 10),
    Achievement("7", "games50", "Frequent Flyer", "Complete 50 quizzes", "🏅", 75, "games", 50),
    Achievement("8", "games100", "Aviation Expert", "Complete 100 quizzes", "🏆", 150, "games", 100),
    Achievement("9", "score1k", "Milestone", "Reach 1,000 total points", "📍", 25, "score", 1000),
    Achievement("10", "score10k", "High Flyer", "Reach 10,000 total points", "👑", 100, "score", 10000),
    Achievement("11", "expert", "Fearless", "Complete an expert quiz", "💀", 40, "expert", 1),
    Achievement("12", "marathon", "Marathon Runner", "Complete marathon mode", "🏃", 30, "marathon", 1),
    Achievement("13", "survivor", "Survivor", "Complete survival mode", "💪", 50, "survival", 1),
    Achievement("14", "allcats", "Well Rounded", "Play all 4 categories", "🌐", 30, "categories", 4),
    Achievement("15", "daily7", "Daily Warrior", "7-day play streak", "📅", 100, "daily", 7),
]
