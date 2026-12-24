-- CS205: анализ рынка квартир (house.kg). MySQL 8.0+
-- ВНИМАНИЕ: скрипт пересоздаёт базу с нуля.
SET NAMES utf8mb4;
DROP DATABASE IF EXISTS cs205_realestate;
CREATE DATABASE cs205_realestate CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE cs205_realestate;

-- ===== Таблицы (3NF) =====
CREATE TABLE locations (
    location_id INT PRIMARY KEY,
    address     VARCHAR(300) COLLATE utf8mb4_bin NOT NULL UNIQUE,
    district    VARCHAR(150),
    latitude    DECIMAL(9,6),
    longitude   DECIMAL(9,6)
);

CREATE TABLE residential_complexes (
    complex_id    INT PRIMARY KEY,
    name          VARCHAR(200),
    complex_class VARCHAR(50),
    build_status  VARCHAR(30)
);

-- price_per_m2 не хранится: это производное поле (price_usd / area), оно считается во VIEW
CREATE TABLE listings (
    listing_id      INT PRIMARY KEY,
    listing_code    VARCHAR(64) NOT NULL UNIQUE,
    location_id     INT,
    complex_id      INT,
    rooms           TINYINT,
    area            DECIMAL(7,2),
    floor           SMALLINT,
    total_floors    SMALLINT,
    price_usd       INT NOT NULL,
    house_type      VARCHAR(50),
    year_built      SMALLINT,
    building_series VARCHAR(80),
    ceiling_height  DECIMAL(4,2),
    condition_state VARCHAR(80),
    heating         VARCHAR(80),
    offer_type      VARCHAR(50),
    mortgage        VARCHAR(20),
    installment     VARCHAR(20),
    photo_count     SMALLINT,
    parsed_at       DATETIME,
    FOREIGN KEY (location_id) REFERENCES locations(location_id),
    FOREIGN KEY (complex_id)  REFERENCES residential_complexes(complex_id)
);

CREATE TABLE listing_descriptions (
    listing_id  INT PRIMARY KEY,
    description TEXT NOT NULL,
    FOREIGN KEY (listing_id) REFERENCES listings(listing_id) ON DELETE CASCADE
);

CREATE TABLE listing_amenities (
    listing_id INT,
    amenity    VARCHAR(100),
    PRIMARY KEY (listing_id, amenity),
    FOREIGN KEY (listing_id) REFERENCES listings(listing_id) ON DELETE CASCADE
);

CREATE TABLE listing_security (
    listing_id       INT,
    security_feature VARCHAR(100),
    PRIMARY KEY (listing_id, security_feature),
    FOREIGN KEY (listing_id) REFERENCES listings(listing_id) ON DELETE CASCADE
);

CREATE TABLE listing_documents (
    listing_id    INT,
    document_type VARCHAR(100),
    PRIMARY KEY (listing_id, document_type),
    FOREIGN KEY (listing_id) REFERENCES listings(listing_id) ON DELETE CASCADE
);

-- ===== Индексы под фильтры и JOIN =====
CREATE INDEX idx_locations_district  ON locations(district);
CREATE INDEX idx_listings_location   ON listings(location_id);
CREATE INDEX idx_listings_complex    ON listings(complex_id);
CREATE INDEX idx_listings_rooms_price ON listings(rooms, price_usd);
CREATE INDEX idx_listings_condition  ON listings(condition_state, house_type);
CREATE INDEX idx_complex_class       ON residential_complexes(complex_class, build_status);
CREATE INDEX idx_amenity             ON listing_amenities(amenity);
CREATE INDEX idx_security            ON listing_security(security_feature);
CREATE INDEX idx_document            ON listing_documents(document_type);

-- ===== VIEW =====
CREATE VIEW v_listings AS
SELECT l.listing_id, l.listing_code, loc.district, loc.address,
       c.name AS complex_name, c.complex_class, c.build_status,
       l.rooms, l.area, l.floor, l.total_floors, l.price_usd,
       ROUND(l.price_usd / NULLIF(l.area, 0)) AS price_per_m2,
       l.house_type, l.year_built, l.condition_state, l.offer_type
FROM listings l
LEFT JOIN locations loc ON loc.location_id = l.location_id
LEFT JOIN residential_complexes c ON c.complex_id = l.complex_id;

-- Бизнес-задача 1: где дорого и где дёшево
CREATE VIEW v_district_prices AS
SELECT district,
       COUNT(*) AS listings_count,
       ROUND(AVG(price_per_m2)) AS avg_price_per_m2,
       ROUND(AVG(price_usd))    AS avg_price_usd
FROM v_listings
WHERE district IS NOT NULL AND address LIKE 'Бишкек%' AND price_per_m2 BETWEEN 200 AND 10000
GROUP BY district
HAVING COUNT(*) >= 20;

-- Бизнес-задача 4: премия за класс ЖК и готовность дома
CREATE VIEW v_complex_class_prices AS
SELECT complex_class, build_status,
       COUNT(*) AS listings_count,
       ROUND(AVG(price_per_m2)) AS avg_price_per_m2
FROM v_listings
WHERE complex_class IS NOT NULL AND price_per_m2 BETWEEN 200 AND 10000
GROUP BY complex_class, build_status;

-- ===== Хранимые процедуры =====
DELIMITER $$

-- Бизнес-задача 2: квартиры дешевле среднего по району, числу комнат и состоянию ремонта
CREATE PROCEDURE sp_find_deals(IN p_rooms INT, IN p_max_price INT, IN p_min_discount DECIMAL(5,2))
BEGIN
    WITH market AS (
        SELECT district, rooms, condition_state, AVG(price_per_m2) AS avg_m2
        FROM v_listings
        WHERE price_per_m2 BETWEEN 200 AND 10000
        GROUP BY district, rooms, condition_state
        HAVING COUNT(*) >= 10
    )
    SELECT v.listing_code, v.district, v.address, v.condition_state, v.area, v.price_usd, v.price_per_m2,
           ROUND(m.avg_m2) AS market_avg_m2,
           ROUND(100 * (1 - v.price_per_m2 / m.avg_m2), 1) AS discount_pct
    FROM v_listings v
    JOIN market m ON m.district = v.district AND m.rooms = v.rooms
                 AND m.condition_state = v.condition_state
    WHERE v.rooms = p_rooms
      AND v.price_usd <= p_max_price
      AND v.price_per_m2 BETWEEN 200 AND 10000
      AND v.price_per_m2 <= m.avg_m2 * (1 - p_min_discount / 100)
    ORDER BY discount_pct DESC
    LIMIT 20;
END$$

-- Бизнес-задача 3: как состояние и материал дома влияют на цену (NULL = весь рынок)
CREATE PROCEDURE sp_price_factors(IN p_district VARCHAR(150))
BEGIN
    SELECT condition_state, house_type,
           COUNT(*) AS listings_count,
           ROUND(AVG(price_per_m2)) AS avg_price_per_m2
    FROM v_listings
    WHERE price_per_m2 BETWEEN 200 AND 10000
      AND condition_state IS NOT NULL AND house_type IS NOT NULL
      AND (p_district IS NULL OR district = p_district)
    GROUP BY condition_state, house_type
    HAVING COUNT(*) >= 10
    ORDER BY avg_price_per_m2 DESC;
END$$

DELIMITER ;

-- ===== Пользователь агента: только чтение (смените пароль) =====
CREATE USER IF NOT EXISTS 'agent_ro'@'localhost' IDENTIFIED BY 'change_me_ro';
GRANT SELECT, EXECUTE ON cs205_realestate.* TO 'agent_ro'@'localhost';
