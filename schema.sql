-- ============================================
-- OOAK MARKETPLACE SCHEMA — GHANA (Phase 1)
-- ============================================

-- Drop old tables (only if starting fresh)
DROP TABLE IF EXISTS request_broadcasts CASCADE;
DROP TABLE IF EXISTS deals CASCADE;
DROP TABLE IF EXISTS requests CASCADE;
DROP TABLE IF EXISTS seller_categories CASCADE;
DROP TABLE IF EXISTS categories CASCADE;
DROP TABLE IF EXISTS sellers CASCADE;
DROP TABLE IF EXISTS users CASCADE;
DROP TABLE IF EXISTS messages CASCADE;
DROP TABLE IF EXISTS admin_state CASCADE;
DROP TABLE IF EXISTS processed_messages CASCADE;
DROP TABLE IF EXISTS failed_messages CASCADE;
DROP TABLE IF EXISTS region_distances CASCADE;
DROP TABLE IF EXISTS regions CASCADE;

-- ============================================
-- GHANA REGIONS
-- ============================================
CREATE TABLE regions (
    id SERIAL PRIMARY KEY,
    code TEXT UNIQUE NOT NULL,
    name TEXT NOT NULL,
    capital TEXT,
    active BOOLEAN DEFAULT TRUE
);

INSERT INTO regions (code, name, capital) VALUES
('GAR', 'Greater Accra', 'Accra'),
('ASH', 'Ashanti', 'Kumasi'),
('WR',  'Western', 'Sekondi-Takoradi'),
('WNR', 'Western North', 'Sefwi Wiawso'),
('CR',  'Central', 'Cape Coast'),
('ER',  'Eastern', 'Koforidua'),
('VR',  'Volta', 'Ho'),
('OTI', 'Oti', 'Dambai'),
('NR',  'Northern', 'Tamale'),
('NER', 'North East', 'Nalerigu'),
('SAV', 'Savannah', 'Damongo'),
('UER', 'Upper East', 'Bolgatanga'),
('UWR', 'Upper West', 'Wa'),
('BR',  'Bono', 'Sunyani'),
('BER', 'Bono East', 'Techiman'),
('AHR', 'Ahafo', 'Goaso');

-- ============================================
-- REGION DISTANCES
-- ============================================
CREATE TABLE region_distances (
    id SERIAL PRIMARY KEY,
    from_region TEXT NOT NULL,
    to_region TEXT NOT NULL,
    distance_km INTEGER,
    UNIQUE(from_region, to_region)
);

INSERT INTO region_distances (from_region, to_region, distance_km) VALUES
('GAR', 'GAR', 0), ('GAR', 'ASH', 250), ('GAR', 'WR', 220),
('GAR', 'WNR', 320), ('GAR', 'CR', 150), ('GAR', 'ER', 80),
('GAR', 'VR', 130), ('GAR', 'OTI', 280), ('GAR', 'NR', 620),
('GAR', 'NER', 680), ('GAR', 'SAV', 520), ('GAR', 'UER', 780),
('GAR', 'UWR', 700), ('GAR', 'BR', 380), ('GAR', 'BER', 340),
('GAR', 'AHR', 350),
('ASH', 'WR', 300), ('ASH', 'WNR', 180), ('ASH', 'CR', 200),
('ASH', 'ER', 180), ('ASH', 'VR', 260), ('ASH', 'OTI', 320),
('ASH', 'NR', 380), ('ASH', 'NER', 440), ('ASH', 'SAV', 280),
('ASH', 'UER', 560), ('ASH', 'UWR', 420), ('ASH', 'BR', 130),
('ASH', 'BER', 120), ('ASH', 'AHR', 150),
('WR', 'WNR', 100), ('WR', 'CR', 180), ('WR', 'ER', 250),
('WR', 'VR', 320), ('WR', 'OTI', 420), ('WR', 'NR', 620),
('WR', 'NER', 680), ('WR', 'SAV', 520), ('WR', 'UER', 780),
('WR', 'UWR', 700), ('WR', 'BR', 300), ('WR', 'BER', 350),
('WR', 'AHR', 250),
('CR', 'ER', 120), ('CR', 'VR', 220), ('CR', 'OTI', 320),
('ER', 'VR', 130), ('ER', 'OTI', 200), ('ER', 'NR', 500),
('ER', 'BER', 250), ('VR', 'OTI', 150), ('OTI', 'NR', 350),
('OTI', 'NER', 300), ('NR', 'NER', 130), ('NR', 'SAV', 120),
('NR', 'UER', 180), ('NR', 'UWR', 250), ('NER', 'UER', 100),
('SAV', 'UWR', 180), ('UER', 'UWR', 120), ('BR', 'BER', 80),
('BR', 'AHR', 60), ('BER', 'AHR', 100);

