-- ============================================
-- Pause Job in Pulling Module
-- DEV ONLY
-- ============================================

CREATE OR ALTER PROCEDURE dbo.PausePullingJob
    @JobKey VARCHAR(100),
    @ActionBy VARCHAR(100)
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

    -- Must be IN_PROGRESS
    IF NOT EXISTS (
        SELECT 1 FROM dbo.PullingModuleAssignment
        WHERE JobKey = @JobKey AND ModuleStatus = 'IN_PROGRESS'
    )
    BEGIN
        RAISERROR('Job not in IN_PROGRESS status', 16, 1);
        RETURN;
    END

    -- Update status
    UPDATE dbo.PullingModuleAssignment
    SET
        ModuleStatus = 'PAUSED',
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
        'PAUSED',
        @ActionBy
    FROM dbo.PullingModuleAssignment
    WHERE JobKey = @JobKey;

END
GO
