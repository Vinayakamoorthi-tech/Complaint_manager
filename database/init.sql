-- 01-init.sql: Create the Smart Complaint System database with UTF-8 support.
-- Executed first by the official MySQL Docker entrypoint.

CREATE DATABASE IF NOT EXISTS smart_complaint_system
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;

USE smart_complaint_system;
