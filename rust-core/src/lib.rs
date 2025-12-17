// SkyTrivia Aviation Quiz - Rust Core Engine
// High-performance quiz logic and data structures
// This crate provides the core quiz functionality with maximum performance

use std::collections::HashMap;
use std::sync::{Arc, RwLock};
use std::time::{Duration, Instant, SystemTime};
use serde::{Deserialize, Serialize};
use rand::seq::SliceRandom;
use rand::Rng;

// ============================================
// ENUMS
// ============================================

#[derive(Debug, Clone, Copy, PartialEq, Eq, Hash, Serialize, Deserialize)]
#[serde(rename_all = "lowercase")]
pub enum Difficulty {
    Easy,
    Medium,
    Hard,
    Expert,
}

impl Difficulty {
    pub fn points(&self) -> u32 {
        match self {
            Difficulty::Easy => 10,
            Difficulty::Medium => 15,
            Difficulty::Hard => 20,
            Difficulty::Expert => 30,
        }
    }

    pub fn time_limit_secs(&self) -> u32 {
        match self {
            Difficulty::Easy => 45,
            Difficulty::Medium => 30,
            Difficulty::Hard => 20,
            Difficulty::Expert => 15,
        }
    }

    pub fn rating(&self) -> f64 {
        match self {
            Difficulty::Easy => 800.0,
            Difficulty::Medium => 1000.0,
            Difficulty::Hard => 1200.0,
            Difficulty::Expert => 1400.0,
        }
    }
}

#[derive(Debug, Clone, Copy, PartialEq, Eq, Hash, Serialize, Deserialize)]
#[serde(rename_all = "lowercase")]
pub enum Category {
    Airports,
    Airlines,
    Aircraft,
    Countries,
    Mixed,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "lowercase")]
pub enum GameMode {
    Classic,
    Marathon,
    Survival,
    Daily,
}

impl GameMode {
    pub fn question_count(&self) -> usize {
        match self {
            GameMode::Classic => 10,
            GameMode::Marathon => 25,
            GameMode::Survival => 50,
            GameMode::Daily => 10,
        }
    }

    pub fn initial_lives(&self) -> u32 {
        match self {
            GameMode::Survival => 3,
            _ => u32::MAX,
        }
    }
}

// ============================================
// CORE DATA STRUCTURES
// ============================================

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct Question {
    pub id: String,
    pub category: Category,
    pub difficulty: Difficulty,
    pub text: String,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub correct_answer: Option<String>,
    pub options: Vec<String>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub hint: Option<String>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub fact: Option<String>,
    pub points: u32,
    pub time_limit: u32,
}

impl Question {
    pub fn new(
        category: Category,
        difficulty: Difficulty,
        text: String,
        correct_answer: String,
        options: Vec<String>,
    ) -> Self {
        let id = generate_id();
        let points = difficulty.points();
        let time_limit = difficulty.time_limit_secs();

        Self {
            id,
            category,
            difficulty,
            text,
            correct_answer: Some(correct_answer),
            options,
            hint: None,
            fact: None,
            points,
            time_limit,
        }
    }

    pub fn with_hint(mut self, hint: String) -> Self {
        self.hint = Some(hint);
        self
    }

    pub fn with_fact(mut self, fact: String) -> Self {
        self.fact = Some(fact);
        self
    }

    pub fn check_answer(&self, answer: &str) -> bool {
        self.correct_answer
            .as_ref()
            .map(|correct| correct.eq_ignore_ascii_case(answer.trim()))
            .unwrap_or(false)
    }

