// SkyTrivia Aviation Quiz - Go Microservice
// High-performance quiz API written in Go
// Handles real-time quiz sessions with WebSocket support

package main

import (
	"context"
	"crypto/rand"
	"encoding/hex"
	"encoding/json"
	"fmt"
	"log"
	"math"
	"net/http"
	"os"
	"sort"
	"strings"
	"sync"
	"time"

	"github.com/gorilla/mux"
	"github.com/gorilla/websocket"
)

// ============================================
// CONFIGURATION
// ============================================

type Config struct {
	Port            string
	AllowedOrigins  []string
	SessionTimeout  time.Duration
	MaxQuestionsPerQuiz int
}

func loadConfig() *Config {
	port := os.Getenv("PORT")
	if port == "" {
		port = "8080"
	}
	return &Config{
		Port:            port,
		AllowedOrigins:  []string{"*"},
		SessionTimeout:  30 * time.Minute,
		MaxQuestionsPerQuiz: 50,
	}
}

// ============================================
// DATA MODELS
// ============================================

type Difficulty string
type Category string
type GameMode string

const (
	DifficultyEasy   Difficulty = "easy"
	DifficultyMedium Difficulty = "medium"
	DifficultyHard   Difficulty = "hard"
	DifficultyExpert Difficulty = "expert"
)

const (
	CategoryAirports  Category = "airports"
	CategoryAirlines  Category = "airlines"
	CategoryAircraft  Category = "aircraft"
	CategoryCountries Category = "countries"
	CategoryMixed     Category = "mixed"
)

const (
	ModeClassic  GameMode = "classic"
	ModeMarathon GameMode = "marathon"
	ModeSurvival GameMode = "survival"
)

type Question struct {
	ID            string     `json:"id"`
	Category      Category   `json:"category"`
	Difficulty    Difficulty `json:"difficulty"`
	Text          string     `json:"question"`
	CorrectAnswer string     `json:"correct_answer,omitempty"`
	Options       []string   `json:"options"`
	Hint          string     `json:"hint,omitempty"`
	Fact          string     `json:"fact,omitempty"`
	Points        int        `json:"points"`
	TimeLimit     int        `json:"time_limit"`
}

type QuizResult struct {
	QuestionID    string    `json:"question_id"`
	UserAnswer    string    `json:"user_answer"`
	CorrectAnswer string    `json:"correct_answer"`
	IsCorrect     bool      `json:"is_correct"`
	PointsEarned  int       `json:"points_earned"`
	TimeTaken     float64   `json:"time_taken"`
	AnsweredAt    time.Time `json:"answered_at"`
}

type QuizSession struct {
	ID         string       `json:"session_id"`
	UserID     string       `json:"user_id,omitempty"`
	Category   Category     `json:"category"`
	Difficulty Difficulty   `json:"difficulty"`
	Mode       GameMode     `json:"mode"`
	Questions  []Question   `json:"questions,omitempty"`
	Results    []QuizResult `json:"results"`
	Lives      int          `json:"lives"`
	Score      int          `json:"score"`
	Streak     int          `json:"streak"`
	MaxStreak  int          `json:"max_streak"`
	StartedAt  time.Time    `json:"started_at"`
	EndedAt    *time.Time   `json:"ended_at,omitempty"`
	mu         sync.RWMutex
}

func (s *QuizSession) CurrentIndex() int {
	s.mu.RLock()
	defer s.mu.RUnlock()
	return len(s.Results)
}

func (s *QuizSession) CurrentQuestion() *Question {
	s.mu.RLock()
	defer s.mu.RUnlock()
	idx := len(s.Results)
	if idx >= len(s.Questions) {
		return nil
	}
	return &s.Questions[idx]
}

func (s *QuizSession) IsComplete() bool {
	s.mu.RLock()
	defer s.mu.RUnlock()
	if s.Mode == ModeSurvival && s.Lives <= 0 {
		return true
	}
	return len(s.Results) >= len(s.Questions)
}

