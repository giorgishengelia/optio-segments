-- 20 sample clients
INSERT INTO clients (name, email, total_spent, last_transaction_at, is_active) VALUES
('Ana Kalandadze',   'ana@example.com',    6200.00, NOW() - INTERVAL '5 days',   TRUE),
('Giorgi Beridze',   'giorgi@example.com', 800.00,  NOW() - INTERVAL '10 days',  TRUE),
('Nino Lomidze',     'nino@example.com',   150.00,  NOW() - INTERVAL '95 days',  TRUE),
('Luka Kvaratskhelia','luka@example.com',  5200.00, NOW() - INTERVAL '3 days',   TRUE),
('Mariam Jokhadze',  'mariam@example.com', 300.00,  NOW() - INTERVAL '100 days', TRUE),
('David Tabatadze',  'david@example.com',  9100.00, NOW() - INTERVAL '2 days',   TRUE),
('Salome Guruli',    'salome@example.com', 450.00,  NOW() - INTERVAL '20 days',  TRUE),
('Irakli Natroshvili','irakli@example.com',120.00,  NOW() - INTERVAL '110 days', TRUE),
('Tamar Mgeladze',   'tamar@example.com',  7300.00, NOW() - INTERVAL '7 days',   TRUE),
('Beka Khachidze',   'beka@example.com',   60.00,   NOW() - INTERVAL '200 days', FALSE),
('Eka Tvauri',       'eka@example.com',    5800.00, NOW() - INTERVAL '15 days',  TRUE),
('Zurab Gelashvili', 'zurab@example.com',  200.00,  NOW() - INTERVAL '92 days',  TRUE),
('Keti Javakhishvili','keti@example.com',  4100.00, NOW() - INTERVAL '25 days',  TRUE),
('Nika Chikovani',   'nika@example.com',   3300.00, NOW() - INTERVAL '8 days',   TRUE),
('Maka Tsiklauri',   'maka@example.com',   700.00,  NOW() - INTERVAL '45 days',  TRUE),
('Tornike Abuladze', 'tornike@example.com',8900.00, NOW() - INTERVAL '1 day',    TRUE),
('Lali Tskhovrebadze','lali@example.com',  250.00,  NOW() - INTERVAL '88 days',  TRUE),
('Sandro Kekelidze', 'sandro@example.com', 5500.00, NOW() - INTERVAL '12 days',  TRUE),
('Nana Gachechiladze','nana@example.com',  100.00,  NOW() - INTERVAL '130 days', TRUE),
('Giorgi Mikhelidze', 'gm@example.com',    6700.00, NOW() - INTERVAL '4 days',   TRUE);

-- Transactions matching client history
INSERT INTO transactions (client_id, amount, created_at) VALUES
(1,  1200.00, NOW() - INTERVAL '5 days'),
(1,  5000.00, NOW() - INTERVAL '20 days'),
(2,  800.00,  NOW() - INTERVAL '10 days'),
(3,  150.00,  NOW() - INTERVAL '95 days'),
(4,  2200.00, NOW() - INTERVAL '3 days'),
(4,  3000.00, NOW() - INTERVAL '30 days'),
(5,  300.00,  NOW() - INTERVAL '100 days'),
(6,  4100.00, NOW() - INTERVAL '2 days'),
(6,  5000.00, NOW() - INTERVAL '40 days'),
(7,  450.00,  NOW() - INTERVAL '20 days'),
(8,  120.00,  NOW() - INTERVAL '110 days'),
(9,  3300.00, NOW() - INTERVAL '7 days'),
(9,  4000.00, NOW() - INTERVAL '50 days'),
(10, 60.00,   NOW() - INTERVAL '200 days'),
(11, 5800.00, NOW() - INTERVAL '15 days'),
(12, 200.00,  NOW() - INTERVAL '92 days'),
(13, 4100.00, NOW() - INTERVAL '25 days'),
(14, 3300.00, NOW() - INTERVAL '8 days'),
(15, 700.00,  NOW() - INTERVAL '45 days'),
(16, 8900.00, NOW() - INTERVAL '1 day'),
(17, 250.00,  NOW() - INTERVAL '88 days'),
(18, 5500.00, NOW() - INTERVAL '12 days'),
(19, 100.00,  NOW() - INTERVAL '130 days'),
(20, 6700.00, NOW() - INTERVAL '4 days');

-- 4 segments (3 dynamic, 1 static)
INSERT INTO segments (name, type, rules) VALUES

-- Dynamic 1: had at least 1 transaction in last 30 days
('აქტიური მყიდველები', 'dynamic', '[
  {"field": "last_transaction_at", "op": "days_ago_less_than", "value": 30}
]'),

-- Dynamic 2: total spent > 5000 in last 60 days (VIP)
('VIP კლიენტები', 'dynamic', '[
  {"field": "total_spent", "op": "greater_than", "value": 5000},
  {"field": "last_transaction_at", "op": "days_ago_less_than", "value": 60}
]'),

-- Dynamic 3: uses segment 1 as a filter (active buyers who are also at risk)
-- No transaction in 90+ days but was active before — depends on segment 1 (id=1)
('რისკ-ჯგუფი', 'dynamic', '[
  {"field": "last_transaction_at", "op": "days_ago_greater_than", "value": 90},
  {"field": "last_transaction_at", "op": "not_null", "value": null}
]'),

-- Static: frozen snapshot (March campaign audience)
('მარტის კამპანია', 'static', '[]');

-- Segment dependencies: segment 3 (risk group) conceptually
-- depends on segment 1 (active buyers) for cascade demo
INSERT INTO segment_dependencies (parent_segment_id, child_segment_id) VALUES (1, 3);