    /// Returns a sanitized version without the answer (for client)
    pub fn sanitized(&self) -> Question {
        let mut q = self.clone();
        q.correct_answer = None;
        q.hint = None;
        q
    }
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct QuizResult {
    pub question_id: String,
    pub user_answer: String,
    pub correct_answer: String,
    pub is_correct: bool,
    pub points_earned: u32,
    pub time_taken_ms: u64,
    pub timestamp: u64,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct SessionSummary {
    pub session_id: String,
    pub category: Category,
    pub difficulty: Difficulty,
    pub mode: GameMode,
    pub total_questions: usize,
    pub answered: usize,
    pub correct: usize,
    pub score: u32,
    pub max_streak: u32,
    pub accuracy: f64,
    pub total_time_ms: u64,
    pub is_complete: bool,
}

// ============================================
// QUIZ SESSION
// ============================================

#[derive(Debug)]
pub struct QuizSession {
    pub id: String,
    pub user_id: Option<String>,
    pub category: Category,
    pub difficulty: Difficulty,
    pub mode: GameMode,
    pub questions: Vec<Question>,
    pub results: Vec<QuizResult>,
    pub lives: u32,
    pub score: u32,
    pub streak: u32,
    pub max_streak: u32,
    pub started_at: Instant,
    pub ended_at: Option<Instant>,
}

impl QuizSession {
    pub fn new(
        category: Category,
        difficulty: Difficulty,
        mode: GameMode,
        questions: Vec<Question>,
        user_id: Option<String>,
    ) -> Self {
        let id = format!("{}{}", generate_id(), generate_id());
        let lives = mode.initial_lives();

        Self {
            id,
            user_id,
            category,
            difficulty,
            mode,
            questions,
            results: Vec::new(),
            lives,
            score: 0,
            streak: 0,
            max_streak: 0,
            started_at: Instant::now(),
            ended_at: None,
        }
    }

    pub fn current_index(&self) -> usize {
        self.results.len()
    }

    pub fn current_question(&self) -> Option<&Question> {
        self.questions.get(self.current_index())
    }

    pub fn is_complete(&self) -> bool {
        if self.mode == GameMode::Survival && self.lives == 0 {
            return true;
        }
        self.current_index() >= self.questions.len()
    }

    pub fn answer(&mut self, user_answer: &str, time_taken_ms: u64) -> Result<QuizResult, &'static str> {
        let question = self.current_question().ok_or("No active question")?;
        
        let is_correct = question.check_answer(user_answer);
        let correct_answer = question.correct_answer.clone().unwrap_or_default();
        
        let mut points_earned = 0u32;
        
        if is_correct {
            points_earned = question.points;
            
            // Time bonus calculation
            let time_limit_ms = (question.time_limit * 1000) as u64;
            if time_taken_ms < time_limit_ms / 2 {
                points_earned += question.points / 2;
            } else if time_taken_ms < (time_limit_ms * 3) / 4 {
                points_earned += question.points / 4;
            }
            
            self.streak += 1;
            self.max_streak = self.max_streak.max(self.streak);
        } else {
            self.streak = 0;
            if self.mode == GameMode::Survival && self.lives > 0 {
                self.lives -= 1;
            }
        }
        
        self.score += points_earned;
        
        let result = QuizResult {
            question_id: question.id.clone(),
            user_answer: user_answer.to_string(),
            correct_answer,
            is_correct,
            points_earned,
            time_taken_ms,
            timestamp: current_timestamp(),
        };
        
        self.results.push(result.clone());
        
        if self.is_complete() {
            self.ended_at = Some(Instant::now());
        }
        
        Ok(result)
    }

    pub fn get_summary(&self) -> SessionSummary {
        let correct = self.results.iter().filter(|r| r.is_correct).count();
        let total_time_ms: u64 = self.results.iter().map(|r| r.time_taken_ms).sum();
        let accuracy = if self.results.is_empty() {
            0.0
        } else {
            (correct as f64 / self.results.len() as f64) * 100.0
        };

        SessionSummary {
            session_id: self.id.clone(),
            category: self.category,
            difficulty: self.difficulty,
            mode: self.mode,
            total_questions: self.questions.len(),
            answered: self.results.len(),
            correct,
            score: self.score,
            max_streak: self.max_streak,
            accuracy: (accuracy * 10.0).round() / 10.0,
            total_time_ms,
            is_complete: self.is_complete(),
        }
    }
}

// ============================================
// PLAYER SKILL MODEL (ELO RATING)
// ============================================

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct PlayerSkillModel {
    pub skill_rating: f64,
    pub confidence: f64,
    pub category_ratings: HashMap<Category, f64>,
    pub games_played: u32,
    pub total_questions: u32,
    pub total_correct: u32,
}

impl Default for PlayerSkillModel {
    fn default() -> Self {
        let mut category_ratings = HashMap::new();
        category_ratings.insert(Category::Airports, 1000.0);
        category_ratings.insert(Category::Airlines, 1000.0);
        category_ratings.insert(Category::Aircraft, 1000.0);
        category_ratings.insert(Category::Countries, 1000.0);

        Self {
            skill_rating: 1000.0,
            confidence: 0.5,
            category_ratings,
            games_played: 0,
            total_questions: 0,
            total_correct: 0,
        }
    }
}

impl PlayerSkillModel {
    pub fn new() -> Self {
        Self::default()
    }