-- ============================================
-- USERS (Buyers)
-- ============================================
CREATE TABLE users (
    id BIGSERIAL PRIMARY KEY,
    whatsapp_number TEXT UNIQUE NOT NULL,
    name TEXT,
    country TEXT DEFAULT 'Ghana',
    country_code TEXT DEFAULT 'GH',
    region_code TEXT,
    region_name TEXT,
    conversation_state TEXT DEFAULT 'idle',
    pending_category_id BIGINT,
    preferred_search_scope TEXT DEFAULT 'region_only',
    admin_takeover BOOLEAN DEFAULT FALSE,
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW()
);

-- ============================================
-- SELLERS
-- ============================================
CREATE TABLE sellers (
    id BIGSERIAL PRIMARY KEY,
    whatsapp_number TEXT UNIQUE NOT NULL,
    business_name TEXT UNIQUE NOT NULL,
    business_description TEXT,
    region_code TEXT,
    region_name TEXT,
    onboarding_state TEXT DEFAULT 'business_name',
    temp_data JSONB DEFAULT '{}'::jsonb,
    verified BOOLEAN DEFAULT FALSE,
    verified_at TIMESTAMP,
    rejection_reason TEXT,
    trust_score FLOAT DEFAULT 50.0,
    completed_deals INTEGER DEFAULT 0,
    dispute_rate FLOAT DEFAULT 0,
    active BOOLEAN DEFAULT TRUE,
    paused BOOLEAN DEFAULT FALSE,
    admin_takeover BOOLEAN DEFAULT FALSE,
    last_approval_reminder_at TIMESTAMP,
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW()
);

-- ============================================
-- CATEGORIES (4 only)
-- ============================================
CREATE TABLE categories (
    id SERIAL PRIMARY KEY,
    code TEXT UNIQUE NOT NULL,
    name TEXT NOT NULL,
    emoji TEXT,
    active BOOLEAN DEFAULT TRUE
);

INSERT INTO categories (id, code, name, emoji) VALUES
(1, 'phones', 'Phones & Accessories', '📱'),
(2, 'consoles', 'Consoles & Games', '🎮'),
(3, 'computers', 'Computers & Laptops', '💻'),
(4, 'other', 'Other', '📦');

-- ============================================
-- SELLER CATEGORIES
-- ============================================
CREATE TABLE seller_categories (
    id BIGSERIAL PRIMARY KEY,
    seller_id BIGINT NOT NULL REFERENCES sellers(id) ON DELETE CASCADE,
    category_id INTEGER NOT NULL REFERENCES categories(id),
    UNIQUE(seller_id, category_id)
);

-- ============================================
-- REQUESTS
-- ============================================
CREATE TABLE requests (
    id BIGSERIAL PRIMARY KEY,
    user_id BIGINT NOT NULL REFERENCES users(id),
    category_id INTEGER REFERENCES categories(id),
    item_description TEXT NOT NULL,
    budget FLOAT,
    buyer_region_code TEXT,
    buyer_region_name TEXT,
    search_scope TEXT DEFAULT 'region_only',
    status TEXT DEFAULT 'admin_review',
    stale_nudge_sent BOOLEAN DEFAULT FALSE,
    created_at TIMESTAMP DEFAULT NOW(),
    matched_at TIMESTAMP,
    closed_at TIMESTAMP
);

