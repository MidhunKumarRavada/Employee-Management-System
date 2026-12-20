from fastapi import FastAPI

from app.database import engine, Base
from app.models.employee import Employee
from app.models.department import Department
from app.routers.employee import router as employee_router
from app.routers.department import router as department_router
from app.routers import auth
from app.routers import users
from app.routers import attendance
from app.routers import leave
from app.routers import project
from app.routers import salary
from app.routers import payroll
from app.routers import dashboard
from app.routers import audit
from fastapi.middleware.cors import CORSMiddleware

app = FastAPI(
    title="Employee Management System",
    version="1.0.0"
)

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

app.include_router(audit.router)
app.include_router(dashboard.router)
app.include_router(users.router)
app.include_router(auth.router)
app.include_router(employee_router)
app.include_router(project.router)
app.include_router(salary.router)
app.include_router(payroll.router)
app.include_router(department_router)
app.include_router(attendance.router)
app.include_router(leave.router)

@app.get("/")
def root():
    return {"message": "Employee Management System API is running"}