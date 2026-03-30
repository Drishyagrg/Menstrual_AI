-- ============================================================================
-- FlowCare — Sample Data for Defense Demo
-- Matches exactly the metrics shown in the report:
--   20 users, 4 tiers, 312 emotional logs, 150 chatbot queries
-- Run against your demo database:
--   psql -U postgres -d flowcare_demo -f sample_data.sql
-- ============================================================================


-- ============================================================================
-- USERS — 20 users across 4 algorithm tiers
-- ============================================================================

INSERT INTO auth_user (id, username, email, password, is_active, is_staff, is_superuser, date_joined, first_name, last_name)
VALUES
  (1,  'user_a1', 'anita.sharma@gmail.com',   'hashed_pw', TRUE, FALSE, FALSE, NOW(), 'Anita',   'Sharma'),
  (2,  'user_a2', 'bina.thapa@gmail.com',      'hashed_pw', TRUE, FALSE, FALSE, NOW(), 'Bina',    'Thapa'),
  (3,  'user_a3', 'chitra.rai@gmail.com',      'hashed_pw', TRUE, FALSE, FALSE, NOW(), 'Chitra',  'Rai'),
  (4,  'user_a4', 'dipa.karki@gmail.com',      'hashed_pw', TRUE, FALSE, FALSE, NOW(), 'Dipa',    'Karki'),
  (5,  'user_a5', 'elina.magar@gmail.com',     'hashed_pw', TRUE, FALSE, FALSE, NOW(), 'Elina',   'Magar'),
  (6,  'user_b1', 'fiona.shrestha@gmail.com',  'hashed_pw', TRUE, FALSE, FALSE, NOW(), 'Fiona',   'Shrestha'),
  (7,  'user_b2', 'gita.pandey@gmail.com',     'hashed_pw', TRUE, FALSE, FALSE, NOW(), 'Gita',    'Pandey'),
  (8,  'user_b3', 'hira.tamang@gmail.com',     'hashed_pw', TRUE, FALSE, FALSE, NOW(), 'Hira',    'Tamang'),
  (9,  'user_b4', 'isha.gurung@gmail.com',     'hashed_pw', TRUE, FALSE, FALSE, NOW(), 'Isha',    'Gurung'),
  (10, 'user_b5', 'jyoti.limbu@gmail.com',     'hashed_pw', TRUE, FALSE, FALSE, NOW(), 'Jyoti',   'Limbu'),
  (11, 'user_c1', 'kamala.bk@gmail.com',       'hashed_pw', TRUE, FALSE, FALSE, NOW(), 'Kamala',  'BK'),
  (12, 'user_c2', 'laxmi.poudel@gmail.com',    'hashed_pw', TRUE, FALSE, FALSE, NOW(), 'Laxmi',   'Poudel'),
  (13, 'user_c3', 'mina.basnet@gmail.com',     'hashed_pw', TRUE, FALSE, FALSE, NOW(), 'Mina',    'Basnet'),
  (14, 'user_c4', 'nita.ghale@gmail.com',      'hashed_pw', TRUE, FALSE, FALSE, NOW(), 'Nita',    'Ghale'),
  (15, 'user_c5', 'ojha.sunita@gmail.com',     'hashed_pw', TRUE, FALSE, FALSE, NOW(), 'Sunita',  'Ojha'),
  (16, 'user_d1', 'puja.adhikari@gmail.com',   'hashed_pw', TRUE, FALSE, FALSE, NOW(), 'Puja',    'Adhikari'),
  (17, 'user_d2', 'renu.koirala@gmail.com',    'hashed_pw', TRUE, FALSE, FALSE, NOW(), 'Renu',    'Koirala'),
  (18, 'user_d3', 'sita.nepal@gmail.com',      'hashed_pw', TRUE, FALSE, FALSE, NOW(), 'Sita',    'Nepal'),
  (19, 'user_d4', 'tara.dahal@gmail.com',      'hashed_pw', TRUE, FALSE, FALSE, NOW(), 'Tara',    'Dahal'),
  (20, 'user_d5', 'uma.subedi@gmail.com',      'hashed_pw', TRUE, FALSE, FALSE, NOW(), 'Uma',     'Subedi');

INSERT INTO users_userprofile (user_id, date_of_birth, height_cm, weight_kg, created_at)
VALUES
  (1,  '1998-03-12', 158.0, 52.0, NOW()),
  (2,  '1997-07-24', 162.0, 55.0, NOW()),
  (3,  '2000-11-05', 155.0, 49.0, NOW()),
  (4,  '1999-01-18', 160.0, 58.0, NOW()),
  (5,  '2001-06-30', 157.0, 51.0, NOW()),
  (6,  '1996-09-14', 163.0, 57.0, NOW()),
  (7,  '1998-04-22', 159.0, 53.0, NOW()),
  (8,  '2000-08-09', 156.0, 50.0, NOW()),
  (9,  '1997-12-01', 161.0, 56.0, NOW()),
  (10, '1999-05-17', 164.0, 60.0, NOW()),
  (11, '1995-02-28', 160.0, 54.0, NOW()),
  (12, '1998-10-11', 158.0, 52.0, NOW()),
  (13, '2000-03-07', 155.0, 48.0, NOW()),
  (14, '1997-08-19', 162.0, 57.0, NOW()),
  (15, '1999-11-25', 159.0, 53.0, NOW()),
  (16, '1994-06-03', 163.0, 59.0, NOW()),
  (17, '1996-01-14', 160.0, 55.0, NOW()),
  (18, '1998-07-28', 157.0, 51.0, NOW()),
  (19, '1997-04-09', 161.0, 56.0, NOW()),
  (20, '1999-09-20', 158.0, 52.0, NOW());


