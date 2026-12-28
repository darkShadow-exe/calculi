CREATE DATABASE IF NOT EXISTS calculi;
USE calculi;

CREATE TABLE IF NOT EXISTS profiles (
    id INT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(64) NOT NULL UNIQUE
);

CREATE TABLE IF NOT EXISTS shortcuts (
    id INT AUTO_INCREMENT PRIMARY KEY,
    profile_id INT NOT NULL,
    name VARCHAR(64) NOT NULL,
    hotkey VARCHAR(128) NOT NULL,
    symbol VARCHAR(16) NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE KEY uq_profile_name (profile_id, name),
    UNIQUE KEY uq_profile_hotkey (profile_id, hotkey),
    CONSTRAINT fk_shortcuts_profile FOREIGN KEY (profile_id)
        REFERENCES profiles(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS symbols (
    symbol VARCHAR(8) CHARACTER SET utf8mb4 COLLATE utf8mb4_bin PRIMARY KEY,
    name VARCHAR(255) NOT NULL,
    FULLTEXT KEY ft_name (name)
);

CREATE TABLE IF NOT EXISTS settings (
    `key` VARCHAR(64) PRIMARY KEY,
    value VARCHAR(255) NOT NULL
);