    /// Update rating based on question result
    /// Returns the rating change
    pub fn update_rating(
        &mut self,
        question_difficulty: f64,
        was_correct: bool,
        time_taken_ms: u64,
        time_limit_ms: u64,
        category: Category,
    ) -> f64 {
        // Expected probability (Elo formula)
        let expected = 1.0 / (1.0 + 10.0_f64.powf((question_difficulty - self.skill_rating) / 400.0));

        // Actual result with time factor
        let time_factor = (1.0 - (time_taken_ms as f64 / time_limit_ms as f64) * 0.3).max(0.0);
        let actual = if was_correct {
            1.0 + time_factor * 0.2
        } else {
            0.0
        };

        // K-factor (learning rate) - higher when confidence is low
        let k = 32.0 * (1.0 - self.confidence * 0.5);

        // Calculate rating change
        let rating_change = k * (actual - expected);

        // Update ratings
        self.skill_rating += rating_change;
        
        if let Some(cat_rating) = self.category_ratings.get_mut(&category) {
            *cat_rating += rating_change * 0.7;
        }

        // Update confidence
        self.confidence = (self.confidence + 0.02).min(0.95);
        
        // Update stats
        self.total_questions += 1;
        if was_correct {
            self.total_correct += 1;
        }

        rating_change
    }

    pub fn get_recommended_difficulty(&self, category: Option<Category>) -> f64 {
        let base_rating = match category {
            Some(cat) => {
                let cat_rating = self.category_ratings.get(&cat).copied().unwrap_or(1000.0);
                (self.skill_rating + cat_rating) / 2.0
            }
            None => self.skill_rating,
        };

        // Add some variance for unpredictability
        let variance = 100.0 * (1.0 - self.confidence);
        let mut rng = rand::thread_rng();
        base_rating + rng.gen_range(-variance..variance)
    }

    pub fn predict_success_probability(&self, question_difficulty: f64, category: Category) -> f64 {
        let effective_rating = {
            let cat_rating = self.category_ratings.get(&category).copied().unwrap_or(1000.0);
            (self.skill_rating + cat_rating) / 2.0
        };

        1.0 / (1.0 + 10.0_f64.powf((question_difficulty - effective_rating) / 400.0))
    }

    pub fn get_weak_categories(&self) -> Vec<Category> {
        let avg_rating: f64 = self.category_ratings.values().sum::<f64>() 
            / self.category_ratings.len() as f64;
        
        self.category_ratings
            .iter()
            .filter(|(_, &rating)| rating < avg_rating - 50.0)
            .map(|(&cat, _)| cat)
            .collect()
    }

