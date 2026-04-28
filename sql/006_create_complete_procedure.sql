-- ============================================
-- Complete Job in Pulling Module
-- DEV ONLY
-- ============================================

CREATE OR ALTER PROCEDURE dbo.CompletePullingJob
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

    -- Must be IN_PROGRESS or PAUSED
    IF NOT EXISTS (
        SELECT 1 FROM dbo.PullingModuleAssignment
        WHERE JobKey = @JobKey AND ModuleStatus IN ('IN_PROGRESS', 'PAUSED')
    )
    BEGIN
        RAISERROR('Job must be in IN_PROGRESS or PAUSED status to complete', 16, 1);
        RETURN;
    END

    -- Update status
    UPDATE dbo.PullingModuleAssignment
    SET
        ModuleStatus = 'COMPLETED',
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
        'COMPLETED',
        @ActionBy
    FROM dbo.PullingModuleAssignment
    WHERE JobKey = @JobKey;

END
GO
