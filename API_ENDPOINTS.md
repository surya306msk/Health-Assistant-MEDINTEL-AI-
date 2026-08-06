# MedIntel AI — API Endpoints Documentation

This file documents all backend API endpoints available in MedIntel AI, including path parameters, query parameters, request bodies, response models, and descriptions for each action.

All endpoints are prefixed with `/api` (e.g. `http://localhost:8000/api/...`).

---

## 📂 Report Ingestion & Patients

### 1. Ingest a Medical Report
* **Endpoint:** `POST /api/upload`
* **Content-Type:** `multipart/form-data`
* **Parameters:**
  * `file` (File, Required): PDF, Image, or TXT file of the medical report.
  * `patient_name` (Form Field, Required): Name of the patient (e.g., `John Doe`).
  * `patient_id` (Form Field, Optional): UUID of an existing patient to add report to.
  * `dob` (Form Field, Optional): Date of birth (`YYYY-MM-DD`).
  * `gender` (Form Field, Optional): Patient gender (e.g., `Male`, `Female`).
* **Description:** Runs the multi-agent pipeline (OCR → Data Extraction → Risk Assessment → Summary creation).
* **Response Example (`UploadResponse`):**
  ```json
  {
    "report_id": "d68ebd90-09a8-4286-9db8-ec48995a5f1e",
    "patient_id": "3bbb7aa5-6405-49bf-b59a-506f73107aad",
    "extracted_tests": 12,
    "risk_flags": [
      { "name": "Hemoglobin", "status": "Low", "priority": "Critical" }
    ],
    "summary": "Patient displays low hemoglobin...",
    "message": "Report processed successfully"
  }
  ```

### 2. List All Patients
* **Endpoint:** `GET /api/patients`
* **Response Model:** `list[PatientOut]`
* **Description:** Returns all patients registered in the database, ordered by creation date.

### 3. Get Patient Reports
* **Endpoint:** `GET /api/reports/{patient_id}`
* **Response Model:** `list[ReportOut]`
* **Description:** Retrieves all uploaded reports and extracted lab tests for a specific patient.

---

## 🧠 Medical Workspace Features

### 4. Get Timeline Trends
* **Endpoint:** `GET /api/timeline?patient_id={patient_id}`
* **Response Model:** `TimelineResponse`
* **Description:** Returns chronological points for each lab test to plot longitudinal comparison trends.
* **Response Example:**
  ```json
  {
    "patient_id": "3bbb7aa5-...",
    "series": [
      {
        "test_name": "Hemoglobin",
        "trend_summary": "Hemoglobin has increased 5% over 2 readings.",
        "points": [
          { "date": "2026-07-28", "value": 10.5, "unit": "g/dL", "status": "Low" }
        ]
      }
    ]
  }
  ```

### 5. Get Doctor-Ready Summary (with Translation)
* **Endpoint:** `GET /api/summary?patient_id={patient_id}&lang={lang}`
* **Query Parameters:**
  * `patient_id` (string, Required): The UUID of the patient.
  * `lang` (string, Optional): The translation language code (e.g. `es` for Spanish, `hi` for Hindi).
* **Response Model:** `SummaryResponse`
* **Description:** Gets a structured patient overview, highlighting abnormal findings, improvements, and recommendations. Translates values on-the-fly if `lang` is set.

### 6. RAG Chat Q&A (with Translation)
* **Endpoint:** `POST /api/chat`
* **Request Body (`ChatRequest`):**
  ```json
  {
    "patient_id": "3bbb7aa5-6405-49bf-b59a-506f73107aad",
    "question": "What is my hemoglobin level?",
    "lang": "es"
  }
  ```
* **Response Model:** `ChatResponse`
* **Description:** Hybrid RAG pipeline answering questions about the patient's records. Translates answer on-the-fly if `lang` is set.

---

## 📅 Follow-Up Reminders

### 7. Get Reminders
* **Endpoint:** `GET /api/reminders?patient_id={patient_id}`
* **Response Model:** `list[Reminder]`
* **Description:** Retrieves all follow-up actions and reminders identified for the patient.

### 8. Toggle Reminder Status
* **Endpoint:** `POST /api/reminders/{reminder_id}/toggle`
* **Description:** Toggles the reminder task status between `"pending"` and `"completed"`.
* **Response Example:**
  ```json
  {
    "status": "success",
    "new_status": "completed"
  }
  ```

---

## 🛡️ MedIntel Admin ("MedIntel")

All admin routes require **HTTP Basic Authorization** credentials (`admin` / `adminpass`).

### 9. Get Admin Patient Database
* **Endpoint:** `GET /api/admin/patients`
* **Headers:** `Authorization: Basic <credentials>`
* **Description:** Admin dashboard metrics for all patients, report counts, and reminder counts.

### 10. Delete Patient & Cascade
* **Endpoint:** `DELETE /api/admin/patients/{patient_id}`
* **Headers:** `Authorization: Basic <credentials>`
* **Description:** Deletes the patient record and cascades to delete all their reports, lab tests, and reminders.

### 11. Get Admin Reports Database
* **Endpoint:** `GET /api/admin/reports`
* **Headers:** `Authorization: Basic <credentials>`
* **Description:** Admin metrics showing all uploaded reports, dates, and local storage file paths.

### 12. Delete Report
* **Endpoint:** `DELETE /api/admin/reports/{report_id}`
* **Headers:** `Authorization: Basic <credentials>`
* **Description:** Deletes a specific report and its associated extracted lab test records.