    pub fn accuracy(&self) -> f64 {
        if self.total_questions == 0 {
            0.0
        } else {
            (self.total_correct as f64 / self.total_questions as f64) * 100.0
        }
    }
}

// ============================================
// QUESTION GENERATOR
// ============================================

pub struct QuestionGenerator {
    airport_data: Vec<AirportData>,
    airline_data: Vec<AirlineData>,
    aircraft_data: Vec<AircraftData>,
    country_data: Vec<CountryData>,
}

#[derive(Clone)]
struct AirportData {
    iata: String,
    city: String,
    country: String,
    name: String,
    fact: String,
}

#[derive(Clone)]
struct AirlineData {
    name: String,
    iata: String,
    callsign: String,
    alliance: String,
    fact: String,
}

#[derive(Clone)]
struct AircraftData {
    name: String,
    manufacturer: String,
    aircraft_type: String,
    engines: u8,
    fact: String,
}

#[derive(Clone)]
struct CountryData {
    name: String,
    code: String,
    capital: String,
    continent: String,
    currency: String,
}

impl Default for QuestionGenerator {
    fn default() -> Self {
        Self::new()
    }
}

impl QuestionGenerator {
    pub fn new() -> Self {
        Self {
            airport_data: vec![
                AirportData { iata: "ATL".into(), city: "Atlanta".into(), country: "US".into(), name: "Hartsfield-Jackson".into(), fact: "World's busiest airport".into() },
                AirportData { iata: "DXB".into(), city: "Dubai".into(), country: "AE".into(), name: "Dubai International".into(), fact: "Busiest for international passengers".into() },
                AirportData { iata: "LHR".into(), city: "London".into(), country: "GB".into(), name: "London Heathrow".into(), fact: "Europe's busiest airport".into() },
                AirportData { iata: "HND".into(), city: "Tokyo".into(), country: "JP".into(), name: "Tokyo Haneda".into(), fact: "Asia's busiest airport".into() },
                AirportData { iata: "LAX".into(), city: "Los Angeles".into(), country: "US".into(), name: "Los Angeles International".into(), fact: "Iconic Theme Building".into() },
                AirportData { iata: "CDG".into(), city: "Paris".into(), country: "FR".into(), name: "Charles de Gaulle".into(), fact: "Air France hub".into() },
                AirportData { iata: "SIN".into(), city: "Singapore".into(), country: "SG".into(), name: "Singapore Changi".into(), fact: "Best airport award winner".into() },
                AirportData { iata: "FRA".into(), city: "Frankfurt".into(), country: "DE".into(), name: "Frankfurt Airport".into(), fact: "Lufthansa hub".into() },
                AirportData { iata: "AMS".into(), city: "Amsterdam".into(), country: "NL".into(), name: "Amsterdam Schiphol".into(), fact: "Below sea level".into() },
                AirportData { iata: "JFK".into(), city: "New York".into(), country: "US".into(), name: "JFK International".into(), fact: "NYC main international".into() },
            ],
            airline_data: vec![
                AirlineData { name: "American Airlines".into(), iata: "AA".into(), callsign: "AMERICAN".into(), alliance: "Oneworld".into(), fact: "World's largest airline".into() },
                AirlineData { name: "Delta Air Lines".into(), iata: "DL".into(), callsign: "DELTA".into(), alliance: "SkyTeam".into(), fact: "Operates busiest hub".into() },
                AirlineData { name: "Emirates".into(), iata: "EK".into(), callsign: "EMIRATES".into(), alliance: "None".into(), fact: "Largest A380 operator".into() },
                AirlineData { name: "British Airways".into(), iata: "BA".into(), callsign: "SPEEDBIRD".into(), alliance: "Oneworld".into(), fact: "UK flag carrier".into() },
                AirlineData { name: "Lufthansa".into(), iata: "LH".into(), callsign: "LUFTHANSA".into(), alliance: "Star Alliance".into(), fact: "Europe's largest".into() },
                AirlineData { name: "Singapore Airlines".into(), iata: "SQ".into(), callsign: "SINGAPORE".into(), alliance: "Star Alliance".into(), fact: "Best rated airline".into() },
                AirlineData { name: "Qatar Airways".into(), iata: "QR".into(), callsign: "QATARI".into(), alliance: "Oneworld".into(), fact: "Multiple best awards".into() },
                AirlineData { name: "Qantas".into(), iata: "QF".into(), callsign: "QANTAS".into(), alliance: "Oneworld".into(), fact: "World's oldest airline".into() },
            ],
            aircraft_data: vec![
                AircraftData { name: "Boeing 737-800".into(), manufacturer: "Boeing".into(), aircraft_type: "Narrow-body".into(), engines: 2, fact: "Most delivered 737".into() },
                AircraftData { name: "Boeing 777-300ER".into(), manufacturer: "Boeing".into(), aircraft_type: "Wide-body".into(), engines: 2, fact: "Most popular widebody".into() },
                AircraftData { name: "Boeing 787-9".into(), manufacturer: "Boeing".into(), aircraft_type: "Wide-body".into(), engines: 2, fact: "50% composite".into() },
                AircraftData { name: "Airbus A320".into(), manufacturer: "Airbus".into(), aircraft_type: "Narrow-body".into(), engines: 2, fact: "Best-selling single-aisle".into() },
                AircraftData { name: "Airbus A350-900".into(), manufacturer: "Airbus".into(), aircraft_type: "Wide-body".into(), engines: 2, fact: "53% composite".into() },
                AircraftData { name: "Airbus A380".into(), manufacturer: "Airbus".into(), aircraft_type: "Wide-body".into(), engines: 4, fact: "World's largest passenger jet".into() },
                AircraftData { name: "Boeing 747-400".into(), manufacturer: "Boeing".into(), aircraft_type: "Wide-body".into(), engines: 4, fact: "Queen of the Skies".into() },
            ],
            country_data: vec![
                CountryData { name: "United States".into(), code: "US".into(), capital: "Washington D.C.".into(), continent: "North America".into(), currency: "USD".into() },
                CountryData { name: "United Kingdom".into(), code: "GB".into(), capital: "London".into(), continent: "Europe".into(), currency: "GBP".into() },
                CountryData { name: "France".into(), code: "FR".into(), capital: "Paris".into(), continent: "Europe".into(), currency: "EUR".into() },
                CountryData { name: "Germany".into(), code: "DE".into(), capital: "Berlin".into(), continent: "Europe".into(), currency: "EUR".into() },
                CountryData { name: "Japan".into(), code: "JP".into(), capital: "Tokyo".into(), continent: "Asia".into(), currency: "JPY".into() },
                CountryData { name: "Australia".into(), code: "AU".into(), capital: "Canberra".into(), continent: "Oceania".into(), currency: "AUD".into() },
                CountryData { name: "UAE".into(), code: "AE".into(), capital: "Abu Dhabi".into(), continent: "Asia".into(), currency: "AED".into() },
                CountryData { name: "Singapore".into(), code: "SG".into(), capital: "Singapore".into(), continent: "Asia".into(), currency: "SGD".into() },
            ],
        }
    }