-- ============================================
-- BROADCASTS
-- ============================================
CREATE TABLE request_broadcasts (
    id BIGSERIAL PRIMARY KEY,
    request_id BIGINT NOT NULL REFERENCES requests(id) ON DELETE CASCADE,
    seller_id BIGINT NOT NULL REFERENCES sellers(id),
    seller_business_name TEXT,
    seller_region_code TEXT,
    seller_region_name TEXT,
    distance_km INTEGER,
    price FLOAT,
    response_note TEXT,
    photo_url TEXT,
    offer_rank INTEGER,
    responded_at TIMESTAMP,
    expires_at TIMESTAMP,
    status TEXT DEFAULT 'pending',
    sent_at TIMESTAMP DEFAULT NOW(),
    UNIQUE(request_id, seller_id)
);

-- ============================================
-- DEALS
-- ============================================
CREATE TABLE deals (
    id BIGSERIAL PRIMARY KEY,
    request_id BIGINT UNIQUE NOT NULL REFERENCES requests(id),
    seller_id BIGINT NOT NULL REFERENCES sellers(id),
    final_price FLOAT NOT NULL,
    status TEXT DEFAULT 'agreed',
    closed_reason TEXT,
    payment_nudge_sent BOOLEAN DEFAULT FALSE,
    shipping_reminder_sent BOOLEAN DEFAULT FALSE,
    created_at TIMESTAMP DEFAULT NOW(),
    paid_at TIMESTAMP,
    handoff_at TIMESTAMP,
    delivery_deadline TIMESTAMP,
    closed_at TIMESTAMP
);

-- ============================================
-- MESSAGES LOG
-- ============================================
CREATE TABLE messages (
    id BIGSERIAL PRIMARY KEY,
    request_id BIGINT REFERENCES requests(id),
    from_number TEXT NOT NULL,
    to_number TEXT NOT NULL,
    direction TEXT,
    body TEXT,
    sent_at TIMESTAMP DEFAULT NOW()
);

-- ============================================
-- ADMIN STATE
-- ============================================
CREATE TABLE admin_state (
    id SERIAL PRIMARY KEY,
    pending_command TEXT,
    updated_at TIMESTAMP DEFAULT NOW()
);

INSERT INTO admin_state (pending_command) VALUES (NULL);

-- ============================================
-- PROCESSED MESSAGES
-- ============================================
CREATE TABLE processed_messages (
    id BIGSERIAL PRIMARY KEY,
    message_id TEXT UNIQUE NOT NULL,
    processed_at TIMESTAMP DEFAULT NOW()
);

-- ============================================
-- FAILED MESSAGES
-- ============================================
CREATE TABLE failed_messages (
    id BIGSERIAL PRIMARY KEY,
    to_number TEXT NOT NULL,
    body TEXT NOT NULL,
    error TEXT,
    created_at TIMESTAMP DEFAULT NOW(),
    retried_at TIMESTAMP,
    retry_count INTEGER DEFAULT 0
);

-- ============================================
-- INDEXES
-- ============================================
CREATE INDEX idx_users_region ON users(region_code);
CREATE INDEX idx_sellers_region ON sellers(region_code);
CREATE INDEX idx_sellers_verified ON sellers(verified, active, paused);
CREATE INDEX idx_requests_status ON requests(status);
CREATE INDEX idx_requests_user ON requests(user_id);
CREATE INDEX idx_broadcasts_status ON request_broadcasts(status);
CREATE INDEX idx_broadcasts_request ON request_broadcasts(request_id);
CREATE INDEX idx_deals_status ON deals(status);

-- Bug G fix: index for rate limiting queries
CREATE INDEX idx_messages_from_sent ON messages(from_number, sent_at DESC);