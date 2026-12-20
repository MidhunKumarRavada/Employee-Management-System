# Employee Management System

A full-stack Employee Management System designed to streamline employee administration, attendance tracking, leave management, project allocation, salary management, and payroll processing.

## Overview

The Employee Management System provides a centralized platform for managing organizational employee operations. It includes role-based access control, attendance monitoring, payroll calculations, and administrative dashboards.

## Tech Stack

### Backend
- Python
- FastAPI
- SQLAlchemy
- Alembic
- JWT Authentication
- Pydantic

### Frontend
- React
- Vite
- JavaScript
- CSS

### Database
- SQLite / PostgreSQL (depending on configuration)

### Testing
- Pytest
- FastAPI TestClient

## Key Features

### Authentication and Authorization
- Secure user authentication using JWT.
- Role-based access for Admin, HR, and Employee.
- Protected API endpoints.

### Employee Management
- Create, view, update, and delete employee records.
- Activate and deactivate employees.
- Department assignments.
- Employee directory and search.

### Attendance Management
- Employee check-in and check-out.
- Attendance status tracking.
- Monthly attendance review.
- Attendance correction and absence marking.
- Monthly attendance verification.

### Leave Management
- Submit leave requests.
- Approve or reject leave applications.
- Track leave status and history.

### Project Management
- Create and manage projects.
- Assign employees to projects.
- Track project assignments.

### Salary and Payroll Management
- Manage employee salary structures.
- Maintain salary structure history.
- Generate payroll records.
- Process attendance-based payroll calculations.
- Review, approve, and mark payroll as paid.

### Dashboard and Audit Logs
- Role-based dashboards.
- Track important employee management activities.
- Maintain audit logs for administrative actions.

## Project Structure

```text
Employee-Management-System/
│
├── alembic/
│   └── versions/
│
├── app/
│   ├── core/
│   ├── models/
│   ├── routers/
│   ├── schemas/
│   ├── services/
│   ├── main.py
│   └── database.py
│
├── ems-frontend/
│   ├── src/
│   ├── package.json
│   └── index.html
│
├── tests/
│
├── alembic.ini
├── requirements.txt
└── README.md
```

## Installation and Setup

### 1. Clone the repository

```bash
git clone https://github.com/MidhunKumarRavada/Employee-Management-System.git
cd Employee-Management-System
```

### 2. Backend Setup

Create and activate a virtual environment:

```bash
python -m venv venv
```

Windows PowerShell:

```powershell
.\venv\Scripts\Activate.ps1
```

Install dependencies:

```bash
pip install -r requirements.txt
```

Configure your environment variables in a `.env` file according to your application's configuration. Do not commit real credentials or secrets.

Run database migrations:

```bash
alembic upgrade head
```

Start the backend:

```bash
python -m uvicorn app.main:app --reload
```

Backend URL:

```text
http://127.0.0.1:8000
```

API documentation:

```text
http://127.0.0.1:8000/docs
```

### 3. Frontend Setup

Open another terminal:

```bash
cd ems-frontend
npm install
```

Configure the frontend API URL in its `.env` file using the variable expected by the frontend application.

Start the frontend:

```bash
npm run dev
```

Open the local URL printed by Vite in your terminal.

## Running Tests

From the project root, activate the virtual environment and run:

```bash
python -m pytest -v
```

## API Documentation

FastAPI provides interactive API documentation through Swagger UI:

```text
http://127.0.0.1:8000/docs
```

Use Swagger UI to explore and test the available endpoints.

## Security

- JWT-based authentication.
- Role-based authorization.
- Environment-based configuration for secrets.
- Audit logging for important operations.

## Future Improvements

- Docker-based deployment.
- Cloud deployment.
- Automated CI/CD pipeline.
- Enhanced reporting and analytics.
- Additional integration and security testing.

## Author

**Midhun Kumar Ravada**

GitHub: [MidhunKumarRavada](https://github.com/MidhunKumarRavada)

---

If you find this project useful, consider giving the repository a star!