    pub fn generate(&self, category: Category, difficulty: Difficulty, count: usize) -> Vec<Question> {
        match category {
            Category::Airports => self.generate_airport_questions(difficulty, count),
            Category::Airlines => self.generate_airline_questions(difficulty, count),
            Category::Aircraft => self.generate_aircraft_questions(difficulty, count),
            Category::Countries => self.generate_country_questions(difficulty, count),
            Category::Mixed => self.generate_mixed_questions(difficulty, count),
        }
    }

    fn generate_airport_questions(&self, difficulty: Difficulty, count: usize) -> Vec<Question> {
        let mut questions = Vec::new();
        let mut rng = rand::thread_rng();
        let all_codes: Vec<&str> = self.airport_data.iter().map(|a| a.iata.as_str()).collect();

        for airport in self.airport_data.iter().take(count) {
            let wrong_opts: Vec<String> = all_codes
                .iter()
                .filter(|&&c| c != airport.iata)
                .take(3)
                .map(|&s| s.to_string())
                .collect();

            let mut options = vec![airport.iata.clone()];
            options.extend(wrong_opts);
            options.shuffle(&mut rng);

            let q = Question::new(
                Category::Airports,
                difficulty,
                format!("What is the IATA code for {}?", airport.name),
                airport.iata.clone(),
                options,
            )
            .with_hint(format!("Located in {}", airport.city))
            .with_fact(airport.fact.clone());

            questions.push(q);
        }

        questions.shuffle(&mut rng);
        questions
    }

    fn generate_airline_questions(&self, difficulty: Difficulty, count: usize) -> Vec<Question> {
        let mut questions = Vec::new();
        let mut rng = rand::thread_rng();
        let alliances = vec!["Star Alliance", "Oneworld", "SkyTeam", "None"];

        for airline in self.airline_data.iter().take(count) {
            // Alliance question
            let wrong_alliances: Vec<String> = alliances
                .iter()
                .filter(|&&a| a != airline.alliance)
                .take(3)
                .map(|&s| s.to_string())
                .collect();

            let mut options = vec![airline.alliance.clone()];
            options.extend(wrong_alliances);
            options.shuffle(&mut rng);

            let q = Question::new(
                Category::Airlines,
                difficulty,
                format!("Which alliance is {} a member of?", airline.name),
                airline.alliance.clone(),
                options,
            )
            .with_hint(format!("IATA: {}", airline.iata))
            .with_fact(airline.fact.clone());

            questions.push(q);
        }

        questions.shuffle(&mut rng);
        questions
    }