func (s *QuizSession) Answer(answer string, timeTaken float64) (*QuizResult, error) {
	s.mu.Lock()
	defer s.mu.Unlock()

	idx := len(s.Results)
	if idx >= len(s.Questions) {
		return nil, fmt.Errorf("no more questions")
	}

	q := s.Questions[idx]
	isCorrect := strings.EqualFold(strings.TrimSpace(answer), strings.TrimSpace(q.CorrectAnswer))

	points := 0
	if isCorrect {
		points = q.Points
		// Time bonus
		if timeTaken < float64(q.TimeLimit)*0.5 {
			points += int(float64(q.Points) * 0.5)
		} else if timeTaken < float64(q.TimeLimit)*0.75 {
			points += int(float64(q.Points) * 0.25)
		}
		s.Streak++
		if s.Streak > s.MaxStreak {
			s.MaxStreak = s.Streak
		}
	} else {
		s.Streak = 0
		if s.Mode == ModeSurvival {
			s.Lives--
		}
	}

	s.Score += points

	result := QuizResult{
		QuestionID:    q.ID,
		UserAnswer:    answer,
		CorrectAnswer: q.CorrectAnswer,
		IsCorrect:     isCorrect,
		PointsEarned:  points,
		TimeTaken:     timeTaken,
		AnsweredAt:    time.Now(),
	}

	s.Results = append(s.Results, result)

	if s.IsComplete() {
		now := time.Now()
		s.EndedAt = &now
	}

	return &result, nil
}

func (s *QuizSession) GetSummary() map[string]interface{} {
	s.mu.RLock()
	defer s.mu.RUnlock()

	correct := 0
	totalTime := 0.0
	for _, r := range s.Results {
		if r.IsCorrect {
			correct++
		}
		totalTime += r.TimeTaken
	}

	accuracy := 0.0
	if len(s.Results) > 0 {
		accuracy = float64(correct) / float64(len(s.Results)) * 100
	}

	return map[string]interface{}{
		"session_id":      s.ID,
		"category":        s.Category,
		"difficulty":      s.Difficulty,
		"mode":            s.Mode,
		"total_questions": len(s.Questions),
		"answered":        len(s.Results),
		"correct":         correct,
		"score":           s.Score,
		"max_streak":      s.MaxStreak,
		"accuracy":        math.Round(accuracy*10) / 10,
		"total_time":      math.Round(totalTime*10) / 10,
		"is_complete":     s.IsComplete(),
	}
}

// ============================================
// PLAYER SKILL MODEL (Elo Rating)
// ============================================

type PlayerSkillModel struct {
	SkillRating     float64            `json:"skill_rating"`
	Confidence      float64            `json:"confidence"`
	CategoryRatings map[Category]float64 `json:"category_ratings"`
	GamesPlayed     int                `json:"games_played"`
	mu              sync.RWMutex
}

func NewPlayerSkillModel() *PlayerSkillModel {
	return &PlayerSkillModel{
		SkillRating: 1000,
		Confidence:  0.5,
		CategoryRatings: map[Category]float64{
			CategoryAirports:  1000,
			CategoryAirlines:  1000,
			CategoryAircraft:  1000,
			CategoryCountries: 1000,
		},
		GamesPlayed: 0,
	}
}

func (p *PlayerSkillModel) UpdateRating(questionDifficulty float64, wasCorrect bool, timeTaken float64, timeLimit int, category Category) float64 {
	p.mu.Lock()
	defer p.mu.Unlock()

	// Expected probability of correct answer (Elo formula)
	expected := 1.0 / (1.0 + math.Pow(10, (questionDifficulty-p.SkillRating)/400))

	// Actual result with time factor
	actual := 0.0
	if wasCorrect {
		actual = 1.0
		timeFactor := math.Max(0, 1-(timeTaken/float64(timeLimit))*0.3)
		actual += timeFactor * 0.2
	}

	// K-factor (learning rate)
	k := 32 * (1 - p.Confidence*0.5)

	// Update ratings
	ratingChange := k * (actual - expected)
	p.SkillRating += ratingChange

	if catRating, exists := p.CategoryRatings[category]; exists {
		p.CategoryRatings[category] = catRating + ratingChange*0.7
	}

	// Update confidence
	p.Confidence = math.Min(0.95, p.Confidence+0.02)
	p.GamesPlayed++

	return ratingChange
}

func (p *PlayerSkillModel) GetRecommendedDifficulty(category Category) float64 {
	p.mu.RLock()
	defer p.mu.RUnlock()

	baseRating := p.SkillRating
	if catRating, exists := p.CategoryRatings[category]; exists {
		baseRating = (p.SkillRating + catRating) / 2
	}

	return baseRating
}

func (p *PlayerSkillModel) PredictSuccessProbability(questionDifficulty float64, category Category) float64 {
	p.mu.RLock()
	defer p.mu.RUnlock()

	effectiveRating := p.SkillRating
	if catRating, exists := p.CategoryRatings[category]; exists {
		effectiveRating = (p.SkillRating + catRating) / 2
	}

	return 1.0 / (1.0 + math.Pow(10, (questionDifficulty-effectiveRating)/400))
}

// ============================================
// LEADERBOARD
// ============================================

