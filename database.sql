CREATE DATABASE IF NOT EXISTS ekachra;
USE ekachra;

CREATE TABLE IF NOT EXISTS pickups (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_email VARCHAR(255) NOT NULL,
    name VARCHAR(255) NOT NULL,
    phone VARCHAR(20) NOT NULL,
    address TEXT NOT NULL,
    item_type VARCHAR(255) NOT NULL,
    quantity VARCHAR(50),
    notes TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
-- Pickers table
CREATE TABLE IF NOT EXISTS pickers (
  id INT AUTO_INCREMENT PRIMARY KEY,
  name VARCHAR(255) NOT NULL,
  phone VARCHAR(20) NOT NULL,
  salary DECIMAL(10,2) DEFAULT 0.00,
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Update pickups for status + assignment
ALTER TABLE pickups ADD COLUMN status ENUM('pending', 'assigned', 'collected', 'cancelled') DEFAULT 'pending';
ALTER TABLE pickups ADD COLUMN assigned_to INT NULL, FOREIGN KEY (assigned_to) REFERENCES pickers(id);