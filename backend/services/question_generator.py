"""
Question Generator Service
Generates quiz questions from aviation data.
"""
import random
import hashlib
from datetime import datetime
from typing import List, Dict

from models.quiz_models import Question, QuizCategory, Difficulty


class QuestionGenerator:
    """Generates quiz questions from aviation data."""
    
    POINTS = {Difficulty.EASY: 10, Difficulty.MEDIUM: 15, Difficulty.HARD: 20, Difficulty.EXPERT: 30}
    TIMES = {Difficulty.EASY: 45, Difficulty.MEDIUM: 30, Difficulty.HARD: 20, Difficulty.EXPERT: 15}
    
    # Question templates with data
    AIRPORT_DATA = [
        ("ATL", "KATL", "Atlanta", "US", "Hartsfield-Jackson Atlanta", "World's busiest airport"),
        ("DXB", "OMDB", "Dubai", "AE", "Dubai International", "Busiest for international passengers"),
        ("LHR", "EGLL", "London", "GB", "London Heathrow", "Europe's busiest airport"),
        ("HND", "RJTT", "Tokyo", "JP", "Tokyo Haneda", "Asia's busiest airport"),
        ("LAX", "KLAX", "Los Angeles", "US", "Los Angeles International", "Iconic Theme Building"),
        ("CDG", "LFPG", "Paris", "FR", "Paris Charles de Gaulle", "Air France's main hub"),
        ("DFW", "KDFW", "Dallas", "US", "Dallas/Fort Worth", "Larger than Manhattan"),
        ("AMS", "EHAM", "Amsterdam", "NL", "Amsterdam Schiphol", "Below sea level"),
        ("FRA", "EDDF", "Frankfurt", "DE", "Frankfurt Airport", "Lufthansa's hub"),
        ("IST", "LTFM", "Istanbul", "TR", "Istanbul Airport", "Newest mega-hub"),
        ("SIN", "WSSS", "Singapore", "SG", "Singapore Changi", "Best airport award winner"),
        ("DEN", "KDEN", "Denver", "US", "Denver International", "Largest US airport by area"),
        ("ICN", "RKSI", "Seoul", "KR", "Seoul Incheon", "Built on reclaimed land"),
        ("JFK", "KJFK", "New York", "US", "JFK International", "NYC's main international"),
        ("HKG", "VHHH", "Hong Kong", "HK", "Hong Kong International", "On artificial island"),
        ("PEK", "ZBAA", "Beijing", "CN", "Beijing Capital", "China's main hub"),
        ("SYD", "YSSY", "Sydney", "AU", "Sydney Airport", "Australia's busiest"),
        ("MUC", "EDDM", "Munich", "DE", "Munich Airport", "Has its own brewery"),
        ("MAD", "LEMD", "Madrid", "ES", "Madrid Barajas", "Iberia's hub"),
        ("DOH", "OTHH", "Doha", "QA", "Hamad International", "Qatar Airways hub"),
    ]
    
    AIRLINE_DATA = [
        ("American Airlines", "AA", "AAL", "AMERICAN", "US", "Oneworld", "World's largest airline"),
        ("Delta Air Lines", "DL", "DAL", "DELTA", "US", "SkyTeam", "Operates busiest hub"),
        ("United Airlines", "UA", "UAL", "UNITED", "US", "Star Alliance", "First 787 operator"),
        ("Southwest Airlines", "WN", "SWA", "SOUTHWEST", "US", "None", "World's largest LCC"),
        ("Emirates", "EK", "UAE", "EMIRATES", "AE", "None", "Largest A380 operator"),
        ("British Airways", "BA", "BAW", "SPEEDBIRD", "GB", "Oneworld", "UK flag carrier"),
        ("Lufthansa", "LH", "DLH", "LUFTHANSA", "DE", "Star Alliance", "Europe's largest"),
        ("Air France", "AF", "AFR", "AIRFRANS", "FR", "SkyTeam", "Part of AF-KLM"),
        ("KLM", "KL", "KLM", "KLM", "NL", "SkyTeam", "Oldest airline name"),
        ("Singapore Airlines", "SQ", "SIA", "SINGAPORE", "SG", "Star Alliance", "Best rated airline"),
        ("Qatar Airways", "QR", "QTR", "QATARI", "QA", "Oneworld", "Multiple best airline awards"),
        ("Cathay Pacific", "CX", "CPA", "CATHAY", "HK", "Oneworld", "Hong Kong flag carrier"),
        ("Japan Airlines", "JL", "JAL", "JAPAN AIR", "JP", "Oneworld", "First Asian alliance member"),
        ("Qantas", "QF", "QFA", "QANTAS", "AU", "Oneworld", "World's oldest airline"),
        ("Turkish Airlines", "TK", "THY", "TURKISH", "TR", "Star Alliance", "Most countries served"),
        ("Ryanair", "FR", "RYR", "RYANAIR", "IE", "None", "Europe's largest airline"),
        ("Air Canada", "AC", "ACA", "AIR CANADA", "CA", "Star Alliance", "Canada's largest"),
        ("Korean Air", "KE", "KAL", "KOREAN AIR", "KR", "SkyTeam", "SkyTeam founder"),
        ("Etihad Airways", "EY", "ETD", "ETIHAD", "AE", "None", "Luxury first class"),
        ("AirAsia", "AK", "AXM", "RED CAP", "MY", "None", "World's Best LCC"),
    ]
    
    AIRCRAFT_DATA = [
        ("Boeing 737-800", "Boeing", "Narrow-body", 2, 189, "Most delivered 737"),
        ("Boeing 737 MAX 8", "Boeing", "Narrow-body", 2, 210, "14% more efficient"),
        ("Boeing 747-400", "Boeing", "Wide-body", 4, 524, "Queen of the Skies"),
        ("Boeing 777-300ER", "Boeing", "Wide-body", 2, 550, "Most popular widebody"),
        ("Boeing 787-9", "Boeing", "Wide-body", 2, 406, "Dreamliner - 50% composite"),
        ("Airbus A320", "Airbus", "Narrow-body", 2, 180, "Best-selling single-aisle"),
        ("Airbus A320neo", "Airbus", "Narrow-body", 2, 194, "15% more efficient"),
        ("Airbus A350-900", "Airbus", "Wide-body", 2, 440, "53% composite"),
        ("Airbus A380", "Airbus", "Wide-body", 4, 853, "World's largest passenger jet"),
        ("Embraer E190", "Embraer", "Regional Jet", 2, 114, "Popular regional"),
        ("ATR 72-600", "ATR", "Turboprop", 2, 78, "Best-selling turboprop"),
        ("Boeing 767-300ER", "Boeing", "Wide-body", 2, 351, "Transatlantic workhorse"),
        ("Airbus A330-300", "Airbus", "Wide-body", 2, 440, "Long-haul workhorse"),
        ("Concorde", "Aerospatiale/BAC", "Supersonic", 4, 128, "Only supersonic airliner"),
        ("Boeing 777X", "Boeing", "Wide-body", 2, 426, "Folding wingtips"),
    ]
    
    COUNTRY_DATA = [
        ("United States", "US", "Washington D.C.", "North America", "USD", "US Dollar"),
        ("United Kingdom", "GB", "London", "Europe", "GBP", "Pound Sterling"),
        ("France", "FR", "Paris", "Europe", "EUR", "Euro"),
        ("Germany", "DE", "Berlin", "Europe", "EUR", "Euro"),
        ("Japan", "JP", "Tokyo", "Asia", "JPY", "Yen"),
        ("Australia", "AU", "Canberra", "Oceania", "AUD", "Australian Dollar"),
        ("UAE", "AE", "Abu Dhabi", "Asia", "AED", "Dirham"),
        ("Singapore", "SG", "Singapore", "Asia", "SGD", "Singapore Dollar"),
        ("South Korea", "KR", "Seoul", "Asia", "KRW", "Won"),
        ("Netherlands", "NL", "Amsterdam", "Europe", "EUR", "Euro"),
        ("Spain", "ES", "Madrid", "Europe", "EUR", "Euro"),
        ("Italy", "IT", "Rome", "Europe", "EUR", "Euro"),
        ("Canada", "CA", "Ottawa", "North America", "CAD", "Canadian Dollar"),
        ("Brazil", "BR", "Brasilia", "South America", "BRL", "Real"),
        ("China", "CN", "Beijing", "Asia", "CNY", "Yuan"),
        ("India", "IN", "New Delhi", "Asia", "INR", "Rupee"),
        ("Thailand", "TH", "Bangkok", "Asia", "THB", "Baht"),
        ("Switzerland", "CH", "Bern", "Europe", "CHF", "Swiss Franc"),
        ("Qatar", "QA", "Doha", "Asia", "QAR", "Riyal"),
        ("Kenya", "KE", "Nairobi", "Africa", "KES", "Shilling"),
    ]
    
    def __init__(self):
        self._counter = 0
    
    def _gen_id(self, prefix: str) -> str:
        self._counter += 1
        raw = f"{prefix}_{datetime.now().timestamp()}_{self._counter}"
        return hashlib.md5(raw.encode()).hexdigest()[:12]
    
    def _wrong_opts(self, correct: str, pool: List[str], n: int = 3) -> List[str]:
        available = [x for x in pool if x.lower() != correct.lower()]
        return random.sample(available, min(n, len(available)))
    
    def _shuffle(self, correct: str, wrong: List[str]) -> List[str]:
        opts = [correct] + wrong
        random.shuffle(opts)
        return opts
    
    def generate(self, category: QuizCategory, difficulty: Difficulty, count: int) -> List[Question]:
        """Generate questions for given category and difficulty."""
        generators = {
            QuizCategory.AIRPORTS: self._airport_questions,
            QuizCategory.AIRLINES: self._airline_questions,
            QuizCategory.AIRCRAFT: self._aircraft_questions,
            QuizCategory.COUNTRIES: self._country_questions,
            QuizCategory.MIXED: self._mixed_questions,
        }
        
        gen_func = generators.get(category, self._mixed_questions)
        return gen_func(difficulty, count)
    
    def _airport_questions(self, difficulty: Difficulty, count: int) -> List[Question]:
        questions = []
        data = random.sample(self.AIRPORT_DATA, min(count * 2, len(self.AIRPORT_DATA)))
        
        for iata, icao, city, country, name, fact in data[:count]:
            q_type = random.choice(["iata", "city", "icao"])
            
            if q_type == "iata":
                all_iata = [d[0] for d in self.AIRPORT_DATA]
                wrong = self._wrong_opts(iata, all_iata)
                questions.append(Question(
                    id=self._gen_id("apt"),
                    category=QuizCategory.AIRPORTS,
                    difficulty=difficulty,
                    text=f"What is the IATA code for {name}?",
                    correct_answer=iata,
                    options=self._shuffle(iata, wrong),
                    hint=f"Located in {city}",
                    fact=fact,
                    points=self.POINTS[difficulty],
                    time_limit=self.TIMES[difficulty]
                ))
            elif q_type == "city":
                all_cities = [d[2] for d in self.AIRPORT_DATA]
                wrong = self._wrong_opts(city, all_cities)
                questions.append(Question(
                    id=self._gen_id("apt"),
                    category=QuizCategory.AIRPORTS,
                    difficulty=difficulty,
                    text=f"In which city is {iata} airport located?",
                    correct_answer=city,
                    options=self._shuffle(city, wrong),
                    hint=f"Country code: {country}",
                    fact=fact,
                    points=self.POINTS[difficulty],
                    time_limit=self.TIMES[difficulty]
                ))
            else:
                all_icao = [d[1] for d in self.AIRPORT_DATA]
                wrong = self._wrong_opts(icao, all_icao)
                questions.append(Question(
                    id=self._gen_id("apt"),
                    category=QuizCategory.AIRPORTS,
                    difficulty=Difficulty.HARD,
                    text=f"What is the ICAO code for {name} ({iata})?",
                    correct_answer=icao,
                    options=self._shuffle(icao, wrong),
                    hint="ICAO codes are 4 letters",
                    fact=fact,
                    points=self.POINTS[Difficulty.HARD],
                    time_limit=self.TIMES[Difficulty.HARD]
                ))
        
        return questions[:count]
    
    def _airline_questions(self, difficulty: Difficulty, count: int) -> List[Question]:
        questions = []
        data = random.sample(self.AIRLINE_DATA, min(count * 2, len(self.AIRLINE_DATA)))
        
        for name, iata, icao, callsign, country, alliance, fact in data[:count]:
            q_type = random.choice(["iata", "alliance", "callsign"])
            
            if q_type == "iata":
                all_iata = [d[1] for d in self.AIRLINE_DATA]
                wrong = self._wrong_opts(iata, all_iata)
                questions.append(Question(
                    id=self._gen_id("air"),
                    category=QuizCategory.AIRLINES,
                    difficulty=difficulty,
                    text=f"What is the IATA code for {name}?",
                    correct_answer=iata,
                    options=self._shuffle(iata, wrong),
                    hint=f"Based in {country}",
                    fact=fact,
                    points=self.POINTS[difficulty],
                    time_limit=self.TIMES[difficulty]
                ))
            elif q_type == "alliance":
                alliances = ["Star Alliance", "Oneworld", "SkyTeam", "None"]
                wrong = self._wrong_opts(alliance, alliances)
                questions.append(Question(
                    id=self._gen_id("air"),
                    category=QuizCategory.AIRLINES,
                    difficulty=difficulty,
                    text=f"Which alliance is {name} a member of?",
                    correct_answer=alliance,
                    options=self._shuffle(alliance, wrong),
                    hint=f"IATA code: {iata}",
                    fact=fact,
                    points=self.POINTS[difficulty],
                    time_limit=self.TIMES[difficulty]
                ))
            else:
                all_callsigns = [d[3] for d in self.AIRLINE_DATA]
                wrong = self._wrong_opts(callsign, all_callsigns)
                questions.append(Question(
                    id=self._gen_id("air"),
                    category=QuizCategory.AIRLINES,
                    difficulty=Difficulty.HARD,
                    text=f"What is the radio callsign for {name}?",
                    correct_answer=callsign,
                    options=self._shuffle(callsign, wrong),
                    hint=f"ICAO: {icao}",
                    fact=fact,
                    points=self.POINTS[Difficulty.HARD],
                    time_limit=self.TIMES[Difficulty.HARD]
                ))
        
        return questions[:count]
    
    def _aircraft_questions(self, difficulty: Difficulty, count: int) -> List[Question]:
        questions = []
        data = random.sample(self.AIRCRAFT_DATA, min(count * 2, len(self.AIRCRAFT_DATA)))
        
        for name, mfr, ac_type, engines, pax, fact in data[:count]:
            q_type = random.choice(["manufacturer", "type", "engines"])
            
            if q_type == "manufacturer":
                all_mfr = list(set(d[1] for d in self.AIRCRAFT_DATA))
                wrong = self._wrong_opts(mfr, all_mfr)
                questions.append(Question(
                    id=self._gen_id("acft"),
                    category=QuizCategory.AIRCRAFT,
                    difficulty=difficulty,
                    text=f"Who manufactures the {name}?",
                    correct_answer=mfr,
                    options=self._shuffle(mfr, wrong),
                    hint=f"{ac_type} aircraft",
                    fact=fact,
                    points=self.POINTS[difficulty],
                    time_limit=self.TIMES[difficulty]
                ))
            elif q_type == "type":
                types = ["Narrow-body", "Wide-body", "Regional Jet", "Turboprop", "Supersonic"]
                wrong = self._wrong_opts(ac_type, types)
                questions.append(Question(
                    id=self._gen_id("acft"),
                    category=QuizCategory.AIRCRAFT,
                    difficulty=difficulty,
                    text=f"What type of aircraft is the {name}?",
                    correct_answer=ac_type,
                    options=self._shuffle(ac_type, wrong),
                    hint=f"Capacity: ~{pax} passengers",
                    fact=fact,
                    points=self.POINTS[difficulty],
                    time_limit=self.TIMES[difficulty]
                ))
            else:
                correct = str(engines)
                wrong = [str(e) for e in [1, 2, 3, 4] if str(e) != correct][:3]
                questions.append(Question(
                    id=self._gen_id("acft"),
                    category=QuizCategory.AIRCRAFT,
                    difficulty=difficulty,
                    text=f"How many engines does the {name} have?",
                    correct_answer=correct,
                    options=self._shuffle(correct, wrong),
                    hint=f"Type: {ac_type}",
                    fact=fact,
                    points=self.POINTS[difficulty],
                    time_limit=self.TIMES[difficulty]
                ))
        
        return questions[:count]
    
    def _country_questions(self, difficulty: Difficulty, count: int) -> List[Question]:
        questions = []
        data = random.sample(self.COUNTRY_DATA, min(count * 2, len(self.COUNTRY_DATA)))
        
        for name, code, capital, continent, curr_code, currency in data[:count]:
            q_type = random.choice(["capital", "continent", "currency"])
            
            if q_type == "capital":
                all_capitals = [d[2] for d in self.COUNTRY_DATA]
                wrong = self._wrong_opts(capital, all_capitals)
                questions.append(Question(
                    id=self._gen_id("ctry"),
                    category=QuizCategory.COUNTRIES,
                    difficulty=difficulty,
                    text=f"What is the capital of {name}?",
                    correct_answer=capital,
                    options=self._shuffle(capital, wrong),
                    hint=f"Continent: {continent}",
                    fact=f"ISO code: {code}",
                    points=self.POINTS[difficulty],
                    time_limit=self.TIMES[difficulty]
                ))
            elif q_type == "continent":
                continents = ["North America", "South America", "Europe", "Asia", "Africa", "Oceania"]
                wrong = self._wrong_opts(continent, continents)
                questions.append(Question(
                    id=self._gen_id("ctry"),
                    category=QuizCategory.COUNTRIES,
                    difficulty=difficulty,
                    text=f"Which continent is {name} in?",
                    correct_answer=continent,
                    options=self._shuffle(continent, wrong),
                    hint=f"Capital: {capital}",
                    fact=f"Currency: {currency}",
                    points=self.POINTS[difficulty],
                    time_limit=self.TIMES[difficulty]
                ))
            else:
                all_curr = [d[5] for d in self.COUNTRY_DATA]
                wrong = self._wrong_opts(currency, all_curr)
                questions.append(Question(
                    id=self._gen_id("ctry"),
                    category=QuizCategory.COUNTRIES,
                    difficulty=difficulty,
                    text=f"What currency does {name} use?",
                    correct_answer=currency,
                    options=self._shuffle(currency, wrong),
                    hint=f"Code: {curr_code}",
                    fact=f"Capital: {capital}",
                    points=self.POINTS[difficulty],
                    time_limit=self.TIMES[difficulty]
                ))
        
        return questions[:count]
    
    def _mixed_questions(self, difficulty: Difficulty, count: int) -> List[Question]:
        """Generate mixed questions from all categories."""
        per_cat = max(1, count // 4)
        remainder = count - (per_cat * 4)
        
        questions = []
        questions.extend(self._airport_questions(difficulty, per_cat))
        questions.extend(self._airline_questions(difficulty, per_cat))
        questions.extend(self._aircraft_questions(difficulty, per_cat))
        questions.extend(self._country_questions(difficulty, per_cat + remainder))
        
        random.shuffle(questions)
        return questions[:count]