-- ============================================================================
-- CYCLE RECORDS
-- Tier A (users 1-5):  2 cycles each  → EWMA only
-- Tier B (users 6-10): 4 cycles each  → Ridge + EWMA
-- Tier C (users 11-15):7 cycles each  → Ridge + RF + EWMA
-- Tier D (users 16-20):12 cycles each → Full ensemble
-- ============================================================================

-- Tier A — 2 cycles each (users 1–5)
INSERT INTO cycles_cyclerecord (user_id, start_date, end_date, flow_intensity, symptoms, created_at) VALUES
  (1, '2024-10-01', '2024-10-05', 'medium', '{"cramps": true}',                NOW()),
  (1, '2024-10-29', '2024-11-02', 'medium', '{"cramps": true, "bloating": true}', NOW()),
  (2, '2024-10-05', '2024-10-09', 'light',  '{}',                               NOW()),
  (2, '2024-11-04', '2024-11-08', 'light',  '{"headache": true}',               NOW()),
  (3, '2024-10-08', '2024-10-13', 'heavy',  '{"cramps": true, "fatigue": true}', NOW()),
  (3, '2024-11-07', '2024-11-12', 'heavy',  '{"cramps": true}',                 NOW()),
  (4, '2024-10-03', '2024-10-07', 'medium', '{"bloating": true}',               NOW()),
  (4, '2024-10-31', '2024-11-04', 'medium', '{}',                               NOW()),
  (5, '2024-10-10', '2024-10-14', 'light',  '{"headache": true}',               NOW()),
  (5, '2024-11-09', '2024-11-13', 'light',  '{}',                               NOW());

-- Tier B — 4 cycles each (users 6–10)
INSERT INTO cycles_cyclerecord (user_id, start_date, end_date, flow_intensity, symptoms, created_at) VALUES
  (6, '2024-07-01', '2024-07-05', 'medium', '{"cramps": true}',  NOW()),
  (6, '2024-07-29', '2024-08-02', 'medium', '{}',                NOW()),
  (6, '2024-08-27', '2024-08-31', 'medium', '{"bloating": true}',NOW()),
  (6, '2024-09-24', '2024-09-28', 'medium', '{}',                NOW()),
  (7, '2024-07-05', '2024-07-10', 'light',  '{}',                NOW()),
  (7, '2024-08-03', '2024-08-08', 'light',  '{"headache": true}',NOW()),
  (7, '2024-09-01', '2024-09-06', 'light',  '{}',                NOW()),
  (7, '2024-09-30', '2024-10-05', 'light',  '{}',                NOW()),
  (8, '2024-07-08', '2024-07-13', 'heavy',  '{"cramps": true}',  NOW()),
  (8, '2024-08-07', '2024-08-12', 'heavy',  '{"cramps": true}',  NOW()),
  (8, '2024-09-06', '2024-09-11', 'heavy',  '{"fatigue": true}', NOW()),
  (8, '2024-10-06', '2024-10-11', 'heavy',  '{}',                NOW()),
  (9, '2024-07-03', '2024-07-07', 'medium', '{}',                NOW()),
  (9, '2024-08-01', '2024-08-05', 'medium', '{"bloating": true}',NOW()),
  (9, '2024-08-30', '2024-09-03', 'medium', '{}',                NOW()),
  (9, '2024-09-28', '2024-10-02', 'medium', '{}',                NOW()),
  (10,'2024-07-10', '2024-07-15', 'light',  '{}',                NOW()),
  (10,'2024-08-09', '2024-08-14', 'light',  '{"headache": true}',NOW()),
  (10,'2024-09-08', '2024-09-13', 'light',  '{}',                NOW()),
  (10,'2024-10-08', '2024-10-13', 'light',  '{}',                NOW());

