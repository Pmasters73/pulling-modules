-- ============================================
-- Assign Job to Pulling Module
-- DEV ONLY
-- ============================================

CREATE OR ALTER PROCEDURE dbo.AssignJobToPullingModule
    @JobKey NVARCHAR(100),
    @ModuleID INT,
    @ActionBy NVARCHAR(200) = NULL
AS
BEGIN
    SET NOCOUNT ON;

    -- Validate Module
    IF NOT EXISTS (
        SELECT 1 FROM dbo.PullingModuleConfig WHERE ModuleID = @ModuleID AND IsActive = 1
    )
    BEGIN
        RAISERROR('Invalid ModuleID', 16, 1);
        RETURN;
    END

    -- Prevent duplicate assignment
    IF EXISTS (
        SELECT 1 FROM dbo.PullingModuleAssignment WHERE JobKey = @JobKey
    )
    BEGIN
        RAISERROR('Job already assigned to a module', 16, 1);
        RETURN;
    END

    -- Insert assignment
    INSERT INTO dbo.PullingModuleAssignment (
        JobKey,
        ModuleID,
        ModuleStatus,
        AssignedDateTime,
        LastUpdateDateTime
    )
    VALUES (
        @JobKey,
        @ModuleID,
        'UNASSIGNED',
        GETDATE(),
        GETDATE()
    );

    -- Log history
    INSERT INTO dbo.PullingModuleHistory (
        JobKey,
        FromModuleID,
        ToModuleID,
        ActionType,
        ActionBy
    )
    VALUES (
        @JobKey,
        NULL,
        @ModuleID,
        'ASSIGNED',
        @ActionBy
    );
END
GO