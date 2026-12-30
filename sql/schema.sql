-- AI-Based Career Recommendation System
-- MySQL 8.0+ Schema Initialization Script (Candidate-only system; no admin tables)

CREATE DATABASE IF NOT EXISTS career_recommendation_db
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;

USE career_recommendation_db;

-- 1. users
CREATE TABLE IF NOT EXISTS users (
  id INT AUTO_INCREMENT PRIMARY KEY,
  full_name VARCHAR(120) NOT NULL,
  email VARCHAR(180) NOT NULL UNIQUE,
  password_hash VARCHAR(255) NOT NULL,
  qualification VARCHAR(100) NOT NULL,
  department VARCHAR(120) NOT NULL,
  graduation_year INT NOT NULL,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  INDEX idx_users_email (email)
) ENGINE=InnoDB;

-- 2. candidate_profiles
CREATE TABLE IF NOT EXISTS candidate_profiles (
  id INT AUTO_INCREMENT PRIMARY KEY,
  user_id INT NOT NULL UNIQUE,
  phone VARCHAR(30) NULL,
  location VARCHAR(120) NULL,
  headline VARCHAR(200) NULL,
  bio TEXT NULL,
  linkedin_url VARCHAR(255) NULL,
  github_url VARCHAR(255) NULL,
  education_summary TEXT NULL,
  projects_summary TEXT NULL,
  internships_summary TEXT NULL,
  skill_profile_json JSON NULL,
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  CONSTRAINT fk_profiles_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
) ENGINE=InnoDB;

-- 3. resumes
CREATE TABLE IF NOT EXISTS resumes (
  id INT AUTO_INCREMENT PRIMARY KEY,
  user_id INT NOT NULL,
  original_filename VARCHAR(255) NOT NULL,
  stored_filename VARCHAR(255) NOT NULL UNIQUE,
  file_size_bytes INT NOT NULL,
  page_count INT NOT NULL DEFAULT 0,
  extracted_text LONGTEXT NULL,
  analysis_json JSON NULL,
  extraction_status VARCHAR(40) NOT NULL DEFAULT 'processed',
  status_message VARCHAR(255) NULL,
  uploaded_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  CONSTRAINT fk_resumes_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
  INDEX idx_resumes_user (user_id)
) ENGINE=InnoDB;

-- 4. skills
CREATE TABLE IF NOT EXISTS skills (
  id INT AUTO_INCREMENT PRIMARY KEY,
  name VARCHAR(100) NOT NULL UNIQUE,
  normalized_name VARCHAR(100) NOT NULL UNIQUE,
  category VARCHAR(60) NOT NULL DEFAULT 'Other',
  is_core_ml_feature TINYINT(1) NOT NULL DEFAULT 0,
  is_custom TINYINT(1) NOT NULL DEFAULT 0,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  INDEX idx_skills_normalized (normalized_name),
  INDEX idx_skills_category (category)
) ENGINE=InnoDB;

-- 5. candidate_skills
CREATE TABLE IF NOT EXISTS candidate_skills (
  id INT AUTO_INCREMENT PRIMARY KEY,
  user_id INT NOT NULL,
  skill_id INT NOT NULL,
  source VARCHAR(30) NOT NULL DEFAULT 'manual', -- resume, manual
  is_confirmed TINYINT(1) NOT NULL DEFAULT 1,
  is_selected_for_assessment TINYINT(1) NOT NULL DEFAULT 1,
  proficiency_note VARCHAR(40) NULL,
  latest_score FLOAT NULL, -- NULL means unassessed; 0.0 means actual zero score
  last_assessed_at DATETIME NULL,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  UNIQUE KEY uq_user_skill (user_id, skill_id),
  CONSTRAINT fk_cskills_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
  CONSTRAINT fk_cskills_skill FOREIGN KEY (skill_id) REFERENCES skills(id) ON DELETE CASCADE,
  INDEX idx_cskills_user (user_id)
) ENGINE=InnoDB;