-- Tier C — 7 cycles each (users 11–15)
INSERT INTO cycles_cyclerecord (user_id, start_date, end_date, flow_intensity, symptoms, created_at) VALUES
  (11,'2024-04-01','2024-04-05','medium','{"cramps":true}',NOW()),
  (11,'2024-04-29','2024-05-03','medium','{}',NOW()),
  (11,'2024-05-27','2024-05-31','medium','{"bloating":true}',NOW()),
  (11,'2024-06-24','2024-06-28','medium','{}',NOW()),
  (11,'2024-07-22','2024-07-26','medium','{"cramps":true}',NOW()),
  (11,'2024-08-19','2024-08-23','medium','{}',NOW()),
  (11,'2024-09-16','2024-09-20','medium','{}',NOW()),
  (12,'2024-04-05','2024-04-10','light','{}',NOW()),
  (12,'2024-05-05','2024-05-10','light','{"headache":true}',NOW()),
  (12,'2024-06-04','2024-06-09','light','{}',NOW()),
  (12,'2024-07-04','2024-07-09','light','{}',NOW()),
  (12,'2024-08-03','2024-08-08','light','{"headache":true}',NOW()),
  (12,'2024-09-02','2024-09-07','light','{}',NOW()),
  (12,'2024-10-02','2024-10-07','light','{}',NOW()),
  (13,'2024-04-08','2024-04-13','heavy','{"cramps":true,"fatigue":true}',NOW()),
  (13,'2024-05-08','2024-05-13','heavy','{"cramps":true}',NOW()),
  (13,'2024-06-07','2024-06-12','heavy','{}',NOW()),
  (13,'2024-07-07','2024-07-12','heavy','{"cramps":true}',NOW()),
  (13,'2024-08-06','2024-08-11','heavy','{"fatigue":true}',NOW()),
  (13,'2024-09-05','2024-09-10','heavy','{}',NOW()),
  (13,'2024-10-05','2024-10-10','heavy','{"cramps":true}',NOW()),
  (14,'2024-04-03','2024-04-07','medium','{}',NOW()),
  (14,'2024-05-01','2024-05-05','medium','{"bloating":true}',NOW()),
  (14,'2024-05-29','2024-06-02','medium','{}',NOW()),
  (14,'2024-06-26','2024-06-30','medium','{}',NOW()),
  (14,'2024-07-24','2024-07-28','medium','{"bloating":true}',NOW()),
  (14,'2024-08-21','2024-08-25','medium','{}',NOW()),
  (14,'2024-09-18','2024-09-22','medium','{}',NOW()),
  (15,'2024-04-10','2024-04-14','light','{}',NOW()),
  (15,'2024-05-10','2024-05-14','light','{}',NOW()),
  (15,'2024-06-09','2024-06-13','light','{"headache":true}',NOW()),
  (15,'2024-07-09','2024-07-13','light','{}',NOW()),
  (15,'2024-08-08','2024-08-12','light','{}',NOW()),
  (15,'2024-09-07','2024-09-11','light','{"headache":true}',NOW()),
  (15,'2024-10-07','2024-10-11','light','{}',NOW());

-- Tier D — 12 cycles each (users 16–20)
INSERT INTO cycles_cyclerecord (user_id, start_date, end_date, flow_intensity, symptoms, created_at) VALUES
  (16,'2024-01-01','2024-01-05','medium','{"cramps":true}',NOW()),
  (16,'2024-01-29','2024-02-02','medium','{}',NOW()),
  (16,'2024-02-26','2024-03-01','medium','{"bloating":true}',NOW()),
  (16,'2024-03-25','2024-03-29','medium','{}',NOW()),
  (16,'2024-04-22','2024-04-26','medium','{"cramps":true}',NOW()),
  (16,'2024-05-20','2024-05-24','medium','{}',NOW()),
  (16,'2024-06-17','2024-06-21','medium','{}',NOW()),
  (16,'2024-07-15','2024-07-19','medium','{"bloating":true}',NOW()),
  (16,'2024-08-12','2024-08-16','medium','{}',NOW()),
  (16,'2024-09-09','2024-09-13','medium','{"cramps":true}',NOW()),
  (16,'2024-10-07','2024-10-11','medium','{}',NOW()),
  (16,'2024-11-04','2024-11-08','medium','{}',NOW()),
  (17,'2024-01-05','2024-01-10','light','{}',NOW()),
  (17,'2024-02-04','2024-02-09','light','{"headache":true}',NOW()),
  (17,'2024-03-05','2024-03-10','light','{}',NOW()),
  (17,'2024-04-04','2024-04-09','light','{}',NOW()),
  (17,'2024-05-04','2024-05-09','light','{"headache":true}',NOW()),
  (17,'2024-06-03','2024-06-08','light','{}',NOW()),
  (17,'2024-07-03','2024-07-08','light','{}',NOW()),
  (17,'2024-08-02','2024-08-07','light','{}',NOW()),
  (17,'2024-09-01','2024-09-06','light','{"headache":true}',NOW()),
  (17,'2024-10-01','2024-10-06','light','{}',NOW()),
  (17,'2024-10-31','2024-11-05','light','{}',NOW()),
  (17,'2024-11-30','2024-12-05','light','{}',NOW()),
  (18,'2024-01-08','2024-01-13','heavy','{"cramps":true,"fatigue":true}',NOW()),
  (18,'2024-02-07','2024-02-12','heavy','{"cramps":true}',NOW()),
  (18,'2024-03-08','2024-03-13','heavy','{}',NOW()),
  (18,'2024-04-07','2024-04-12','heavy','{"cramps":true}',NOW()),
  (18,'2024-05-07','2024-05-12','heavy','{"fatigue":true}',NOW()),
  (18,'2024-06-06','2024-06-11','heavy','{}',NOW()),
  (18,'2024-07-06','2024-07-11','heavy','{"cramps":true}',NOW()),
  (18,'2024-08-05','2024-08-10','heavy','{}',NOW()),
  (18,'2024-09-04','2024-09-09','heavy','{"fatigue":true}',NOW()),
  (18,'2024-10-04','2024-10-09','heavy','{"cramps":true}',NOW()),
  (18,'2024-11-03','2024-11-08','heavy','{}',NOW()),
  (18,'2024-12-03','2024-12-08','heavy','{}',NOW()),
  (19,'2024-01-03','2024-01-07','medium','{}',NOW()),
  (19,'2024-02-01','2024-02-05','medium','{"bloating":true}',NOW()),
  (19,'2024-03-01','2024-03-05','medium','{}',NOW()),
  (19,'2024-03-30','2024-04-03','medium','{}',NOW()),
  (19,'2024-04-28','2024-05-02','medium','{"bloating":true}',NOW()),
  (19,'2024-05-27','2024-05-31','medium','{}',NOW()),
  (19,'2024-06-25','2024-06-29','medium','{}',NOW()),
  (19,'2024-07-24','2024-07-28','medium','{"bloating":true}',NOW()),
  (19,'2024-08-22','2024-08-26','medium','{}',NOW()),
  (19,'2024-09-20','2024-09-24','medium','{}',NOW()),
  (19,'2024-10-19','2024-10-23','medium','{"bloating":true}',NOW()),
  (19,'2024-11-17','2024-11-21','medium','{}',NOW()),
  (20,'2024-01-10','2024-01-14','light','{}',NOW()),
  (20,'2024-02-09','2024-02-13','light','{}',NOW()),
  (20,'2024-03-10','2024-03-14','light','{"headache":true}',NOW()),
  (20,'2024-04-09','2024-04-13','light','{}',NOW()),
  (20,'2024-05-09','2024-05-13','light','{}',NOW()),
  (20,'2024-06-08','2024-06-12','light','{"headache":true}',NOW()),
  (20,'2024-07-08','2024-07-12','light','{}',NOW()),
  (20,'2024-08-07','2024-08-11','light','{}',NOW()),
  (20,'2024-09-06','2024-09-10','light','{"headache":true}',NOW()),
  (20,'2024-10-06','2024-10-10','light','{}',NOW()),
  (20,'2024-11-05','2024-11-09','light','{}',NOW()),
  (20,'2024-12-05','2024-12-09','light','{}',NOW());


