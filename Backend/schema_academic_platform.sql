-- Run these once if you want to apply the new academic-platform columns manually.

ALTER TABLE users ADD COLUMN registration_number VARCHAR(128) NULL;
ALTER TABLE users ADD COLUMN university_name VARCHAR(255) NULL;
ALTER TABLE users ADD COLUMN department VARCHAR(255) NULL;
ALTER TABLE users ADD COLUMN program_degree VARCHAR(255) NULL;

ALTER TABLE certificates ADD COLUMN transaction_hash VARCHAR(255) NULL;
ALTER TABLE certificates ADD COLUMN certificate_pdf_path VARCHAR(255) NULL;
ALTER TABLE certificates ADD COLUMN student_photo_path VARCHAR(255) NULL;
ALTER TABLE certificates ADD COLUMN qr_code_path VARCHAR(255) NULL;
ALTER TABLE certificates ADD COLUMN certificate_status VARCHAR(50) NOT NULL DEFAULT 'issued';
ALTER TABLE certificates ADD COLUMN grade VARCHAR(50) NULL;
ALTER TABLE certificates ADD COLUMN percentage VARCHAR(50) NULL;
