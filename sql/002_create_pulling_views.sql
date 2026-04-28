-- ============================================
-- Pulling Modules - Read-Only Views
-- DEV first
-- ============================================

CREATE OR ALTER VIEW dbo.vw_PullingModuleAssignments
AS
SELECT
    pma.JobKey,
    pma.ModuleID,
    pmc.ModuleName,
    pma.ModuleStatus,
    pma.AssignedDateTime,
    pma.LastUpdateDateTime
FROM dbo.PullingModuleAssignment pma
LEFT JOIN dbo.PullingModuleConfig pmc
    ON pma.ModuleID = pmc.ModuleID;
GO