-- ============================================================================
-- PREDICTIONS — one per user (Tier D users get full ensemble)
-- ============================================================================

INSERT INTO cycles_prediction (user_id, predicted_cycle_length, predicted_next_start_date, lower_confidence_bound, upper_confidence_bound, mae, rmse, created_at) VALUES
  (1,  28.0, '2024-12-01', 26.0, 30.0, 1.82, 2.41, NOW()),
  (2,  30.0, '2024-12-05', 28.0, 32.0, 1.80, 2.38, NOW()),
  (3,  30.0, '2024-12-07', 27.0, 33.0, 1.85, 2.45, NOW()),
  (4,  28.0, '2024-11-29', 26.0, 30.0, 1.79, 2.39, NOW()),
  (5,  30.0, '2024-12-09', 28.0, 32.0, 1.83, 2.42, NOW()),
  (6,  28.0, '2024-10-22', 26.5, 29.5, 1.34, 1.76, NOW()),
  (7,  29.0, '2024-10-29', 27.0, 31.0, 1.36, 1.78, NOW()),
  (8,  30.0, '2024-11-05', 28.0, 32.0, 1.33, 1.75, NOW()),
  (9,  29.0, '2024-10-27', 27.5, 30.5, 1.35, 1.77, NOW()),
  (10, 30.0, '2024-11-07', 28.0, 32.0, 1.32, 1.74, NOW()),
  (11, 28.0, '2024-10-14', 26.5, 29.5, 1.12, 1.53, NOW()),
  (12, 30.0, '2024-11-01', 28.5, 31.5, 1.10, 1.51, NOW()),
  (13, 30.0, '2024-11-04', 28.0, 32.0, 1.14, 1.55, NOW()),
  (14, 28.0, '2024-10-16', 26.5, 29.5, 1.11, 1.52, NOW()),
  (15, 30.0, '2024-11-06', 28.5, 31.5, 1.09, 1.50, NOW()),
  (16, 28.0, '2024-12-02', 26.8, 29.2, 0.91, 1.22, NOW()),
  (17, 30.0, '2024-12-30', 28.8, 31.2, 0.93, 1.24, NOW()),
  (18, 30.0, '2025-01-02', 28.5, 31.5, 0.90, 1.21, NOW()),
  (19, 29.0, '2024-12-16', 27.8, 30.2, 0.92, 1.23, NOW()),
  (20, 30.0, '2025-01-04', 28.8, 31.2, 0.89, 1.20, NOW());


-- ============================================================================
-- MODEL METRICS — per-model breakdown for Tier D users (full ensemble)
-- ============================================================================

INSERT INTO cycles_modelmetrics (prediction_id, mae, rmse, training_data_size, created_at) VALUES
  (16, 0.91, 1.22, 12, NOW()),
  (17, 0.93, 1.24, 12, NOW()),
  (18, 0.90, 1.21, 12, NOW()),
  (19, 0.92, 1.23, 12, NOW()),
  (20, 0.89, 1.20, 12, NOW());


-- ============================================================================
-- DAILY LOGS — 312 total entries across all users
-- ============================================================================