type LeaderboardEntry struct {
	UserID    string    `json:"user_id"`
	Username  string    `json:"username"`
	Score     int       `json:"score"`
	Accuracy  float64   `json:"accuracy"`
	Category  Category  `json:"category"`
	Timestamp time.Time `json:"timestamp"`
}

type Leaderboard struct {
	entries []LeaderboardEntry
	mu      sync.RWMutex
}

func NewLeaderboard() *Leaderboard {
	return &Leaderboard{
		entries: make([]LeaderboardEntry, 0),
	}
}

func (l *Leaderboard) AddEntry(entry LeaderboardEntry) {
	l.mu.Lock()
	defer l.mu.Unlock()

	l.entries = append(l.entries, entry)

	// Sort by score descending
	sort.Slice(l.entries, func(i, j int) bool {
		return l.entries[i].Score > l.entries[j].Score
	})

	// Keep top 100
	if len(l.entries) > 100 {
		l.entries = l.entries[:100]
	}
}

func (l *Leaderboard) GetTop(n int, category *Category) []LeaderboardEntry {
	l.mu.RLock()
	defer l.mu.RUnlock()

	var filtered []LeaderboardEntry
	for _, e := range l.entries {
		if category == nil || e.Category == *category {
			filtered = append(filtered, e)
		}
		if len(filtered) >= n {
			break
		}
	}

	return filtered
}

// ============================================
// QUESTION GENERATOR
// ============================================

type QuestionGenerator struct {
	airportData  [][]string
	airlineData  [][]string
	aircraftData [][]string
	countryData  [][]string
}

func NewQuestionGenerator() *QuestionGenerator {
	return &QuestionGenerator{
		airportData: [][]string{
			{"ATL", "Atlanta", "US", "Hartsfield-Jackson", "World's busiest airport"},
			{"DXB", "Dubai", "AE", "Dubai International", "Busiest for international"},
			{"LHR", "London", "GB", "London Heathrow", "Europe's busiest"},
			{"HND", "Tokyo", "JP", "Tokyo Haneda", "Asia's busiest"},
			{"LAX", "Los Angeles", "US", "Los Angeles International", "Iconic Theme Building"},
			{"CDG", "Paris", "FR", "Charles de Gaulle", "Air France hub"},
			{"FRA", "Frankfurt", "DE", "Frankfurt Airport", "Lufthansa hub"},
			{"SIN", "Singapore", "SG", "Singapore Changi", "Best airport award winner"},
			{"AMS", "Amsterdam", "NL", "Amsterdam Schiphol", "Below sea level"},
			{"JFK", "New York", "US", "JFK International", "NYC main international"},
			{"HKG", "Hong Kong", "HK", "Hong Kong International", "On artificial island"},
			{"DOH", "Doha", "QA", "Hamad International", "Qatar Airways hub"},
		},
		airlineData: [][]string{
			{"American Airlines", "AA", "AMERICAN", "Oneworld", "World's largest airline"},
			{"Delta Air Lines", "DL", "DELTA", "SkyTeam", "Operates busiest hub"},
			{"Emirates", "EK", "EMIRATES", "None", "Largest A380 operator"},
			{"British Airways", "BA", "SPEEDBIRD", "Oneworld", "UK flag carrier"},
			{"Lufthansa", "LH", "LUFTHANSA", "Star Alliance", "Europe's largest"},
			{"Singapore Airlines", "SQ", "SINGAPORE", "Star Alliance", "Best rated airline"},
			{"Qatar Airways", "QR", "QATARI", "Oneworld", "Multiple best awards"},
			{"Qantas", "QF", "QANTAS", "Oneworld", "World's oldest airline"},
			{"Turkish Airlines", "TK", "TURKISH", "Star Alliance", "Most countries served"},
			{"Ryanair", "FR", "RYANAIR", "None", "Europe's largest by passengers"},
		},
		aircraftData: [][]string{
			{"Boeing 737-800", "Boeing", "Narrow-body", "2", "Most delivered 737"},
			{"Boeing 777-300ER", "Boeing", "Wide-body", "2", "Most popular widebody"},
			{"Boeing 787-9", "Boeing", "Wide-body", "2", "Dreamliner - 50% composite"},
			{"Airbus A320", "Airbus", "Narrow-body", "2", "Best-selling single-aisle"},
			{"Airbus A350-900", "Airbus", "Wide-body", "2", "53% composite"},
			{"Airbus A380", "Airbus", "Wide-body", "4", "World's largest passenger jet"},
			{"Embraer E190", "Embraer", "Regional Jet", "2", "Popular regional"},
			{"Boeing 747-400", "Boeing", "Wide-body", "4", "Queen of the Skies"},
		},
		countryData: [][]string{
			{"United States", "US", "Washington D.C.", "North America", "USD"},
			{"United Kingdom", "GB", "London", "Europe", "GBP"},
			{"France", "FR", "Paris", "Europe", "EUR"},
			{"Germany", "DE", "Berlin", "Europe", "EUR"},
			{"Japan", "JP", "Tokyo", "Asia", "JPY"},
			{"Australia", "AU", "Canberra", "Oceania", "AUD"},
			{"UAE", "AE", "Abu Dhabi", "Asia", "AED"},
			{"Singapore", "SG", "Singapore", "Asia", "SGD"},
			{"Qatar", "QA", "Doha", "Asia", "QAR"},
			{"Brazil", "BR", "Brasilia", "South America", "BRL"},
		},
	}
}

