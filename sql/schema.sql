-- ============================================
-- SkyTrivia Aviation Quiz Database Schema
-- PostgreSQL / SQLite compatible
-- ============================================

-- Users
CREATE TABLE IF NOT EXISTS users (
    id TEXT PRIMARY KEY,
    username TEXT UNIQUE NOT NULL,
    display_name TEXT NOT NULL,
    email TEXT UNIQUE,
    password_hash TEXT,
    total_score INTEGER DEFAULT 0,
    total_games INTEGER DEFAULT 0,
    total_correct INTEGER DEFAULT 0,
    total_questions INTEGER DEFAULT 0,
    best_score INTEGER DEFAULT 0,
    best_streak INTEGER DEFAULT 0,
    level INTEGER DEFAULT 1,
    xp INTEGER DEFAULT 0,
    skill_rating REAL DEFAULT 1000,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    last_played_at TIMESTAMP
);

-- Quiz Sessions
CREATE TABLE IF NOT EXISTS quiz_sessions (
    id TEXT PRIMARY KEY,
    user_id TEXT REFERENCES users(id),
    category TEXT NOT NULL,
    difficulty TEXT NOT NULL,
    mode TEXT NOT NULL,
    total_questions INTEGER NOT NULL,
    correct_answers INTEGER DEFAULT 0,
    score INTEGER DEFAULT 0,
    max_score INTEGER DEFAULT 0,
    accuracy REAL DEFAULT 0,
    total_time_seconds REAL DEFAULT 0,
    started_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    completed_at TIMESTAMP,
    is_complete INTEGER DEFAULT 0
);