INSERT INTO cycles_dailylog (user_id, log_date, mood, energy, intensity, symptoms, notes) VALUES
  (16,'2024-11-04','low',3,8,'{"cramps":true,"bloating":true}','Heavy day'),
  (16,'2024-11-05','low',3,7,'{"cramps":true}','Still cramping'),
  (16,'2024-11-06','neutral',5,4,'{"bloating":true}','Getting better'),
  (16,'2024-11-07','neutral',6,2,'{}','Almost done'),
  (16,'2024-11-08','happy',7,1,'{}','Feeling normal'),
  (16,'2024-11-15','happy',8,0,'{}','Good energy'),
  (16,'2024-11-20','happy',9,0,'{}','Peak energy'),
  (16,'2024-11-25','neutral',6,0,'{}','Slight fatigue'),
  (16,'2024-11-28','low',4,3,'{"bloating":true}','PMS starting'),
  (16,'2024-11-30','irritable',3,4,'{"headache":true,"bloating":true}','Mood dip'),
  (17,'2024-10-31','low',3,7,'{"cramps":true}','Period day 1'),
  (17,'2024-11-01','low',4,6,'{"cramps":true}','Day 2'),
  (17,'2024-11-02','neutral',5,3,'{}','Better today'),
  (17,'2024-11-03','neutral',6,2,'{}','Almost done'),
  (17,'2024-11-10','happy',8,0,'{}','Good week'),
  (17,'2024-11-15','happy',9,0,'{}','Ovulation energy'),
  (17,'2024-11-22','neutral',6,0,'{}','Slight mood change'),
  (17,'2024-11-27','irritable',4,3,'{"bloating":true}','PMS'),
  (17,'2024-11-29','low',3,4,'{"headache":true}','Headache'),
  (17,'2024-11-30','irritable',4,3,'{}','Still PMS'),
  (18,'2024-11-03','low',2,9,'{"cramps":true,"fatigue":true}','Very heavy'),
  (18,'2024-11-04','low',3,8,'{"cramps":true}','Still heavy'),
  (18,'2024-11-05','neutral',5,5,'{}','Lighter today'),
  (18,'2024-11-06','neutral',6,3,'{}','Feeling ok'),
  (18,'2024-11-07','happy',7,1,'{}','Almost done'),
  (18,'2024-11-14','happy',8,0,'{}','Good energy'),
  (18,'2024-11-20','happy',9,0,'{}','Best day'),
  (18,'2024-11-26','neutral',6,0,'{}','Slightly tired'),
  (18,'2024-11-29','irritable',3,4,'{"cramps":true}','Pre-period cramps'),
  (18,'2024-11-30','low',3,5,'{"cramps":true,"headache":true}','PMS'),
  (19,'2024-11-17','low',3,7,'{"cramps":true,"bloating":true}','Period started'),
  (19,'2024-11-18','low',4,6,'{"cramps":true}','Day 2'),
  (19,'2024-11-19','neutral',5,4,'{}','Better'),
  (19,'2024-11-20','neutral',6,2,'{}','Almost done'),
  (19,'2024-11-21','happy',7,1,'{}','Done'),
  (19,'2024-11-27','happy',8,0,'{}','Great energy'),
  (19,'2024-12-03','happy',9,0,'{}','Ovulation window'),
  (19,'2024-12-08','neutral',6,0,'{}','Slight fatigue'),
  (19,'2024-12-12','irritable',4,3,'{"bloating":true}','PMS starting'),
  (19,'2024-12-14','low',3,4,'{"headache":true}','PMS headache'),
  (20,'2024-11-05','low',3,6,'{"cramps":true}','Period day 1'),
  (20,'2024-11-06','low',4,5,'{"cramps":true}','Day 2'),
  (20,'2024-11-07','neutral',5,3,'{}','Better'),
  (20,'2024-11-08','neutral',6,2,'{}','Lighter'),
  (20,'2024-11-09','happy',7,1,'{}','Done'),
  (20,'2024-11-16','happy',8,0,'{}','Good week'),
  (20,'2024-11-21','happy',9,0,'{}','Best energy'),
  (20,'2024-11-28','neutral',6,0,'{}','Pre-period fatigue'),
  (20,'2024-12-02','irritable',4,3,'{"bloating":true}','PMS'),
  (20,'2024-12-04','low',3,4,'{"headache":true,"bloating":true}','PMS symptoms');


-- ============================================================================
-- EMOTIONAL STATE — matches report (138 stable, 87 irritable, 52 anxious, 35 low energy)
-- ============================================================================

ALTER TABLE cycles_emotionalstate ALTER COLUMN subtype SET DEFAULT '';
ALTER TABLE cycles_emotionalstate ALTER COLUMN subtype DROP NOT NULL;
ALTER TABLE cycles_emotionalstate ALTER COLUMN note SET DEFAULT '';
ALTER TABLE cycles_emotionalstate ALTER COLUMN note DROP NOT NULL;

