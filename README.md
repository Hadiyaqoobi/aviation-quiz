# ✈️ SkyTrivia - AI-Powered Aviation Quiz Platform

An advanced aviation trivia game featuring AI-powered difficulty adaptation, comprehensive question generation, and competitive leaderboards.

## 🚀 Features

### Quiz Categories
- **Airports** - IATA/ICAO codes, cities, countries
- **Airlines** - Codes, alliances, callsigns, headquarters  
- **Aircraft** - Manufacturers, types, specifications
- **Countries** - Capitals, continents, currencies
- **Mixed** - Combined from all categories

### Game Modes
- **Classic** - 10 questions, standard scoring
- **Marathon** - 25 questions, endurance test
- **Survival** - 3 lives, answer until you fail
- **Daily Challenge** - New challenge every day

### AI Features
- **Adaptive Difficulty** - Questions adjust to your skill level
- **Performance Analytics** - Detailed insights on your strengths/weaknesses  
- **Skill Rating** - Elo-based rating system tracks your progress
- **Personalized Recommendations** - AI suggests categories to improve

### Scoring System
| Difficulty | Time | Base Points | Max Bonus |
|------------|------|-------------|-----------|
| Easy | 45s | 10 | +5 |
| Medium | 30s | 15 | +7 |
| Hard | 20s | 20 | +10 |
| Expert | 15s | 30 | +15 |

## 🏗️ Tech Stack

### Backend
- **Python 3.11+** - Core language
- **Flask** - REST API framework
- **SQLAlchemy** - Database ORM
- **scikit-learn** - Machine learning
- **Redis** - Caching & sessions
- **Celery** - Background tasks

### Frontend
- **HTML5/CSS3/JavaScript** - Core web
- **Tailwind CSS** - Styling
- **Chart.js** - Analytics visualization

### Database
- **PostgreSQL** - Production database
- **SQLite** - Development/testing

### AI/ML
- **Elo Rating System** - Skill tracking
- **Collaborative Filtering** - Question recommendations
- **NLP** - Fuzzy answer matching
- **Performance Prediction** - Success probability

## 📁 Project Structure

```
aviation-quiz/
├── backend/
│   ├── api/
│   │   └── app.py              # Flask REST API
│   ├── models/
│   │   └── quiz_models.py      # Data models
│   ├── services/
│   │   └── question_generator.py # Question generation
│   ├── ml/
│   │   └── ai_service.py       # AI/ML features
│   ├── data/
│   │   └── aviation_data.py    # Aviation database
│   └── requirements.txt
├── frontend/
│   └── index.html              # Interactive quiz UI
├── sql/
│   └── schema.sql              # Database schema
└── README.md
```

## 🚀 Quick Start

### Backend

```bash
cd backend
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate
pip install -r requirements.txt
python api/app.py
```

### Frontend

```bash
cd frontend
# Open index.html in browser, or:
python -m http.server 8080
```

## 📡 API Endpoints

### Quiz Operations
| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/quiz/start` | Start new quiz |
| GET | `/api/quiz/question` | Get current question |
| POST | `/api/quiz/answer` | Submit answer |
| GET | `/api/quiz/hint` | Get hint (-5pts) |
| POST | `/api/quiz/skip` | Skip question |
| POST | `/api/quiz/quit` | End quiz |

### User Operations
| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/user/register` | Register user |
| GET | `/api/user/:id` | Get profile |
| GET | `/api/user/:id/stats` | Get stats + AI model |

### AI Operations
| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/ai/recommend` | Get quiz recommendation |
| POST | `/api/ai/analyze` | Analyze performance |

### Leaderboard
| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/leaderboard` | Global rankings |
| GET | `/api/leaderboard?category=X` | Category rankings |

## 🏆 Achievements

| Achievement | Description | Points |
|-------------|-------------|--------|
| First Flight | Complete first quiz | 10 |
| Perfect Landing | 100% accuracy | 50 |
| Speed Demon | Under 60s completion | 30 |
| On a Roll | 5 streak | 20 |
| Unstoppable | 10 streak | 50 |
| Regular Flyer | 10 quizzes | 25 |
| Frequent Flyer | 50 quizzes | 75 |
| Aviation Expert | 100 quizzes | 150 |

## 🤖 AI System Architecture

### Skill Rating (Elo-based)
```
new_rating = old_rating + K * (actual - expected)

where:
- K = 32 * (1 - confidence * 0.5)  # Learning rate
- expected = 1 / (1 + 10^((question_difficulty - skill) / 400))
- actual = 1.0 if correct else 0.0 + time_bonus
```

### Question Difficulty Calibration
- Base difficulty from category (800-1400)
- Adjusted by empirical success rate
- Technical term detection increases difficulty
- Question length factor

### Performance Analysis
- Category-wise accuracy breakdown
- Streak analysis
- Time performance metrics
- Personalized improvement suggestions

## 📊 Database Schema

### Core Tables
- `users` - Player accounts and stats
- `quiz_sessions` - Game sessions
- `quiz_answers` - Individual responses
- `achievements` - Achievement definitions
- `user_achievements` - Earned achievements

### AI Tables
- `player_skill_models` - Elo ratings per category
- `question_stats` - Question performance data
- `daily_challenges` - Daily quiz configurations

## 🔧 Configuration

Create `.env` file:

```env
FLASK_ENV=development
SECRET_KEY=your-secret-key
DATABASE_URL=sqlite:///quiz.db
REDIS_URL=redis://localhost:6379
AI_ENABLED=true
```

## 📈 Code Statistics

| Language | Files | Lines |
|----------|-------|-------|
| Python | 5 | ~1,500 |
| SQL | 1 | ~150 |
| HTML/JS | 1 | ~1,000 |
| **Total** | **7** | **~2,650** |

## 🎯 Why This Project?

This project demonstrates:
- **Python Backend Development** - Flask REST API design
- **Machine Learning** - Elo rating, collaborative filtering
- **Database Design** - Relational schema with complex queries
- **Game Logic** - Scoring, achievements, leaderboards
- **AI Integration** - Adaptive difficulty, personalization
- **Frontend Development** - Interactive single-page app

## 📜 License

MIT License - See LICENSE file

## 👨‍💻 Author

Portfolio project showcasing full-stack development with AI/ML integration.