    fn generate_aircraft_questions(&self, difficulty: Difficulty, count: usize) -> Vec<Question> {
        let mut questions = Vec::new();
        let mut rng = rand::thread_rng();
        let manufacturers = vec!["Boeing", "Airbus", "Embraer", "Bombardier"];

        for aircraft in self.aircraft_data.iter().take(count) {
            // Manufacturer question
            let wrong_mfr: Vec<String> = manufacturers
                .iter()
                .filter(|&&m| m != aircraft.manufacturer)
                .take(3)
                .map(|&s| s.to_string())
                .collect();

            let mut options = vec![aircraft.manufacturer.clone()];
            options.extend(wrong_mfr);
            options.shuffle(&mut rng);

            let q = Question::new(
                Category::Aircraft,
                difficulty,
                format!("Who manufactures the {}?", aircraft.name),
                aircraft.manufacturer.clone(),
                options,
            )
            .with_hint(format!("Type: {}", aircraft.aircraft_type))
            .with_fact(aircraft.fact.clone());

            questions.push(q);

            // Engine count question
            let engine_opts: Vec<String> = vec!["1", "2", "3", "4"]
                .into_iter()
                .map(String::from)
                .collect();

            let q2 = Question::new(
                Category::Aircraft,
                difficulty,
                format!("How many engines does the {} have?", aircraft.name),
                aircraft.engines.to_string(),
                engine_opts,
            )
            .with_hint(aircraft.aircraft_type.clone())
            .with_fact(aircraft.fact.clone());

            questions.push(q2);
        }

        questions.shuffle(&mut rng);
        questions.truncate(count);
        questions
    }

    fn generate_country_questions(&self, difficulty: Difficulty, count: usize) -> Vec<Question> {
        let mut questions = Vec::new();
        let mut rng = rand::thread_rng();
        let continents = vec!["North America", "South America", "Europe", "Asia", "Africa", "Oceania"];
        let all_capitals: Vec<&str> = self.country_data.iter().map(|c| c.capital.as_str()).collect();

        for country in self.country_data.iter().take(count) {
            // Capital question
            let wrong_caps: Vec<String> = all_capitals
                .iter()
                .filter(|&&c| c != country.capital)
                .take(3)
                .map(|&s| s.to_string())
                .collect();

            let mut options = vec![country.capital.clone()];
            options.extend(wrong_caps);
            options.shuffle(&mut rng);

            let q = Question::new(
                Category::Countries,
                difficulty,
                format!("What is the capital of {}?", country.name),
                country.capital.clone(),
                options,
            )
            .with_hint(format!("Continent: {}", country.continent))
            .with_fact(format!("Currency: {}", country.currency));

            questions.push(q);

            // Continent question
            let wrong_cont: Vec<String> = continents
                .iter()
                .filter(|&&c| c != country.continent)
                .take(3)
                .map(|&s| s.to_string())
                .collect();

            let mut cont_options = vec![country.continent.clone()];
            cont_options.extend(wrong_cont);
            cont_options.shuffle(&mut rng);

            let q2 = Question::new(
                Category::Countries,
                difficulty,
                format!("Which continent is {} in?", country.name),
                country.continent.clone(),
                cont_options,
            )
            .with_hint(format!("Capital: {}", country.capital))
            .with_fact(format!("ISO code: {}", country.code));

            questions.push(q2);
        }

        questions.shuffle(&mut rng);
        questions.truncate(count);
        questions
    }

    fn generate_mixed_questions(&self, difficulty: Difficulty, count: usize) -> Vec<Question> {
        let per_cat = count / 4;
        let mut questions = Vec::new();
        
        questions.extend(self.generate_airport_questions(difficulty, per_cat));
        questions.extend(self.generate_airline_questions(difficulty, per_cat));
        questions.extend(self.generate_aircraft_questions(difficulty, per_cat));
        questions.extend(self.generate_country_questions(difficulty, count - questions.len()));
        
        let mut rng = rand::thread_rng();
        questions.shuffle(&mut rng);
        questions.truncate(count);
        questions
    }
}

// ============================================
// SESSION MANAGER
// ============================================

pub struct SessionManager {
    sessions: Arc<RwLock<HashMap<String, QuizSession>>>,
    players: Arc<RwLock<HashMap<String, PlayerSkillModel>>>,
    generator: QuestionGenerator,
}

impl SessionManager {
    pub fn new() -> Self {
        Self {
            sessions: Arc::new(RwLock::new(HashMap::new())),
            players: Arc::new(RwLock::new(HashMap::new())),
            generator: QuestionGenerator::new(),
        }
    }

    pub fn create_session(
        &self,
        category: Category,
        difficulty: Difficulty,
        mode: GameMode,
        user_id: Option<String>,
    ) -> String {
        let count = mode.question_count();
        let questions = self.generator.generate(category, difficulty, count);
        let session = QuizSession::new(category, difficulty, mode, questions, user_id);
        let session_id = session.id.clone();

        let mut sessions = self.sessions.write().unwrap();
        sessions.insert(session_id.clone(), session);

        session_id
    }