-- 6. questions
CREATE TABLE IF NOT EXISTS questions (
  id INT AUTO_INCREMENT PRIMARY KEY,
  skill_id INT NOT NULL,
  question_text TEXT NOT NULL,
  option_a VARCHAR(350) NOT NULL,
  option_b VARCHAR(350) NOT NULL,
  option_c VARCHAR(350) NOT NULL,
  option_d VARCHAR(350) NOT NULL,
  correct_answer CHAR(1) NOT NULL,
  explanation TEXT NULL,
  difficulty_level VARCHAR(20) NOT NULL DEFAULT 'fresher',
  source VARCHAR(30) NOT NULL DEFAULT 'seed', -- seed, llm_generated
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  CONSTRAINT fk_questions_skill FOREIGN KEY (skill_id) REFERENCES skills(id) ON DELETE CASCADE,
  INDEX idx_questions_skill (skill_id)
) ENGINE=InnoDB;

-- 7. assessments
CREATE TABLE IF NOT EXISTS assessments (
  id INT AUTO_INCREMENT PRIMARY KEY,
  user_id INT NOT NULL,
  status VARCHAR(25) NOT NULL DEFAULT 'in_progress', -- in_progress, completed
  total_questions INT NOT NULL DEFAULT 0,
  total_correct INT NOT NULL DEFAULT 0,
  overall_score FLOAT NULL,
  started_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  completed_at DATETIME NULL,
  CONSTRAINT fk_assessments_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
  INDEX idx_assessments_user (user_id)
) ENGINE=InnoDB;

-- 8. assessment_questions
CREATE TABLE IF NOT EXISTS assessment_questions (
  id INT AUTO_INCREMENT PRIMARY KEY,
  assessment_id INT NOT NULL,
  question_id INT NOT NULL,
  skill_id INT NOT NULL,
  display_order INT NOT NULL DEFAULT 1,
  UNIQUE KEY uq_assessment_question (assessment_id, question_id),
  CONSTRAINT fk_aq_assessment FOREIGN KEY (assessment_id) REFERENCES assessments(id) ON DELETE CASCADE,
  CONSTRAINT fk_aq_question FOREIGN KEY (question_id) REFERENCES questions(id) ON DELETE CASCADE,
  CONSTRAINT fk_aq_skill FOREIGN KEY (skill_id) REFERENCES skills(id) ON DELETE CASCADE,
  INDEX idx_aq_assessment (assessment_id)
) ENGINE=InnoDB;

-- 9. candidate_answers
CREATE TABLE IF NOT EXISTS candidate_answers (
  id INT AUTO_INCREMENT PRIMARY KEY,
  assessment_id INT NOT NULL,
  question_id INT NOT NULL,
  user_id INT NOT NULL,
  selected_option CHAR(1) NULL,
  is_correct TINYINT(1) NOT NULL DEFAULT 0,
  answered_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  UNIQUE KEY uq_answer_aq (assessment_id, question_id),
  CONSTRAINT fk_answers_assessment FOREIGN KEY (assessment_id) REFERENCES assessments(id) ON DELETE CASCADE,
  CONSTRAINT fk_answers_question FOREIGN KEY (question_id) REFERENCES questions(id) ON DELETE CASCADE,
  CONSTRAINT fk_answers_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
) ENGINE=InnoDB;

-- 10. assessment_scores
CREATE TABLE IF NOT EXISTS assessment_scores (
  id INT AUTO_INCREMENT PRIMARY KEY,
  assessment_id INT NOT NULL,
  user_id INT NOT NULL,
  skill_id INT NOT NULL,
  total_questions INT NOT NULL,
  correct_answers INT NOT NULL,
  incorrect_answers INT NOT NULL,
  score_percentage FLOAT NOT NULL,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  UNIQUE KEY uq_score_assessment_skill (assessment_id, skill_id),
  CONSTRAINT fk_scores_assessment FOREIGN KEY (assessment_id) REFERENCES assessments(id) ON DELETE CASCADE,
  CONSTRAINT fk_scores_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
  CONSTRAINT fk_scores_skill FOREIGN KEY (skill_id) REFERENCES skills(id) ON DELETE CASCADE,
  INDEX idx_scores_user (user_id)
) ENGINE=InnoDB;