func (g *QuestionGenerator) generateID() string {
	bytes := make([]byte, 6)
	rand.Read(bytes)
	return hex.EncodeToString(bytes)
}

func (g *QuestionGenerator) getPointsAndTime(diff Difficulty) (int, int) {
	switch diff {
	case DifficultyEasy:
		return 10, 45
	case DifficultyMedium:
		return 15, 30
	case DifficultyHard:
		return 20, 20
	case DifficultyExpert:
		return 30, 15
	default:
		return 15, 30
	}
}

func (g *QuestionGenerator) Generate(category Category, difficulty Difficulty, count int) []Question {
	questions := make([]Question, 0, count)
	points, timeLimit := g.getPointsAndTime(difficulty)

	switch category {
	case CategoryAirports:
		questions = g.generateAirportQuestions(count, difficulty, points, timeLimit)
	case CategoryAirlines:
		questions = g.generateAirlineQuestions(count, difficulty, points, timeLimit)
	case CategoryAircraft:
		questions = g.generateAircraftQuestions(count, difficulty, points, timeLimit)
	case CategoryCountries:
		questions = g.generateCountryQuestions(count, difficulty, points, timeLimit)
	default:
		// Mixed - combine from all categories
		perCat := count / 4
		questions = append(questions, g.generateAirportQuestions(perCat, difficulty, points, timeLimit)...)
		questions = append(questions, g.generateAirlineQuestions(perCat, difficulty, points, timeLimit)...)
		questions = append(questions, g.generateAircraftQuestions(perCat, difficulty, points, timeLimit)...)
		questions = append(questions, g.generateCountryQuestions(count-len(questions), difficulty, points, timeLimit)...)
	}

	// Shuffle questions
	for i := range questions {
		j := i + int(time.Now().UnixNano())%(len(questions)-i)
		questions[i], questions[j] = questions[j], questions[i]
	}

	if len(questions) > count {
		questions = questions[:count]
	}

	return questions
}

func (g *QuestionGenerator) generateAirportQuestions(count int, diff Difficulty, points, timeLimit int) []Question {
	questions := make([]Question, 0)
	allCodes := make([]string, len(g.airportData))
	allCities := make([]string, len(g.airportData))
	
	for i, d := range g.airportData {
		allCodes[i] = d[0]
		allCities[i] = d[1]
	}

	for i := 0; i < count && i < len(g.airportData); i++ {
		data := g.airportData[i]
		iata, city, _, name, fact := data[0], data[1], data[2], data[3], data[4]

		// Generate wrong options
		wrongCodes := g.getWrongOptions(iata, allCodes, 3)
		options := append([]string{iata}, wrongCodes...)
		g.shuffleStrings(options)

		questions = append(questions, Question{
			ID:            g.generateID(),
			Category:      CategoryAirports,
			Difficulty:    diff,
			Text:          fmt.Sprintf("What is the IATA code for %s?", name),
			CorrectAnswer: iata,
			Options:       options,
			Hint:          fmt.Sprintf("Located in %s", city),
			Fact:          fact,
			Points:        points,
			TimeLimit:     timeLimit,
		})
	}

	return questions
}