    pub fn get_session(&self, session_id: &str) -> Option<QuizSession> {
        let sessions = self.sessions.read().unwrap();
        sessions.get(session_id).cloned()
    }

    pub fn answer(
        &self,
        session_id: &str,
        answer: &str,
        time_taken_ms: u64,
    ) -> Result<QuizResult, &'static str> {
        let mut sessions = self.sessions.write().unwrap();
        let session = sessions.get_mut(session_id).ok_or("Session not found")?;
        session.answer(answer, time_taken_ms)
    }

    pub fn get_or_create_player(&self, player_id: &str) -> PlayerSkillModel {
        let mut players = self.players.write().unwrap();
        players
            .entry(player_id.to_string())
            .or_insert_with(PlayerSkillModel::new)
            .clone()
    }

    pub fn update_player(&self, player_id: &str, model: PlayerSkillModel) {
        let mut players = self.players.write().unwrap();
        players.insert(player_id.to_string(), model);
    }

    pub fn cleanup_old_sessions(&self, max_age: Duration) {
        let mut sessions = self.sessions.write().unwrap();
        sessions.retain(|_, session| session.started_at.elapsed() < max_age);
    }
}

impl Default for SessionManager {
    fn default() -> Self {
        Self::new()
    }
}

// ============================================
// UTILITY FUNCTIONS
// ============================================

fn generate_id() -> String {
    use rand::Rng;
    let mut rng = rand::thread_rng();
    let bytes: [u8; 6] = rng.gen();
    hex::encode(bytes)
}

fn current_timestamp() -> u64 {
    SystemTime::now()
        .duration_since(SystemTime::UNIX_EPOCH)
        .unwrap()
        .as_secs()
}

// ============================================
// TESTS
// ============================================

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn test_question_check_answer() {
        let q = Question::new(
            Category::Airports,
            Difficulty::Medium,
            "Test question".to_string(),
            "ATL".to_string(),
            vec!["ATL".to_string(), "LAX".to_string()],
        );

        assert!(q.check_answer("ATL"));
        assert!(q.check_answer("atl"));
        assert!(q.check_answer(" ATL "));
        assert!(!q.check_answer("LAX"));
    }

    #[test]
    fn test_quiz_session() {
        let questions = vec![
            Question::new(Category::Airports, Difficulty::Easy, "Q1".into(), "A".into(), vec!["A".into(), "B".into()]),
            Question::new(Category::Airports, Difficulty::Easy, "Q2".into(), "B".into(), vec!["A".into(), "B".into()]),
        ];

        let mut session = QuizSession::new(Category::Airports, Difficulty::Easy, GameMode::Classic, questions, None);

        assert_eq!(session.current_index(), 0);
        assert!(!session.is_complete());

        let result = session.answer("A", 5000).unwrap();
        assert!(result.is_correct);
        assert!(result.points_earned > 0);
        assert_eq!(session.streak, 1);

        let result = session.answer("A", 5000).unwrap(); // Wrong answer
        assert!(!result.is_correct);
        assert_eq!(session.streak, 0);

        assert!(session.is_complete());
    }

    #[test]
    fn test_player_skill_model() {
        let mut model = PlayerSkillModel::new();
        assert_eq!(model.skill_rating, 1000.0);

        // Correct answer should increase rating
        let change = model.update_rating(1000.0, true, 5000, 30000, Category::Airports);
        assert!(change > 0.0);
        assert!(model.skill_rating > 1000.0);

        // Wrong answer should decrease rating
        let initial = model.skill_rating;
        let change = model.update_rating(1000.0, false, 5000, 30000, Category::Airports);
        assert!(change < 0.0);
        assert!(model.skill_rating < initial);
    }

    #[test]
    fn test_question_generator() {
        let gen = QuestionGenerator::new();
        
        let questions = gen.generate(Category::Mixed, Difficulty::Medium, 10);
        assert_eq!(questions.len(), 10);
        
        for q in &questions {
            assert!(!q.text.is_empty());
            assert!(!q.options.is_empty());
            assert!(q.correct_answer.is_some());
        }
    }
}

// ============================================
// LIBRARY ENTRY POINT
// ============================================

pub fn create_quiz_engine() -> SessionManager {
    SessionManager::new()
}
