from fastapi import FastAPI, Form, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
import pyodbc

app = FastAPI()
templates = Jinja2Templates(directory="app/templates")

conn_str = (
    "Driver={ODBC Driver 18 for SQL Server};"
    "Server=tcp:wpss.database.windows.net,1433;"
    "Database=wps_dev;"
    "Uid=wps_api_user;"
    "Pwd=Warehouse#2026Secure!;"
    "Encrypt=yes;"
    "TrustServerCertificate=yes;"
)

def get_connection():
    return pyodbc.connect(conn_str)


@app.get("/")
def home():
    return {"app": "Pulling Modules", "status": "running"}


@app.get("/pulling/supervisor/available")
def get_supervisor_available_jobs(request: Request):
    conn = None
    try:
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute("""
            SELECT
                w.[Key] AS JobKey,
                w.JobID,
                w.Division,
                w.Task,
                w.Quantity,
                w.JobStatus
            FROM dbo.WPS w
            LEFT JOIN dbo.PullingModuleAssignment p
                ON w.[Key] = p.JobKey
            WHERE p.JobKey IS NULL
              AND w.JobStatus = 'UNASSIGNED'
            ORDER BY
                w.Division ASC,
                w.JobID ASC
        """)

        rows = cursor.fetchall()

        result = []
        for r in rows:
            result.append({
                "JobKey": r.JobKey,
                "JobID": r.JobID,
                "Division": r.Division,
                "Task": r.Task,
                "Quantity": r.Quantity,
                "JobStatus": r.JobStatus
            })

        return templates.TemplateResponse("supervisor_assignment.html", {
            "request": request,
            "jobs": result
        })
    finally:
        if conn:
            conn.close()


@app.post("/pulling/supervisor/jobs/{job_key}/assign")
def assign_supervisor_job(job_key: str, module_id: int = Form(...)):
    conn = None
    try:
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute(
            "EXEC dbo.AssignJobToPullingModule @JobKey=?, @ModuleID=?, @ActionBy=?",
            job_key,
            module_id,
            "SYSTEM"
        )
        conn.commit()
    finally:
        if conn:
            conn.close()

    return RedirectResponse(
        url="/pulling/supervisor/available",
        status_code=303
    )


@app.post("/pulling/supervisor/batch-assign")
def batch_assign_supervisor_jobs(
    selected_jobs: list[str] = Form(...),
    module_id: int = Form(...),
    supervisor: str = Form(...)
):
    conn = None
    try:
        conn = get_connection()
        cursor = conn.cursor()
        for job_key in selected_jobs:
            cursor.execute(
                "EXEC dbo.AssignJobToPullingModule @JobKey=?, @ModuleID=?, @ActionBy=?",
                job_key,
                module_id,
                "SYSTEM"
            )
        conn.commit()
    finally:
        if conn:
            conn.close()

    return RedirectResponse(
        url="/pulling/supervisor/available",
        status_code=303
    )