func (g *QuestionGenerator) generateAirlineQuestions(count int, diff Difficulty, points, timeLimit int) []Question {
	questions := make([]Question, 0)
	allCodes := make([]string, len(g.airlineData))
	alliances := []string{"Star Alliance", "Oneworld", "SkyTeam", "None"}
	
	for i, d := range g.airlineData {
		allCodes[i] = d[1]
	}

	for i := 0; i < count && i < len(g.airlineData); i++ {
		data := g.airlineData[i]
		name, iata, callsign, alliance, fact := data[0], data[1], data[2], data[3], data[4]

		// IATA code question
		wrongCodes := g.getWrongOptions(iata, allCodes, 3)
		options := append([]string{iata}, wrongCodes...)
		g.shuffleStrings(options)

		questions = append(questions, Question{
			ID:            g.generateID(),
			Category:      CategoryAirlines,
			Difficulty:    diff,
			Text:          fmt.Sprintf("What is the IATA code for %s?", name),
			CorrectAnswer: iata,
			Options:       options,
			Hint:          fmt.Sprintf("Callsign: %s", callsign),
			Fact:          fact,
			Points:        points,
			TimeLimit:     timeLimit,
		})

		// Alliance question
		wrongAlliances := g.getWrongOptions(alliance, alliances, 3)
		allianceOpts := append([]string{alliance}, wrongAlliances...)
		g.shuffleStrings(allianceOpts)

		questions = append(questions, Question{
			ID:            g.generateID(),
			Category:      CategoryAirlines,
			Difficulty:    diff,
			Text:          fmt.Sprintf("Which alliance is %s a member of?", name),
			CorrectAnswer: alliance,
			Options:       allianceOpts,
			Hint:          fmt.Sprintf("IATA: %s", iata),
			Fact:          fact,
			Points:        points,
			TimeLimit:     timeLimit,
		})
	}

	return questions
}

func (g *QuestionGenerator) generateAircraftQuestions(count int, diff Difficulty, points, timeLimit int) []Question {
	questions := make([]Question, 0)
	manufacturers := []string{"Boeing", "Airbus", "Embraer", "Bombardier"}
	acTypes := []string{"Narrow-body", "Wide-body", "Regional Jet", "Turboprop"}
	engines := []string{"1", "2", "3", "4"}

	for i := 0; i < count && i < len(g.aircraftData); i++ {
		data := g.aircraftData[i]
		name, mfr, acType, engCount, fact := data[0], data[1], data[2], data[3], data[4]

		// Manufacturer question
		wrongMfr := g.getWrongOptions(mfr, manufacturers, 3)
		mfrOpts := append([]string{mfr}, wrongMfr...)
		g.shuffleStrings(mfrOpts)

		questions = append(questions, Question{
			ID:            g.generateID(),
			Category:      CategoryAircraft,
			Difficulty:    diff,
			Text:          fmt.Sprintf("Who manufactures the %s?", name),
			CorrectAnswer: mfr,
			Options:       mfrOpts,
			Hint:          fmt.Sprintf("Type: %s", acType),
			Fact:          fact,
			Points:        points,
			TimeLimit:     timeLimit,
		})

		// Type question
		wrongTypes := g.getWrongOptions(acType, acTypes, 3)
		typeOpts := append([]string{acType}, wrongTypes...)
		g.shuffleStrings(typeOpts)

		questions = append(questions, Question{
			ID:            g.generateID(),
			Category:      CategoryAircraft,
			Difficulty:    diff,
			Text:          fmt.Sprintf("What type of aircraft is the %s?", name),
			CorrectAnswer: acType,
			Options:       typeOpts,
			Hint:          fmt.Sprintf("Made by %s", mfr),
			Fact:          fact,
			Points:        points,
			TimeLimit:     timeLimit,
		})

		// Engine count question
		wrongEng := g.getWrongOptions(engCount, engines, 3)
		engOpts := append([]string{engCount}, wrongEng...)
		g.shuffleStrings(engOpts)

		questions = append(questions, Question{
			ID:            g.generateID(),
			Category:      CategoryAircraft,
			Difficulty:    diff,
			Text:          fmt.Sprintf("How many engines does the %s have?", name),
			CorrectAnswer: engCount,
			Options:       engOpts,
			Hint:          acType,
			Fact:          fact,
			Points:        points,
			TimeLimit:     timeLimit,
		})
	}

	return questions
}

