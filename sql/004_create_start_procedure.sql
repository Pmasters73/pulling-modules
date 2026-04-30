-- ============================================
-- Start Job in Pulling Module
-- DEV ONLY
-- ============================================

CREATE OR ALTER PROCEDURE dbo.StartPullingJob
    @JobKey NVARCHAR(100),
    @ActionBy NVARCHAR(200) = NULL
AS
BEGIN
    SET NOCOUNT ON;

    -- Must exist
    IF NOT EXISTS (
        SELECT 1 FROM dbo.PullingModuleAssignment WHERE JobKey = @JobKey
    )
    BEGIN
        RAISERROR('Job not assigned to any module', 16, 1);
        RETURN;
    END

    -- Must be UNASSIGNED
    IF NOT EXISTS (
        SELECT 1 FROM dbo.PullingModuleAssignment 
        WHERE JobKey = @JobKey AND ModuleStatus = 'UNASSIGNED'
    )
    BEGIN
        RAISERROR('Job not in UNASSIGNED status', 16, 1);
        RETURN;
    END

    -- Update status
    UPDATE dbo.PullingModuleAssignment
    SET 
        ModuleStatus = 'IN_PROGRESS',
        LastUpdateDateTime = GETDATE()
    WHERE JobKey = @JobKey;

    -- Log history
    INSERT INTO dbo.PullingModuleHistory (
        JobKey,
        FromModuleID,
        ToModuleID,
        ActionType,
        ActionBy
    )
    SELECT
        JobKey,
        ModuleID,
        ModuleID,
        'STARTED',
        @ActionBy
    FROM dbo.PullingModuleAssignment
    WHERE JobKey = @JobKey;

END
GO