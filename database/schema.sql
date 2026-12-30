-- 02-schema.sql: Schema for the AI-Based Smart Complaint System (MySQL 8.0+).
-- Matches SQLAlchemy models in backend/app/models/.
-- No student accounts or student passwords are stored.

USE smart_complaint_system;

CREATE TABLE IF NOT EXISTS departments (
  department_id INT NOT NULL AUTO_INCREMENT,
  department_name VARCHAR(100) NOT NULL,
  PRIMARY KEY (department_id),
  UNIQUE KEY uq_departments_department_name (department_name)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS staff (
  staff_id INT NOT NULL AUTO_INCREMENT,
  name VARCHAR(120) NOT NULL,
  email VARCHAR(255) NOT NULL,
  password_hash VARCHAR(255) NOT NULL,
  department_id INT NULL,
  role VARCHAR(20) NOT NULL,
  PRIMARY KEY (staff_id),
  UNIQUE KEY uq_staff_email (email),
  KEY ix_staff_department_id (department_id),
  CONSTRAINT ck_staff_role CHECK (role IN ('Admin', 'Staff')),
  CONSTRAINT fk_staff_department
    FOREIGN KEY (department_id)
    REFERENCES departments (department_id)
    ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS complaints (
  complaint_id VARCHAR(32) NOT NULL,
  student_name VARCHAR(120) NOT NULL,
  student_email VARCHAR(255) NOT NULL,
  student_department VARCHAR(100) NOT NULL,
  title VARCHAR(200) NOT NULL,
  description TEXT NOT NULL,
  location VARCHAR(200) NOT NULL,
  image_path VARCHAR(500) NULL,
  category VARCHAR(50) NOT NULL,
  priority VARCHAR(20) NOT NULL,
  category_confidence FLOAT NULL,
  priority_confidence FLOAT NULL,
  needs_review TINYINT(1) NOT NULL DEFAULT 0,
  department_id INT NOT NULL,
  status VARCHAR(30) NOT NULL DEFAULT 'Pending',
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (complaint_id),
  KEY ix_complaints_student_email (student_email),
  KEY ix_complaints_category (category),
  KEY ix_complaints_priority (priority),
  KEY ix_complaints_needs_review (needs_review),
  KEY ix_complaints_department_id (department_id),
  KEY ix_complaints_status (status),
  KEY ix_complaints_created_at (created_at),
  CONSTRAINT ck_complaint_category CHECK (
    category IN ('Network', 'Electrical', 'Infrastructure', 'Cleanliness', 'Other')
  ),
  CONSTRAINT ck_complaint_priority CHECK (
    priority IN ('Low', 'Medium', 'High')
  ),
  CONSTRAINT ck_complaint_status CHECK (
    status IN ('Pending', 'Assigned', 'In Progress', 'Resolved')
  ),
  CONSTRAINT fk_complaints_department
    FOREIGN KEY (department_id)
    REFERENCES departments (department_id)
    ON DELETE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS assignments (
  assignment_id INT NOT NULL AUTO_INCREMENT,
  complaint_id VARCHAR(32) NOT NULL,
  staff_id INT NOT NULL,
  assigned_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (assignment_id),
  UNIQUE KEY uq_assignment_complaint_staff (complaint_id, staff_id),
  KEY ix_assignments_complaint_id (complaint_id),
  KEY ix_assignments_staff_id (staff_id),
  CONSTRAINT fk_assignments_complaint
    FOREIGN KEY (complaint_id)
    REFERENCES complaints (complaint_id)
    ON DELETE CASCADE,
  CONSTRAINT fk_assignments_staff
    FOREIGN KEY (staff_id)
    REFERENCES staff (staff_id)
    ON DELETE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS complaint_history (
  history_id INT NOT NULL AUTO_INCREMENT,
  complaint_id VARCHAR(32) NOT NULL,
  updated_by INT NULL,
  old_status VARCHAR(30) NULL,
  new_status VARCHAR(30) NOT NULL,
  remarks TEXT NULL,
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (history_id),
  KEY ix_complaint_history_complaint_id (complaint_id),
  KEY ix_complaint_history_updated_by (updated_by),
  CONSTRAINT fk_history_complaint
    FOREIGN KEY (complaint_id)
    REFERENCES complaints (complaint_id)
    ON DELETE CASCADE,
  CONSTRAINT fk_history_updated_by
    FOREIGN KEY (updated_by)
    REFERENCES staff (staff_id)
    ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