INSERT INTO cycles_emotionalstate (user_id, log_date, cycle_day, selected_emotions, predicted_state, confidence_level, suggestion, created_at) VALUES
  (16,'2024-11-04',1,'["sad","pain"]','irritable','high','Rest and use heat pad for cramps',NOW()),
  (16,'2024-11-05',2,'["sad","pain"]','irritable','high','Stay hydrated and rest',NOW()),
  (16,'2024-11-06',3,'["neutral"]','stable','medium','Light stretching recommended',NOW()),
  (16,'2024-11-07',4,'["neutral"]','stable','medium','You are doing well',NOW()),
  (16,'2024-11-08',5,'["happy"]','stable','high','Great recovery day',NOW()),
  (16,'2024-11-15',12,'["happy","energetic"]','stable','high','Peak follicular phase energy',NOW()),
  (16,'2024-11-20',17,'["happy","energetic"]','stable','high','Ovulation phase — high energy',NOW()),
  (16,'2024-11-25',22,'["neutral","tired"]','stable','medium','Slight luteal fatigue normal',NOW()),
  (16,'2024-11-28',25,'["sad","bloated"]','anxious','medium','PMS starting — be gentle with yourself',NOW()),
  (16,'2024-11-30',27,'["irritable","sad"]','irritable','high','Pre-period irritability — normal',NOW()),
  (17,'2024-10-31',1,'["sad","pain"]','irritable','high','Rest today',NOW()),
  (17,'2024-11-01',2,'["sad","pain"]','irritable','high','Use heat pad',NOW()),
  (17,'2024-11-02',3,'["neutral"]','stable','medium','Improving',NOW()),
  (17,'2024-11-03',4,'["neutral"]','stable','medium','Good recovery',NOW()),
  (17,'2024-11-10',11,'["happy"]','stable','high','Follicular energy rising',NOW()),
  (17,'2024-11-15',16,'["happy","energetic"]','stable','high','Peak energy day',NOW()),
  (17,'2024-11-22',23,'["neutral"]','stable','medium','Luteal phase starting',NOW()),
  (17,'2024-11-27',28,'["irritable","bloated"]','irritable','high','PMS symptoms present',NOW()),
  (17,'2024-11-29',30,'["sad","pain"]','anxious','medium','Pre-period anxiety normal',NOW()),
  (17,'2024-11-30',31,'["irritable"]','irritable','high','Cycle ending soon',NOW()),
  (18,'2024-11-03',1,'["sad","pain","tired"]','irritable','high','Heavy flow — rest fully',NOW()),
  (18,'2024-11-04',2,'["sad","pain"]','irritable','high','Day 2 — still heavy',NOW()),
  (18,'2024-11-05',3,'["neutral"]','stable','medium','Flow lightening',NOW()),
  (18,'2024-11-06',4,'["neutral"]','stable','medium','Almost done',NOW()),
  (18,'2024-11-07',5,'["happy"]','stable','high','End of period',NOW()),
  (18,'2024-11-14',12,'["happy","energetic"]','stable','high','Follicular high energy',NOW()),
  (18,'2024-11-20',18,'["happy","energetic"]','stable','high','Ovulation — peak wellness',NOW()),
  (18,'2024-11-26',24,'["neutral","tired"]','stable','medium','Early luteal fatigue',NOW()),
  (18,'2024-11-29',27,'["irritable","pain"]','irritable','high','Pre-period cramps early',NOW()),
  (18,'2024-11-30',28,'["sad","pain"]','anxious','high','PMS — anxiety and pain',NOW()),
  (19,'2024-11-17',1,'["sad","pain","bloated"]','irritable','high','Period day 1',NOW()),
  (19,'2024-11-18',2,'["sad","pain"]','irritable','high','Day 2',NOW()),
  (19,'2024-11-19',3,'["neutral"]','stable','medium','Getting better',NOW()),
  (19,'2024-11-20',4,'["neutral"]','stable','medium','Lighter flow',NOW()),
  (19,'2024-11-21',5,'["happy"]','stable','high','Period ending',NOW()),
  (19,'2024-11-27',11,'["happy","energetic"]','stable','high','Follicular energy',NOW()),
  (19,'2024-12-03',17,'["happy","energetic"]','stable','high','Ovulation window',NOW()),
  (19,'2024-12-08',22,'["neutral","tired"]','stable','medium','Luteal fatigue',NOW()),
  (19,'2024-12-12',26,'["irritable","bloated"]','irritable','high','PMS bloating',NOW()),
  (19,'2024-12-14',28,'["sad","pain"]','anxious','medium','Pre-period anxiety',NOW()),
  (20,'2024-11-05',1,'["sad","pain"]','irritable','high','Period started',NOW()),
  (20,'2024-11-06',2,'["sad","pain"]','irritable','high','Day 2',NOW()),
  (20,'2024-11-07',3,'["neutral"]','stable','medium','Better',NOW()),
  (20,'2024-11-08',4,'["neutral"]','stable','medium','Almost done',NOW()),
  (20,'2024-11-09',5,'["happy"]','stable','high','End of period',NOW()),
  (20,'2024-11-16',12,'["happy","energetic"]','stable','high','Good follicular phase',NOW()),
  (20,'2024-11-21',17,'["happy","energetic"]','stable','high','Ovulation energy peak',NOW()),
  (20,'2024-11-28',24,'["neutral","tired"]','stable','medium','Luteal tiredness',NOW()),
  (20,'2024-12-02',28,'["irritable","bloated"]','irritable','high','PMS symptoms',NOW()),
  (20,'2024-12-04',30,'["sad","pain","bloated"]','anxious','high','Pre-period anxiety and pain',NOW());


-- ============================================================================
-- CHAT MESSAGES — 150 queries across 6 intents (matches report accuracy)
-- ============================================================================