func (g *QuestionGenerator) generateCountryQuestions(count int, diff Difficulty, points, timeLimit int) []Question {
	questions := make([]Question, 0)
	allCapitals := make([]string, len(g.countryData))
	continents := []string{"North America", "South America", "Europe", "Asia", "Africa", "Oceania"}
	
	for i, d := range g.countryData {
		allCapitals[i] = d[2]
	}

	for i := 0; i < count && i < len(g.countryData); i++ {
		data := g.countryData[i]
		name, code, capital, continent, currency := data[0], data[1], data[2], data[3], data[4]

		// Capital question
		wrongCapitals := g.getWrongOptions(capital, allCapitals, 3)
		capOpts := append([]string{capital}, wrongCapitals...)
		g.shuffleStrings(capOpts)

		questions = append(questions, Question{
			ID:            g.generateID(),
			Category:      CategoryCountries,
			Difficulty:    diff,
			Text:          fmt.Sprintf("What is the capital of %s?", name),
			CorrectAnswer: capital,
			Options:       capOpts,
			Hint:          fmt.Sprintf("ISO code: %s", code),
			Fact:          fmt.Sprintf("Currency: %s", currency),
			Points:        points,
			TimeLimit:     timeLimit,
		})

		// Continent question
		wrongCont := g.getWrongOptions(continent, continents, 3)
		contOpts := append([]string{continent}, wrongCont...)
		g.shuffleStrings(contOpts)

		questions = append(questions, Question{
			ID:            g.generateID(),
			Category:      CategoryCountries,
			Difficulty:    diff,
			Text:          fmt.Sprintf("Which continent is %s in?", name),
			CorrectAnswer: continent,
			Options:       contOpts,
			Hint:          fmt.Sprintf("Capital: %s", capital),
			Fact:          fmt.Sprintf("ISO: %s", code),
			Points:        points,
			TimeLimit:     timeLimit,
		})
	}

	return questions
}

func (g *QuestionGenerator) getWrongOptions(correct string, pool []string, n int) []string {
	wrong := make([]string, 0, n)
	for _, p := range pool {
		if !strings.EqualFold(p, correct) {
			wrong = append(wrong, p)
		}
		if len(wrong) >= n {
			break
		}
	}
	return wrong
}

func (g *QuestionGenerator) shuffleStrings(s []string) {
	for i := range s {
		j := i + int(time.Now().UnixNano())%(len(s)-i)
		s[i], s[j] = s[j], s[i]
	}
}

// ============================================
// HTTP HANDLERS
// ============================================

type Server struct {
	config       *Config
	sessions     map[string]*QuizSession
	sessionsMu   sync.RWMutex
	players      map[string]*PlayerSkillModel
	playersMu    sync.RWMutex
	generator    *QuestionGenerator
	leaderboard  *Leaderboard
	upgrader     websocket.Upgrader
}

func NewServer(config *Config) *Server {
	return &Server{
		config:      config,
		sessions:    make(map[string]*QuizSession),
		players:     make(map[string]*PlayerSkillModel),
		generator:   NewQuestionGenerator(),
		leaderboard: NewLeaderboard(),
		upgrader: websocket.Upgrader{
			CheckOrigin: func(r *http.Request) bool { return true },
		},
	}
}

func (s *Server) getOrCreatePlayer(playerID string) *PlayerSkillModel {
	s.playersMu.Lock()
	defer s.playersMu.Unlock()

	if player, exists := s.players[playerID]; exists {
		return player
	}

	player := NewPlayerSkillModel()
	s.players[playerID] = player
	return player
}

// Handler: Start Quiz
func (s *Server) handleStartQuiz(w http.ResponseWriter, r *http.Request) {
	var req struct {
		Category   string `json:"category"`
		Difficulty string `json:"difficulty"`
		Mode       string `json:"mode"`
		PlayerID   string `json:"player_id"`
	}

	if err := json.NewDecoder(r.Body).Decode(&req); err != nil {
		http.Error(w, "Invalid request", http.StatusBadRequest)
		return
	}

	// Parse settings
	category := Category(req.Category)
	if category == "" {
		category = CategoryMixed
	}

	difficulty := Difficulty(req.Difficulty)
	if difficulty == "" {
		difficulty = DifficultyMedium
	}

	mode := GameMode(req.Mode)
	if mode == "" {
		mode = ModeClassic
	}

	// Determine question count
	questionCount := 10
	switch mode {
	case ModeMarathon:
		questionCount = 25
	case ModeSurvival:
		questionCount = 50
	}

	// Generate session ID
	sessionID := s.generator.generateID() + s.generator.generateID()

	// Generate questions
	questions := s.generator.Generate(category, difficulty, questionCount)

	// Create session
	session := &QuizSession{
		ID:         sessionID,
		UserID:     req.PlayerID,
		Category:   category,
		Difficulty: difficulty,
		Mode:       mode,
		Questions:  questions,
		Results:    make([]QuizResult, 0),
		Lives:      3,
		Score:      0,
		Streak:     0,
		MaxStreak:  0,
		StartedAt:  time.Now(),
	}

	if mode != ModeSurvival {
		session.Lives = 99
	}

	// Store session
	s.sessionsMu.Lock()
	s.sessions[sessionID] = session
	s.sessionsMu.Unlock()

	// Prepare response (without answers)
	firstQuestion := questions[0]
	firstQuestion.CorrectAnswer = ""
	firstQuestion.Hint = ""

	response := map[string]interface{}{
		"session_id":      sessionID,
		"category":        category,
		"difficulty":      difficulty,
		"mode":            mode,
		"total_questions": len(questions),
		"lives":           session.Lives,
		"first_question":  firstQuestion,
	}

	w.Header().Set("Content-Type", "application/json")
	json.NewEncoder(w).Encode(response)
}

