from fastapi import FastAPI, Form, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
import pyodbc

app = FastAPI()
templates = Jinja2Templates(directory="app/templates")

conn_str = (
    "Driver={ODBC Driver 18 for SQL Server};"
    "Server=tcp:wpss.database.windows.net,1433;"
    "Database=wps;"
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


@app.get("/pulling/admin", response_class=HTMLResponse)
def get_pulling_admin(request: Request):
    conn = None
    try:
        conn = get_connection()
        cursor = conn.cursor()

        cursor.execute("""
            SELECT SupervisorID, SupervisorName, IsActive
            FROM dbo.PullingSupervisor
            ORDER BY IsActive DESC, SupervisorName
        """)
        supervisors = [
            {
                "SupervisorID": r.SupervisorID,
                "SupervisorName": r.SupervisorName,
                "IsActive": r.IsActive
            }
            for r in cursor.fetchall()
        ]

        cursor.execute("""
            SELECT FunctionID, FunctionName, IsActive
            FROM dbo.PullingFunction
            ORDER BY IsActive DESC, FunctionName
        """)
        functions = [
            {
                "FunctionID": r.FunctionID,
                "FunctionName": r.FunctionName,
                "IsActive": r.IsActive
            }
            for r in cursor.fetchall()
        ]

        return templates.TemplateResponse(request, "pulling_admin.html", {
            "request": request,
            "supervisors": supervisors,
            "functions": functions
        })
    finally:
        if conn:
            conn.close()


@app.post("/pulling/admin/supervisors")
def create_pulling_supervisor(
    supervisor_id: str = Form(...),
    supervisor_name: str = Form(...)
):
    supervisor_id = supervisor_id.strip()
    supervisor_name = supervisor_name.strip()
    conn = None
    try:
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute("""
            DECLARE @sid NVARCHAR(50) = ?
            DECLARE @sname NVARCHAR(100) = ?

            IF NOT EXISTS (
                SELECT 1 FROM dbo.PullingSupervisor WHERE SupervisorID = @sid
            )
            BEGIN
                INSERT INTO dbo.PullingSupervisor (
                    SupervisorID,
                    SupervisorName,
                    IsActive
                )
                VALUES (@sid, @sname, 1)
            END
        """, supervisor_id, supervisor_name)
        conn.commit()
    finally:
        if conn:
            conn.close()

    return RedirectResponse(url="/pulling/admin", status_code=303)


@app.post("/pulling/admin/functions")
def create_pulling_function(
    function_id: str = Form(...),
    function_name: str = Form(...)
):
    function_id = function_id.strip()
    function_name = function_name.strip()
    conn = None
    try:
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute("""
            DECLARE @fid NVARCHAR(50) = ?
            DECLARE @fname NVARCHAR(100) = ?

            IF NOT EXISTS (
                SELECT 1 FROM dbo.PullingFunction WHERE FunctionID = @fid
            )
            BEGIN
                INSERT INTO dbo.PullingFunction (
                    FunctionID,
                    FunctionName,
                    IsActive
                )
                VALUES (@fid, @fname, 1)
            END
        """, function_id, function_name)
        conn.commit()
    finally:
        if conn:
            conn.close()

    return RedirectResponse(url="/pulling/admin", status_code=303)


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
                w.Store,
                w.Task,
                w.Quantity,
                w.JobStatus
            FROM dbo.WPS w
            LEFT JOIN dbo.PullingModuleAssignment p
                ON w.[Key] = p.JobKey
            WHERE p.JobKey IS NULL
              AND w.JobStatus = 'UNASSIGNED'
              AND NOT EXISTS (
                  SELECT 1
                  FROM dbo.BundleDetail bd
                  WHERE bd.JobKey = w.[Key]
              )
              AND (
                  w.PlannedWorkDate IS NULL
                  OR w.PlannedWorkDate <= CAST(GETDATE() AS date)
                  OR ISNULL(w.ReleaseToToday, 0) = 1
              )
            ORDER BY
                w.Division ASC,
                w.JobID ASC
        """)

        rows = cursor.fetchall()

        cursor.execute("""
            SELECT SupervisorID, SupervisorName
            FROM dbo.PullingSupervisor
            ORDER BY SupervisorName
        """)
        supervisors = [
            {"SupervisorID": r.SupervisorID, "SupervisorName": r.SupervisorName}
            for r in cursor.fetchall()
        ]

        cursor.execute("""
            SELECT FunctionID, FunctionName
            FROM dbo.PullingFunction
            ORDER BY FunctionName
        """)
        functions = [
            {"FunctionID": r.FunctionID, "FunctionName": r.FunctionName}
            for r in cursor.fetchall()
        ]

        result = []
        for r in rows:
            result.append({
                "JobKey": r.JobKey,
                "JobID": r.JobID,
                "Division": r.Division,
                "Store": r.Store,
                "Task": r.Task,
                "Quantity": r.Quantity,
                "JobStatus": r.JobStatus
            })

        return templates.TemplateResponse(request, "supervisor_assignment.html", {
            "request": request,
            "jobs": result,
            "supervisors": supervisors,
            "functions": functions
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
    supervisor: str = Form(...),
    function_id: str = Form(...)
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
            cursor.execute("""
                UPDATE dbo.PullingModuleAssignment
                SET SupervisorID = ?,
                    FunctionID = ?
                WHERE JobKey = ?
            """, supervisor, function_id, job_key)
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
            w.Store,
            w.Task,
            w.Quantity,
            w.Operator,
            w.Machine,
            w.LateFlag,
            w.StartTime,
            COALESCE(w.ExpectedFinishTime, w.ExpectedFinishTime_Calc) AS ExpectedFinishTime,
            w.FinishTime,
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


def render_module_board_view(request: Request, filter_mode: str, filter_value, module_id: int, supervisor_id: str | None = None):
    if filter_mode == "module":
        where_sql = "p.ModuleID = ?"
    elif filter_mode == "supervisor":
        where_sql = "p.SupervisorID = ?"
    else:
        raise HTTPException(status_code=400, detail="Invalid board filter")

    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT
            p.JobKey,
            p.ModuleID,
            p.ModuleStatus,
            s.SupervisorName,
            f.FunctionName,
            w.JobID,
            w.Division,
            w.Store,
            w.Task,
            w.Quantity,
            w.Operator,
            w.Machine,
            w.LateFlag,
            w.StartTime,
            COALESCE(w.ExpectedFinishTime, w.ExpectedFinishTime_Calc) AS ExpectedFinishTime,
            w.FinishTime,
            w.JobStatus
        FROM dbo.PullingModuleAssignment p
        LEFT JOIN dbo.WPS w
            ON p.JobKey = w.[Key]
        LEFT JOIN dbo.PullingSupervisor s
            ON p.SupervisorID = s.SupervisorID
        LEFT JOIN dbo.PullingFunction f
            ON p.FunctionID = f.FunctionID
        WHERE """ + where_sql + """
        ORDER BY p.AssignedDateTime DESC
    """, filter_value)

    rows = cursor.fetchall()

    cursor.execute("""
        SELECT OperatorName
        FROM dbo.Lookup_Operators_New
        WHERE IsActive = 1
        ORDER BY OperatorName
    """)
    operators = [r.OperatorName for r in cursor.fetchall()]

    cursor.execute("""
        SELECT DISTINCT Division, Task
        FROM dbo.vw_WPS_JobStartTasks
        ORDER BY Division, Task
    """)
    tasks_by_division = {}
    for r in cursor.fetchall():
        division = (r.Division or "").strip()
        task = (r.Task or "").strip()
        if division and task:
            tasks_by_division.setdefault(division, []).append(task)

    cursor.execute("""
        SELECT MachineName
        FROM dbo.Lookup_Machines_New
        WHERE IsActive = 1
        ORDER BY MachineName
    """)
    machines = [r.MachineName for r in cursor.fetchall()]

    unassigned = []
    in_progress = []
    paused = []
    completed = []
    supervisor_name = None
    function_name = None

    for r in rows:
        if supervisor_name is None and r.SupervisorName:
            supervisor_name = r.SupervisorName
        if function_name is None and r.FunctionName:
            function_name = r.FunctionName

        row = {
            "JobKey": r.JobKey,
            "ModuleID": r.ModuleID,
            "ModuleStatus": r.ModuleStatus,
            "PullingAssigned": r.JobKey is not None,
            "PullingModuleID": r.ModuleID,
            "PullingModuleStatus": r.ModuleStatus,
            "JobID": r.JobID,
            "Division": r.Division,
            "Store": r.Store,
            "Task": r.Task,
            "Quantity": r.Quantity,
            "Operator": r.Operator,
            "Machine": r.Machine,
            "LateFlag": r.LateFlag,
            "StartTime": r.StartTime,
            "ExpectedFinishTime": r.ExpectedFinishTime,
            "FinishTime": r.FinishTime,
            "JobStatus": r.JobStatus,
            "Tasks": tasks_by_division.get((r.Division or "").strip(), [])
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

    return templates.TemplateResponse(request, "module_board.html", {
        "request": request,
        "module_id": module_id,
        "supervisor_id": supervisor_id,
        "supervisor_name": supervisor_name,
        "function_name": function_name,
        "unassigned": unassigned,
        "in_progress": in_progress,
        "paused": paused,
        "completed": completed,
        "operators": operators,
        "machines": machines
    })


@app.get("/pulling/module/{module_id}/view", response_class=HTMLResponse)
def get_module_board_view(request: Request, module_id: int):
    if module_id not in [1, 2, 3]:
        raise HTTPException(status_code=400, detail="Invalid module_id")

    return render_module_board_view(request, "module", module_id, module_id)


@app.get("/pulling/supervisor/{supervisor_id}/view", response_class=HTMLResponse)
def get_supervisor_board_view(request: Request, supervisor_id: str):
    return render_module_board_view(request, "supervisor", supervisor_id, 1, supervisor_id)


@app.get("/pulling/s/{supervisor_id}")
def redirect_short_supervisor_board(supervisor_id: str):
    return RedirectResponse(
        url=f"/pulling/supervisor/{supervisor_id}/view",
        status_code=303
    )


@app.get("/pulling/control", response_class=HTMLResponse)
def get_pulling_control(request: Request):
    conn = None
    try:
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute("""
            SELECT
                p.ModuleID,
                p.ModuleStatus,
                w.JobID,
                w.Division,
                w.Store,
                w.Task,
                w.Quantity
            FROM dbo.PullingModuleAssignment p
            LEFT JOIN dbo.WPS w
                ON p.JobKey = w.[Key]
            WHERE p.ModuleID IN (1, 2, 3)
            ORDER BY
                p.ModuleID ASC,
                p.LastUpdateDateTime DESC
        """)

        modules = {1: [], 2: [], 3: []}
        for r in cursor.fetchall():
            modules[r.ModuleID].append({
                "JobID": r.JobID,
                "Division": r.Division,
                "Store": r.Store,
                "Task": r.Task,
                "Quantity": r.Quantity,
                "ModuleStatus": r.ModuleStatus
            })

        return templates.TemplateResponse(request, "pulling_control.html", {
            "request": request,
            "modules": modules
        })
    finally:
        if conn:
            conn.close()


@app.post("/pulling/job/{job_key}/start")
def start_pulling_job(
    job_key: str,
    module_id: int = Form(...),
    operator: str = Form(...),
    machine: str = Form(...),
    task: str | None = Form(None),
    supervisor_id: str | None = Form(None)
):
    conn = None
    try:
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute(
            "EXEC dbo.StartPullingJob @JobKey=?, @ActionBy=?",
            job_key,
            "SYSTEM"
        )
        cursor.execute("""
            UPDATE dbo.WPS
            SET JobStatus = 'IN_PROGRESS',
                IsComplete = 'N',
                StartDateTime = CAST(SYSUTCDATETIME() AT TIME ZONE 'UTC' AT TIME ZONE 'Eastern Standard Time' AS datetime),
                StartTime = CONVERT(time, CAST(SYSUTCDATETIME() AT TIME ZONE 'UTC' AT TIME ZONE 'Eastern Standard Time' AS datetime)),
                Operator = ?,
                Machine = ?,
                Task = COALESCE(NULLIF(?, ''), Task)
            WHERE [Key] = ?
        """, operator, machine, task, job_key)
        conn.commit()
    finally:
        if conn:
            conn.close()

    redirect_url = (
        f"/pulling/supervisor/{supervisor_id}/view"
        if supervisor_id
        else f"/pulling/module/{module_id}/view"
    )
    return RedirectResponse(url=redirect_url, status_code=303)


@app.post("/pulling/job/{job_key}/pause")
def pause_pulling_job(job_key: str, module_id: int = Form(...), supervisor_id: str | None = Form(None)):
    conn = None
    try:
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute(
            "EXEC dbo.PausePullingJob @JobKey=?, @ActionBy=?",
            job_key,
            "SYSTEM"
        )
        cursor.execute("""
            UPDATE dbo.WPS
            SET JobStatus = 'PAUSED'
            WHERE [Key] = ?
        """, job_key)
        conn.commit()
    finally:
        if conn:
            conn.close()

    redirect_url = (
        f"/pulling/supervisor/{supervisor_id}/view"
        if supervisor_id
        else f"/pulling/module/{module_id}/view"
    )
    return RedirectResponse(url=redirect_url, status_code=303)


@app.post("/pulling/job/{job_key}/restart")
def restart_pulling_job(job_key: str, module_id: int = Form(...), supervisor_id: str | None = Form(None)):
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
        cursor.execute("""
            UPDATE dbo.WPS
            SET JobStatus = 'IN_PROGRESS'
            WHERE [Key] = ?
        """, job_key)
        conn.commit()
    finally:
        if conn:
            conn.close()

    redirect_url = (
        f"/pulling/supervisor/{supervisor_id}/view"
        if supervisor_id
        else f"/pulling/module/{module_id}/view"
    )
    return RedirectResponse(url=redirect_url, status_code=303)


@app.post("/pulling/job/{job_key}/complete")
def complete_pulling_job(job_key: str, module_id: int = Form(...), supervisor_id: str | None = Form(None)):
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

    redirect_url = (
        f"/pulling/supervisor/{supervisor_id}/view"
        if supervisor_id
        else f"/pulling/module/{module_id}/view"
    )
    return RedirectResponse(url=redirect_url, status_code=303)