-- 11. job_roles
CREATE TABLE IF NOT EXISTS job_roles (
  id INT AUTO_INCREMENT PRIMARY KEY,
  title VARCHAR(120) NOT NULL UNIQUE,
  category VARCHAR(80) NOT NULL,
  description TEXT NOT NULL,
  typical_focus VARCHAR(200) NULL,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB;

-- 12. job_role_skills
CREATE TABLE IF NOT EXISTS job_role_skills (
  id INT AUTO_INCREMENT PRIMARY KEY,
  job_role_id INT NOT NULL,
  skill_id INT NOT NULL,
  importance_weight FLOAT NOT NULL DEFAULT 1.0,
  minimum_target_score FLOAT NOT NULL DEFAULT 65.0,
  is_required TINYINT(1) NOT NULL DEFAULT 1,
  UNIQUE KEY uq_role_skill (job_role_id, skill_id),
  CONSTRAINT fk_jrs_role FOREIGN KEY (job_role_id) REFERENCES job_roles(id) ON DELETE CASCADE,
  CONSTRAINT fk_jrs_skill FOREIGN KEY (skill_id) REFERENCES skills(id) ON DELETE CASCADE
) ENGINE=InnoDB;

-- 13. cluster_training_history
CREATE TABLE IF NOT EXISTS cluster_training_history (
  id INT AUTO_INCREMENT PRIMARY KEY,
  model_version VARCHAR(40) NOT NULL UNIQUE,
  n_clusters INT NOT NULL,
  n_total_records INT NOT NULL,
  n_reference_records INT NOT NULL DEFAULT 0,
  n_real_records INT NOT NULL DEFAULT 0,
  silhouette_score FLOAT NULL,
  inertia FLOAT NULL,
  imputation_strategy VARCHAR(60) NOT NULL DEFAULT 'column_median',
  feature_columns_json JSON NOT NULL,
  evaluation_metrics_json JSON NOT NULL,
  cluster_summaries_json JSON NOT NULL,
  trained_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB;

-- 14. candidate_clusters
CREATE TABLE IF NOT EXISTS candidate_clusters (
  id INT AUTO_INCREMENT PRIMARY KEY,
  user_id INT NOT NULL,
  training_history_id INT NULL,
  model_version VARCHAR(40) NOT NULL,
  cluster_id INT NOT NULL,
  cluster_label VARCHAR(120) NOT NULL,
  cluster_description TEXT NOT NULL,
  distance_to_centroid FLOAT NULL,
  strongest_skills_json JSON NULL,
  weakest_skills_json JSON NULL,
  assessed_features_count INT NOT NULL DEFAULT 0,
  imputed_features_json JSON NULL,
  assigned_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  CONSTRAINT fk_cc_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
  CONSTRAINT fk_cc_history FOREIGN KEY (training_history_id) REFERENCES cluster_training_history(id) ON DELETE SET NULL,
  INDEX idx_cc_user (user_id)
) ENGINE=InnoDB;

-- 15. career_recommendations
CREATE TABLE IF NOT EXISTS career_recommendations (
  id INT AUTO_INCREMENT PRIMARY KEY,
  user_id INT NOT NULL,
  job_role_id INT NOT NULL,
  rank_order INT NOT NULL DEFAULT 1,
  match_score FLOAT NOT NULL,
  coverage_percentage FLOAT NOT NULL,
  strong_skills_json JSON NULL,
  weak_skills_json JSON NULL,
  unassessed_skills_json JSON NULL,
  explanation_text TEXT NOT NULL,
  generated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  CONSTRAINT fk_crec_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
  CONSTRAINT fk_crec_role FOREIGN KEY (job_role_id) REFERENCES job_roles(id) ON DELETE CASCADE,
  INDEX idx_crec_user (user_id)
) ENGINE=InnoDB;

-- 16. learning_recommendations
CREATE TABLE IF NOT EXISTS learning_recommendations (
  id INT AUTO_INCREMENT PRIMARY KEY,
  user_id INT NOT NULL,
  job_role_id INT NULL,
  skill_id INT NULL,
  skill_name VARCHAR(100) NOT NULL,
  priority VARCHAR(20) NOT NULL DEFAULT 'medium', -- high, medium, low
  gap_status VARCHAR(25) NOT NULL, -- weak, unassessed
  current_score FLOAT NULL,
  target_score FLOAT NOT NULL DEFAULT 70.0,
  recommended_topics_json JSON NULL,
  action_steps TEXT NOT NULL,
  generated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  CONSTRAINT fk_lrec_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
  CONSTRAINT fk_lrec_role FOREIGN KEY (job_role_id) REFERENCES job_roles(id) ON DELETE SET NULL,
  CONSTRAINT fk_lrec_skill FOREIGN KEY (skill_id) REFERENCES skills(id) ON DELETE SET NULL,
  INDEX idx_lrec_user (user_id)
) ENGINE=InnoDB;