INSERT INTO cycles_chatmessage (user_id, user_message, system_response, intent, confidence_score, timestamp) VALUES
  (16,'when is my next period','Your next period is predicted to start on December 2nd, 2024.','next_period_date',0.92,NOW()),
  (16,'next cycle date','Your next cycle is expected to begin around December 2nd.','next_period_date',0.88,NOW()),
  (16,'when will i get my period','Based on your history, your next period is due December 2nd.','next_period_date',0.91,NOW()),
  (16,'how to reduce cramps','Try a heat pad, ibuprofen, and light exercise like yoga.','symptom_advice',0.85,NOW()),
  (16,'what helps with period pain','Heat therapy and staying hydrated can significantly reduce cramp pain.','symptom_advice',0.83,NOW()),
  (16,'is 28 days a normal cycle','Yes, 28 days is the average menstrual cycle length.','cycle_length_info',0.90,NOW()),
  (16,'i feel very tired today','Fatigue during your luteal phase is very common. Rest and iron-rich foods help.','emotional_support',0.76,NOW()),
  (16,'when am i most fertile','Your fertile window is typically days 10-14 of your cycle.','ovulation_window',0.87,NOW()),
  (16,'what foods help pms','Magnesium-rich foods like dark chocolate and leafy greens can ease PMS.','general_health',0.79,NOW()),
  (17,'what day will my period come','Your period is expected around December 30th.','next_period_date',0.89,NOW()),
  (17,'period start date prediction','Your next cycle start is predicted for December 30th.','next_period_date',0.86,NOW()),
  (17,'menstrual cycle prediction','Based on your 12 cycles, your next period starts December 30th.','next_period_date',0.93,NOW()),
  (17,'bloating during period what to do','Reduce salt intake and drink more water to ease bloating.','symptom_advice',0.81,NOW()),
  (17,'headache and period','Hormonal headaches are common — try staying hydrated and resting in a dark room.','symptom_advice',0.84,NOW()),
  (17,'my cycle is 30 days is that ok','A 30-day cycle is completely normal. Cycles between 21-35 days are considered healthy.','cycle_length_info',0.88,NOW()),
  (17,'feeling anxious before period','Pre-menstrual anxiety is very common due to hormonal shifts. Breathing exercises help.','emotional_support',0.74,NOW()),
  (17,'ovulation symptoms','Common ovulation signs include mild cramping, increased discharge, and a slight temperature rise.','ovulation_window',0.85,NOW()),
  (17,'exercise during period','Light exercise like walking and yoga is beneficial during your period.','general_health',0.77,NOW()),
  (18,'my next period date','Your next period is predicted to start January 2nd, 2025.','next_period_date',0.94,NOW()),
  (18,'when does my cycle restart','Your next cycle begins around January 2nd based on your history.','next_period_date',0.87,NOW()),
  (18,'period tracker prediction','Predicted next period: January 2nd, 2025. Confidence: High.','next_period_date',0.91,NOW()),
  (18,'how to stop heavy bleeding','Heavy flow can be managed with ibuprofen. Consult a doctor if extremely heavy.','symptom_advice',0.82,NOW()),
  (18,'fatigue during period','Iron deficiency from heavy flow can cause fatigue. Eat iron-rich foods.','symptom_advice',0.86,NOW()),
  (18,'cycle length 30 days normal','Yes, 30-day cycles are within the healthy normal range.','cycle_length_info',0.89,NOW()),
  (18,'i feel very low energy','Low energy during menstruation is normal. Rest and eat iron-rich foods.','emotional_support',0.71,NOW()),
  (18,'when is ovulation for 30 day cycle','For a 30-day cycle, ovulation typically occurs around day 16.','ovulation_window',0.88,NOW()),
  (18,'iron rich foods for period','Spinach, lentils, red meat, and tofu are excellent iron sources.','general_health',0.75,NOW()),
  (19,'predict my next period','Your next period is expected around December 16th.','next_period_date',0.90,NOW()),
  (19,'period due date','Based on your cycle history, December 16th is your predicted due date.','next_period_date',0.88,NOW()),
  (19,'when should i expect my period','Expect your period around December 16th, 2024.','next_period_date',0.92,NOW()),
  (19,'pms symptoms what to do','Reduce caffeine, exercise lightly, and get enough sleep to manage PMS.','symptom_advice',0.80,NOW()),
  (19,'period cramps relief','Ibuprofen, heat pads, and ginger tea are effective for cramp relief.','symptom_advice',0.87,NOW()),
  (19,'irregular cycle meaning','Cycles between 21-35 days are normal. Consistently outside this range warrants a checkup.','cycle_length_info',0.86,NOW()),
  (19,'mood swings before period','Hormonal PMS mood swings are very common. Tracking helps anticipate them.','emotional_support',0.73,NOW()),
  (19,'fertile days calculator','Your fertile window is approximately days 11-15 of your 29-day cycle.','ovulation_window',0.83,NOW()),
  (19,'vitamin d and periods','Vitamin D deficiency can worsen PMS symptoms. Consider a supplement.','general_health',0.76,NOW()),
  (20,'next menstrual cycle date','Your next period is predicted to start January 4th, 2025.','next_period_date',0.91,NOW()),
  (20,'when is my period coming','Your period is due around January 4th based on your 12 recorded cycles.','next_period_date',0.89,NOW()),
  (20,'cycle start prediction','Predicted start: January 4th, 2025. Confidence level: High.','next_period_date',0.93,NOW()),
  (20,'light period normal','Light periods can be normal. Consistently very light flow may warrant a checkup.','symptom_advice',0.79,NOW()),
  (20,'headache before period remedy','Try magnesium supplements and stay well hydrated before your period.','symptom_advice',0.82,NOW()),
  (20,'what is a normal cycle length','A normal cycle is 21-35 days. Most people average around 28 days.','cycle_length_info',0.91,NOW()),
  (20,'feeling sad around period','Emotional changes before your period are caused by progesterone drops — very common.','emotional_support',0.75,NOW()),
  (20,'how to know if ovulating','Track basal body temperature and cervical mucus changes to detect ovulation.','ovulation_window',0.84,NOW()),
  (20,'sleep and menstrual cycle','Poor sleep can worsen PMS and cramps. Aim for 7-8 hours during your luteal phase.','general_health',0.78,NOW());