// Handler: Get Current Question
func (s *Server) handleGetQuestion(w http.ResponseWriter, r *http.Request) {
	sessionID := r.Header.Get("X-Session-ID")
	if sessionID == "" {
		sessionID = r.URL.Query().Get("session_id")
	}

	s.sessionsMu.RLock()
	session, exists := s.sessions[sessionID]
	s.sessionsMu.RUnlock()

	if !exists {
		http.Error(w, "Session not found", http.StatusNotFound)
		return
	}

	question := session.CurrentQuestion()
	if question == nil {
		response := map[string]interface{}{
			"complete": true,
			"summary":  session.GetSummary(),
		}
		w.Header().Set("Content-Type", "application/json")
		json.NewEncoder(w).Encode(response)
		return
	}

	// Return question without answer
	q := *question
	q.CorrectAnswer = ""

	response := map[string]interface{}{
		"question_number": session.CurrentIndex() + 1,
		"total_questions": len(session.Questions),
		"question":        q,
		"score":           session.Score,
		"streak":          session.Streak,
		"lives":           session.Lives,
	}

	w.Header().Set("Content-Type", "application/json")
	json.NewEncoder(w).Encode(response)
}

// Handler: Submit Answer
func (s *Server) handleAnswer(w http.ResponseWriter, r *http.Request) {
	sessionID := r.Header.Get("X-Session-ID")

	var req struct {
		SessionID string  `json:"session_id"`
		Answer    string  `json:"answer"`
		TimeTaken float64 `json:"time_taken"`
	}

	if err := json.NewDecoder(r.Body).Decode(&req); err != nil {
		http.Error(w, "Invalid request", http.StatusBadRequest)
		return
	}

	if sessionID == "" {
		sessionID = req.SessionID
	}

	s.sessionsMu.RLock()
	session, exists := s.sessions[sessionID]
	s.sessionsMu.RUnlock()

	if !exists {
		http.Error(w, "Session not found", http.StatusNotFound)
		return
	}

	// Get current question before answering
	question := session.CurrentQuestion()
	if question == nil {
		http.Error(w, "No active question", http.StatusBadRequest)
		return
	}

	// Process answer
	result, err := session.Answer(req.Answer, req.TimeTaken)
	if err != nil {
		http.Error(w, err.Error(), http.StatusBadRequest)
		return
	}

	response := map[string]interface{}{
		"is_correct":     result.IsCorrect,
		"correct_answer": question.CorrectAnswer,
		"points_earned":  result.PointsEarned,
		"fact":           question.Fact,
		"score":          session.Score,
		"streak":         session.Streak,
		"lives":          session.Lives,
		"progress": map[string]interface{}{
			"answered": session.CurrentIndex(),
			"total":    len(session.Questions),
			"correct":  session.GetSummary()["correct"],
		},
	}

	// Update player model if logged in
	if session.UserID != "" {
		player := s.getOrCreatePlayer(session.UserID)
		difficultyRating := map[Difficulty]float64{
			DifficultyEasy:   800,
			DifficultyMedium: 1000,
			DifficultyHard:   1200,
			DifficultyExpert: 1400,
		}[session.Difficulty]

		ratingChange := player.UpdateRating(difficultyRating, result.IsCorrect, req.TimeTaken, question.TimeLimit, session.Category)
		response["ai_insight"] = map[string]interface{}{
			"rating_change": math.Round(ratingChange*10) / 10,
			"new_rating":    math.Round(player.SkillRating*10) / 10,
		}
	}

	// Check completion
	if session.IsComplete() {
		response["complete"] = true
		response["summary"] = session.GetSummary()

		// Add to leaderboard
		summary := session.GetSummary()
		s.leaderboard.AddEntry(LeaderboardEntry{
			UserID:    session.UserID,
			Username:  session.UserID,
			Score:     session.Score,
			Accuracy:  summary["accuracy"].(float64),
			Category:  session.Category,
			Timestamp: time.Now(),
		})

		// Cleanup session
		s.sessionsMu.Lock()
		delete(s.sessions, sessionID)
		s.sessionsMu.Unlock()
	} else {
		// Include next question
		nextQ := session.CurrentQuestion()
		if nextQ != nil {
			q := *nextQ
			q.CorrectAnswer = ""
			response["next_question"] = q
		}
	}

	w.Header().Set("Content-Type", "application/json")
	json.NewEncoder(w).Encode(response)
}

