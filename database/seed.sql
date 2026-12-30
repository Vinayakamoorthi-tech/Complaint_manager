-- 03-seed.sql: Idempotent seed data for canonical maintenance/support departments.
-- Matches backend/app/ai/department_mapper.py CATEGORY_DEPARTMENT_MAP.
--
-- Security note: Do NOT commit Admin or Staff passwords in SQL seed files.
-- Create Admin and Staff accounts after startup using the Flask CLI:
--   flask --app run create-user --name "Admin User" --email "admin@college.edu" --role Admin
--   flask --app run create-user --name "IT Tech" --email "it@college.edu" --role Staff --department "IT Support"

USE smart_complaint_system;

INSERT INTO departments (department_name) VALUES
  ('IT Support'),
  ('Electrical Maintenance'),
  ('Civil Maintenance'),
  ('Housekeeping'),
  ('General Administration')
ON DUPLICATE KEY UPDATE
  department_name = VALUES(department_name);