@app.get("/pulling/module/{module_id}")
def get_module_board(module_id: int):
    if module_id not in [1, 2, 3]:
        raise HTTPException(status_code=400, detail="Invalid module_id")

    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT 
            p.JobKey,
            p.ModuleID,
            p.ModuleStatus,
            w.JobID,
            w.Division,
            w.Task,
            w.Quantity,
            w.JobStatus
        FROM dbo.PullingModuleAssignment p
        LEFT JOIN dbo.WPS w
            ON p.JobKey = w.[Key]
        WHERE p.ModuleID = ?
        ORDER BY p.AssignedDateTime DESC
    """, module_id)

    rows = cursor.fetchall()

    result = []
    for r in rows:
        result.append({
            "JobKey": r.JobKey,
            "ModuleID": r.ModuleID,
            "ModuleStatus": r.ModuleStatus,
            "JobID": r.JobID,
            "Division": r.Division,
            "Task": r.Task,
            "Quantity": r.Quantity,
            "JobStatus": r.JobStatus
        })

    conn.close()
    return result


@app.get("/pulling/module/{module_id}/view", response_class=HTMLResponse)
def get_module_board_view(request: Request, module_id: int):
    if module_id not in [1, 2, 3]:
        raise HTTPException(status_code=400, detail="Invalid module_id")

    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT
            p.JobKey,
            p.ModuleID,
            p.ModuleStatus,
            w.JobID,
            w.Division,
            w.Task,
            w.Quantity,
            w.JobStatus
        FROM dbo.PullingModuleAssignment p
        LEFT JOIN dbo.WPS w
            ON p.JobKey = w.[Key]
        WHERE p.ModuleID = ?
        ORDER BY p.AssignedDateTime DESC
    """, module_id)

    rows = cursor.fetchall()

    unassigned = []
    in_progress = []
    paused = []
    completed = []

    for r in rows:
        row = {
            "JobKey": r.JobKey,
            "ModuleID": r.ModuleID,
            "ModuleStatus": r.ModuleStatus,
            "JobID": r.JobID,
            "Division": r.Division,
            "Task": r.Task,
            "Quantity": r.Quantity,
            "JobStatus": r.JobStatus
        }

        status = (r.ModuleStatus or "").strip().lower()
        if status == "unassigned":
            unassigned.append(row)
        elif status in ["in_progress", "in progress"]:
            in_progress.append(row)
        elif status == "paused":
            paused.append(row)
        elif status == "completed":
            completed.append(row)

    conn.close()

    return templates.TemplateResponse("module_board.html", {
        "request": request,
        "module_id": module_id,
        "unassigned": unassigned,
        "in_progress": in_progress,
        "paused": paused,
        "completed": completed
    })

@app.post("/pulling/job/{job_key}/start")
def start_pulling_job(job_key: str, module_id: int = Form(...)):
    conn = None
    try:
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute(
            "EXEC dbo.StartPullingJob @JobKey=?, @ActionBy=?",
            job_key,
            "SYSTEM"
        )
        conn.commit()
    finally:
        if conn:
            conn.close()

    return RedirectResponse(
        url=f"/pulling/module/{module_id}/view",
        status_code=303
    )


@app.post("/pulling/job/{job_key}/pause")
def pause_pulling_job(job_key: str, module_id: int = Form(...)):
    conn = None
    try:
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute(
            "EXEC dbo.PausePullingJob @JobKey=?, @ActionBy=?",
            job_key,
            "SYSTEM"
        )
        conn.commit()
    finally:
        if conn:
            conn.close()

    return RedirectResponse(
        url=f"/pulling/module/{module_id}/view",
        status_code=303
    )


@app.post("/pulling/job/{job_key}/restart")
def restart_pulling_job(job_key: str, module_id: int = Form(...)):
    conn = None
    try:
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute("""
            UPDATE dbo.PullingModuleAssignment
            SET ModuleStatus = 'IN_PROGRESS'
            WHERE JobKey = ?
              AND ModuleStatus = 'PAUSED'
        """, job_key)
        conn.commit()
    finally:
        if conn:
            conn.close()

    return RedirectResponse(
        url=f"/pulling/module/{module_id}/view",
        status_code=303
    )


@app.post("/pulling/job/{job_key}/complete")
def complete_pulling_job(job_key: str, module_id: int = Form(...)):
    conn = None
    try:
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute(
            "EXEC dbo.CompletePullingJob @JobKey=?, @ActionBy=?",
            job_key,
            "SYSTEM"
        )
        cursor.execute("""
            UPDATE dbo.WPS
            SET JobStatus = 'COMPLETED',
                IsComplete = 'Y',
                QtyCompleted = Quantity,
                FinishDateTime = GETDATE(),
                FinishTime = CONVERT(time, GETDATE())
            WHERE [Key] = ?
        """, job_key)
        conn.commit()
    finally:
        if conn:
            conn.close()

    return RedirectResponse(
        url=f"/pulling/module/{module_id}/view",
        status_code=303
    )
