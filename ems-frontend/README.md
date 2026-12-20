# PeopleOS Frontend

React + Vite frontend for the Employee Management System backend supplied with this project.

## Features

- JWT login using the backend's OAuth2 password-form endpoint (`POST /auth/login`)
- Role-aware navigation for Admin, HR and Employee accounts
- Admin/HR dashboard and employee self-service dashboard
- Employee directory and department management
- Attendance check-in/check-out, history and monthly attendance verification
- Leave application, cancellation and review
- Project listing, creation and employee assignment
- Salary structure creation and display
- Payroll generation, approval, payment marking and employee payslip listing
- User account provisioning (the supplied backend exposes `POST /users/`, but no user-list endpoint)
- Admin audit log

## Requirements

- Node.js 18+ (Node 20 LTS recommended)
- The supplied FastAPI backend running
- PostgreSQL configured for the backend

## Run the frontend

1. Extract this folder.
2. Open a terminal in the frontend folder.
3. Install dependencies:

   ```bash
   npm install
   ```

4. Copy `.env.example` to `.env` and set the backend URL:

   ```env
   VITE_API_URL=http://127.0.0.1:8000
   ```

5. Start the development server:

   ```bash
   npm run dev
   ```

6. Open the URL printed by Vite, normally `http://localhost:5173`.

## Backend CORS configuration

The supplied backend `app/main.py` does not currently configure CORS. The browser will block requests from the Vite origin until CORS is enabled.

Add this import to `app/main.py`:

```python
from fastapi.middleware.cors import CORSMiddleware
```

Immediately after the `app = FastAPI(...)` declaration, add:

```python
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
```

Restart FastAPI after making this change.

## API compatibility notes

- Login uses `application/x-www-form-urlencoded` because the backend uses `OAuth2PasswordRequestForm`.
- User account provisioning is supported through `POST /users/`. The backend currently has no `GET /users/` endpoint, so the UI deliberately does not attempt to list accounts.
- The UI does not invent backend capabilities. For example, the payslip view currently summarizes the selected payroll in a notification rather than generating a downloadable PDF because the supplied backend has no PDF endpoint.
- Salary structures are created as new effective-dated records. The backend intentionally rejects direct salary edits to preserve salary history.
- Some backend endpoints are role-restricted. The frontend hides management navigation for roles that cannot use those APIs, while the backend remains the authority for access control.

## Production build

```bash
npm run build
npm run preview
```

The generated static site is written to `dist/`.