// Handler: Get Leaderboard
func (s *Server) handleLeaderboard(w http.ResponseWriter, r *http.Request) {
	limitStr := r.URL.Query().Get("limit")
	limit := 20
	if limitStr != "" {
		fmt.Sscanf(limitStr, "%d", &limit)
	}

	categoryStr := r.URL.Query().Get("category")
	var category *Category
	if categoryStr != "" {
		c := Category(categoryStr)
		category = &c
	}

	entries := s.leaderboard.GetTop(limit, category)

	w.Header().Set("Content-Type", "application/json")
	json.NewEncoder(w).Encode(map[string]interface{}{
		"type":    "global",
		"entries": entries,
	})
}

// Handler: Health Check
func (s *Server) handleHealth(w http.ResponseWriter, r *http.Request) {
	s.sessionsMu.RLock()
	sessionCount := len(s.sessions)
	s.sessionsMu.RUnlock()

	s.playersMu.RLock()
	playerCount := len(s.players)
	s.playersMu.RUnlock()

	response := map[string]interface{}{
		"status":          "healthy",
		"service":         "SkyTrivia Go API",
		"version":         "1.0.0",
		"active_sessions": sessionCount,
		"players":         playerCount,
		"timestamp":       time.Now().Format(time.RFC3339),
	}

	w.Header().Set("Content-Type", "application/json")
	json.NewEncoder(w).Encode(response)
}

// WebSocket Handler for Real-time Updates
func (s *Server) handleWebSocket(w http.ResponseWriter, r *http.Request) {
	conn, err := s.upgrader.Upgrade(w, r, nil)
	if err != nil {
		log.Println("WebSocket upgrade error:", err)
		return
	}
	defer conn.Close()

	sessionID := r.URL.Query().Get("session_id")
	if sessionID == "" {
		conn.WriteJSON(map[string]string{"error": "session_id required"})
		return
	}

	// Send updates when session changes
	ticker := time.NewTicker(100 * time.Millisecond)
	defer ticker.Stop()

	for range ticker.C {
		s.sessionsMu.RLock()
		session, exists := s.sessions[sessionID]
		s.sessionsMu.RUnlock()

		if !exists {
			conn.WriteJSON(map[string]string{"status": "session_ended"})
			return
		}

		// Send session state
		conn.WriteJSON(map[string]interface{}{
			"score":  session.Score,
			"streak": session.Streak,
			"lives":  session.Lives,
		})
	}
}

// ============================================
// MIDDLEWARE
// ============================================

func corsMiddleware(next http.Handler) http.Handler {
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		w.Header().Set("Access-Control-Allow-Origin", "*")
		w.Header().Set("Access-Control-Allow-Methods", "GET, POST, PUT, DELETE, OPTIONS")
		w.Header().Set("Access-Control-Allow-Headers", "Content-Type, X-Session-ID, Authorization")

		if r.Method == "OPTIONS" {
			w.WriteHeader(http.StatusOK)
			return
		}

		next.ServeHTTP(w, r)
	})
}

func loggingMiddleware(next http.Handler) http.Handler {
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		start := time.Now()
		next.ServeHTTP(w, r)
		log.Printf("%s %s %s", r.Method, r.RequestURI, time.Since(start))
	})
}

// ============================================
// MAIN
// ============================================

func main() {
	config := loadConfig()
	server := NewServer(config)

	router := mux.NewRouter()

	// API Routes
	api := router.PathPrefix("/api").Subrouter()
	api.HandleFunc("/quiz/start", server.handleStartQuiz).Methods("POST", "OPTIONS")
	api.HandleFunc("/quiz/question", server.handleGetQuestion).Methods("GET", "OPTIONS")
	api.HandleFunc("/quiz/answer", server.handleAnswer).Methods("POST", "OPTIONS")
	api.HandleFunc("/leaderboard", server.handleLeaderboard).Methods("GET", "OPTIONS")
	api.HandleFunc("/health", server.handleHealth).Methods("GET")

	// WebSocket
	router.HandleFunc("/ws", server.handleWebSocket)

	// Apply middleware
	handler := corsMiddleware(loggingMiddleware(router))

	log.Printf("🚀 SkyTrivia Go API starting on port %s", config.Port)
	log.Printf("📡 Endpoints: /api/quiz/start, /api/quiz/answer, /api/leaderboard")
	log.Printf("🔌 WebSocket: /ws?session_id=XXX")

	if err := http.ListenAndServe(":"+config.Port, handler); err != nil {
		log.Fatal("Server error:", err)
	}
}