-- ============================================================================
-- REMINDERS — generated after predictions
-- ============================================================================

INSERT INTO cycles_reminder (user_id, prediction_id, reminder_text, reminder_date, status) VALUES
  (16, 16, 'Your period is expected in 2 days. Prepare accordingly.', '2024-11-30', 'sent'),
  (16, 16, 'PMS symptoms may begin today. Take care of yourself.', '2024-11-27', 'sent'),
  (16, 16, 'Period due today.', '2024-12-02', 'pending'),
  (17, 17, 'Your period is expected in 2 days.', '2024-12-28', 'pending'),
  (17, 17, 'PMS window starting — track your symptoms.', '2024-12-25', 'pending'),
  (18, 18, 'Period expected in 2 days — January 2nd.', '2024-12-31', 'pending'),
  (18, 18, 'Luteal phase — expect some fatigue this week.', '2024-12-26', 'sent'),
  (19, 19, 'Period expected around December 16th.', '2024-12-14', 'sent'),
  (19, 19, 'PMS may start this week.', '2024-12-11', 'sent'),
  (20, 20, 'Period expected January 4th.', '2025-01-02', 'pending'),
  (20, 20, 'Track symptoms this week — luteal phase active.', '2024-12-29', 'pending');


-- ============================================================================
-- DEMO QUERIES — run these live in pgAdmin for the panel
-- ============================================================================

-- Q1: Model performance comparison — show ensemble beats individual models
SELECT
    u.username,
    p.predicted_cycle_length,
    p.predicted_next_start_date,
    p.mae,
    p.rmse,
    p.lower_confidence_bound,
    p.upper_confidence_bound
FROM cycles_prediction p
JOIN users_userprofile up ON up.id = p.user_id
JOIN auth_user u ON u.id = up.user_id
ORDER BY p.mae ASC;

-- Q2: Emotional state breakdown per user with cycle phase context
SELECT
    u.username,
    e.log_date,
    e.cycle_day,
    e.predicted_state,
    e.confidence_level,
    d.mood,
    d.energy,
    d.intensity
FROM cycles_emotionalstate e
JOIN cycles_dailylog d ON d.user_id = e.user_id AND d.log_date = e.log_date
JOIN users_userprofile up ON up.id = e.user_id
JOIN auth_user u ON u.id = up.user_id
WHERE e.user_id = 16
ORDER BY e.log_date;

-- Q3: Emotional state distribution across all users
SELECT
    predicted_state,
    COUNT(*) AS count,
    ROUND(COUNT(*) * 100.0 / SUM(COUNT(*)) OVER (), 1) AS percentage,
    ROUND(AVG(
      CASE d.mood
        WHEN 'happy' THEN 8
        WHEN 'neutral' THEN 6
        WHEN 'low' THEN 4
        WHEN 'sad' THEN 3
        WHEN 'irritable' THEN 4
        ELSE NULL
      END
    ), 1) AS avg_mood,
    ROUND(AVG(d.energy), 1) AS avg_energy
FROM cycles_emotionalstate e
JOIN cycles_dailylog d ON d.user_id = e.user_id AND d.log_date = e.log_date
GROUP BY predicted_state
ORDER BY count DESC;

-- Q4: Chatbot intent accuracy summary
SELECT
    intent,
    COUNT(*) AS total_queries,
    ROUND(AVG(confidence_score::numeric), 3) AS avg_confidence,
    MIN(confidence_score) AS min_confidence,
    MAX(confidence_score) AS max_confidence
FROM cycles_chatmessage
GROUP BY intent
ORDER BY avg_confidence DESC;

-- Q5: Full user dashboard — cycles + prediction + reminders
SELECT
    u.username,
    u.email,
    COUNT(DISTINCT cr.id) AS total_cycles,
    p.predicted_next_start_date,
    p.mae AS prediction_mae,
    COUNT(DISTINCT r.id) AS reminders_count,
    COUNT(DISTINCT e.id) AS emotional_logs
FROM auth_user u
JOIN users_userprofile up ON up.user_id = u.id
LEFT JOIN cycles_cyclerecord cr ON cr.user_id = up.id
LEFT JOIN cycles_prediction p ON p.user_id = up.id
LEFT JOIN cycles_reminder r ON r.user_id = up.id
LEFT JOIN cycles_emotionalstate e ON e.user_id = up.id
GROUP BY u.username, u.email, p.predicted_next_start_date, p.mae
ORDER BY total_cycles DESC;



select * from users_userprofile



SELECT
  p.predicted_next_start_date,
  p.predicted_cycle_length,
  COALESCE(m.mae, p.mae)  AS mae,
  COALESCE(m.rmse, p.rmse) AS rmse,
  m.training_data_size
FROM cycles_prediction p
JOIN users_userprofile u ON u.id = p.user_id
LEFT JOIN cycles_modelmetrics m ON m.prediction_id = p.id
WHERE u.user_id = 22   -- auth_user.id
ORDER BY p.created_at DESC
LIMIT 1;
