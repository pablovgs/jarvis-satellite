CREATE TABLE perfumes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    brand TEXT NOT NULL,
    concentration TEXT,
    year INTEGER,
    description TEXT,
    UNIQUE(brand, name, concentration)
);

CREATE TABLE notes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE
);

CREATE TABLE perfume_notes (
    perfume_id INTEGER NOT NULL,
    note_id INTEGER NOT NULL,
    position TEXT CHECK(position IN ('top', 'heart', 'base', 'unknown')) DEFAULT 'unknown',
    PRIMARY KEY (perfume_id, note_id),
    FOREIGN KEY (perfume_id) REFERENCES perfumes(id) ON DELETE CASCADE,
    FOREIGN KEY (note_id) REFERENCES notes(id) ON DELETE CASCADE
);

CREATE TABLE perfume_profiles (
    perfume_id INTEGER PRIMARY KEY,
    season TEXT,
    weather TEXT,
    occasion TEXT,
    style TEXT,
    sweetness INTEGER CHECK(sweetness BETWEEN 0 AND 10),
    freshness INTEGER CHECK(freshness BETWEEN 0 AND 10),
    projection INTEGER CHECK(projection BETWEEN 0 AND 10),
    longevity INTEGER CHECK(longevity BETWEEN 0 AND 10), cost_level INTEGER DEFAULT 5, course_score INTEGER DEFAULT 5, daily_score INTEGER DEFAULT 5, date_score INTEGER DEFAULT 5, special_score INTEGER DEFAULT 5, preservation INTEGER DEFAULT 5, usage_cost_sensitivity INTEGER DEFAULT 5,
    FOREIGN KEY (perfume_id) REFERENCES perfumes(id) ON DELETE CASCADE
);

CREATE TABLE wear_history (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    perfume_id INTEGER NOT NULL,
    worn_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    temperature REAL,
    weather TEXT,
    occasion TEXT,
    rating INTEGER CHECK(rating BETWEEN 0 AND 10),
    comment TEXT,
    FOREIGN KEY (perfume_id) REFERENCES perfumes(id) ON DELETE CASCADE
);

CREATE INDEX idx_perfumes_brand ON perfumes(brand);

CREATE INDEX idx_wear_history_perfume ON wear_history(perfume_id);

CREATE INDEX idx_wear_history_date ON wear_history(worn_at);

CREATE TABLE layering_products (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    brand TEXT NOT NULL,
    product_type TEXT NOT NULL DEFAULT 'crème corps',
    notes TEXT,
    sweetness INTEGER,
    freshness INTEGER,
    style TEXT,
    active INTEGER NOT NULL DEFAULT 1
);

CREATE TABLE layering_compatibility (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    perfume_id INTEGER NOT NULL,
    layering_product_id INTEGER NOT NULL,
    score REAL NOT NULL CHECK(score BETWEEN 0 AND 10),
    level TEXT NOT NULL,
    recommendation INTEGER NOT NULL DEFAULT 0 CHECK(recommendation IN (0,1)),
    effect TEXT NOT NULL,
    reason TEXT NOT NULL,
    confidence TEXT NOT NULL,
    basis TEXT NOT NULL,
    source_url TEXT,
    UNIQUE(perfume_id, layering_product_id),
    FOREIGN KEY (perfume_id) REFERENCES perfumes(id) ON DELETE CASCADE,
    FOREIGN KEY (layering_product_id) REFERENCES layering_products(id) ON DELETE CASCADE
);
