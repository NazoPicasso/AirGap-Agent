CREATE TABLE inventory (part TEXT PRIMARY KEY, qty INTEGER NOT NULL, unit_cost REAL NOT NULL);
INSERT INTO inventory VALUES ('seal-kit', 12, 15.5);
INSERT INTO inventory VALUES ('filter', 30, 4.0);
INSERT INTO inventory VALUES ('bearing', 8, 22.0);
INSERT INTO inventory VALUES ('gasket', 50, 1.2);
INSERT INTO inventory VALUES ('valve-vx50', 5, 120.0);

CREATE TABLE orders (order_id INTEGER PRIMARY KEY, part TEXT NOT NULL, qty INTEGER NOT NULL, status TEXT NOT NULL);
INSERT INTO orders VALUES (1, 'seal-kit', 10, 'pending');
INSERT INTO orders VALUES (2, 'filter', 20, 'shipped');
INSERT INTO orders VALUES (3, 'bearing', 5, 'pending');
INSERT INTO orders VALUES (4, 'gasket', 100, 'delivered');
INSERT INTO orders VALUES (5, 'seal-kit', 4, 'delivered');