-- Quiz Answers
CREATE TABLE IF NOT EXISTS quiz_answers (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id TEXT NOT NULL REFERENCES quiz_sessions(id),
    question_id TEXT NOT NULL,
    question_text TEXT,
    category TEXT,
    correct_answer TEXT NOT NULL,
    user_answer TEXT NOT NULL,
    is_correct INTEGER NOT NULL,
    points_earned INTEGER DEFAULT 0,
    time_taken_seconds REAL DEFAULT 0,
    answered_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Achievements
CREATE TABLE IF NOT EXISTS achievements (
    id TEXT PRIMARY KEY,
    code TEXT UNIQUE NOT NULL,
    name TEXT NOT NULL,
    description TEXT,
    icon TEXT,
    points INTEGER DEFAULT 0,
    requirement_type TEXT NOT NULL,
    requirement_value INTEGER NOT NULL
);

-- User Achievements
CREATE TABLE IF NOT EXISTS user_achievements (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id TEXT NOT NULL REFERENCES users(id),
    achievement_id TEXT NOT NULL REFERENCES achievements(id),
    earned_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(user_id, achievement_id)
);

-- Player Skill Models (AI)
CREATE TABLE IF NOT EXISTS player_skill_models (
    user_id TEXT PRIMARY KEY REFERENCES users(id),
    skill_rating REAL DEFAULT 1000,
    confidence REAL DEFAULT 0.5,
    airports_rating REAL DEFAULT 1000,
    airlines_rating REAL DEFAULT 1000,
    aircraft_rating REAL DEFAULT 1000,
    countries_rating REAL DEFAULT 1000,
    games_analyzed INTEGER DEFAULT 0,
    last_updated TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Question Statistics (for AI difficulty calibration)
CREATE TABLE IF NOT EXISTS question_stats (
    question_id TEXT PRIMARY KEY,
    times_asked INTEGER DEFAULT 0,
    times_correct INTEGER DEFAULT 0,
    avg_time_seconds REAL DEFAULT 0,
    difficulty_rating REAL DEFAULT 1000,
    last_asked TIMESTAMP
);

-- Daily Challenges
CREATE TABLE IF NOT EXISTS daily_challenges (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    challenge_date DATE UNIQUE NOT NULL,
    category TEXT NOT NULL,
    difficulty TEXT NOT NULL,
    question_count INTEGER DEFAULT 10,
    questions_json TEXT,
    completions INTEGER DEFAULT 0,
    avg_score REAL DEFAULT 0
);

-- Daily Challenge Completions
CREATE TABLE IF NOT EXISTS daily_completions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id TEXT NOT NULL REFERENCES users(id),
    challenge_id INTEGER NOT NULL REFERENCES daily_challenges(id),
    score INTEGER DEFAULT 0,
    completed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(user_id, challenge_id)
);

-- Leaderboard Cache
CREATE TABLE IF NOT EXISTS leaderboard_cache (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    period TEXT NOT NULL, -- 'daily', 'weekly', 'monthly', 'all_time'
    category TEXT DEFAULT 'all',
    user_id TEXT NOT NULL REFERENCES users(id),
    username TEXT NOT NULL,
    score INTEGER NOT NULL,
    rank INTEGER NOT NULL,
    cached_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Indexes
CREATE INDEX IF NOT EXISTS idx_sessions_user ON quiz_sessions(user_id);
CREATE INDEX IF NOT EXISTS idx_sessions_category ON quiz_sessions(category);
CREATE INDEX IF NOT EXISTS idx_answers_session ON quiz_answers(session_id);
CREATE INDEX IF NOT EXISTS idx_user_achievements ON user_achievements(user_id);
CREATE INDEX IF NOT EXISTS idx_leaderboard_period ON leaderboard_cache(period, category);

-- Insert default achievements
INSERT OR IGNORE INTO achievements (id, code, name, description, icon, points, requirement_type, requirement_value) VALUES
('1', 'first_flight', 'First Flight', 'Complete your first quiz', '✈️', 10, 'games', 1),
('2', 'perfect', 'Perfect Landing', 'Score 100% on any quiz', '⭐', 50, 'perfect', 1),
('3', 'speed', 'Speed Demon', 'Complete quiz in under 60s', '⚡', 30, 'speed', 60),
('4', 'streak5', 'On a Roll', '5 correct in a row', '🔥', 20, 'streak', 5),
('5', 'streak10', 'Unstoppable', '10 correct in a row', '💥', 50, 'streak', 10),
('6', 'games10', 'Regular Flyer', 'Complete 10 quizzes', '🎯', 25, 'games', 10),
('7', 'games50', 'Frequent Flyer', 'Complete 50 quizzes', '🏅', 75, 'games', 50),
('8', 'games100', 'Aviation Expert', 'Complete 100 quizzes', '🏆', 150, 'games', 100),
('9', 'score1k', 'Milestone', 'Reach 1,000 total points', '📍', 25, 'score', 1000),
('10', 'score10k', 'High Flyer', 'Reach 10,000 total points', '👑', 100, 'score', 10000),
('11', 'expert', 'Fearless', 'Complete an expert quiz', '💀', 40, 'expert', 1),
('12', 'marathon', 'Marathon Runner', 'Complete marathon mode', '🏃', 30, 'marathon', 1),
('13', 'survivor', 'Survivor', 'Complete survival mode', '💪', 50, 'survival', 1),
('14', 'allcats', 'Well Rounded', 'Play all 4 categories', '🌐', 30, 'categories', 4),
('15', 'daily7', 'Daily Warrior', '7-day streak', '📅', 100, 'daily', 7);

-- Views
CREATE VIEW IF NOT EXISTS user_rankings AS
SELECT 
    u.id,
    u.username,
    u.display_name,
    u.total_score,
    u.total_games,
    u.best_score,
    u.level,
    ROUND(u.total_correct * 100.0 / NULLIF(u.total_questions, 0), 1) as accuracy,
    (SELECT COUNT(*) + 1 FROM users WHERE total_score > u.total_score) as rank
FROM users u
WHERE u.total_games > 0
ORDER BY u.total_score DESC;

CREATE VIEW IF NOT EXISTS question_difficulty AS
SELECT 
    question_id,
    times_asked,
    times_correct,
    ROUND(times_correct * 100.0 / NULLIF(times_asked, 0), 1) as success_rate,
    ROUND(avg_time_seconds, 1) as avg_time,
    difficulty_rating
FROM question_stats
WHERE times_asked >= 5
ORDER BY success_rate ASC;
