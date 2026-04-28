-- ============================================
-- Pulling Modules - Core Tables
-- ============================================

-- 1. Module Config (3 modules)
IF OBJECT_ID('dbo.PullingModuleConfig', 'U') IS NULL
BEGIN
    CREATE TABLE dbo.PullingModuleConfig (
        ModuleID INT PRIMARY KEY,
        ModuleName NVARCHAR(100) NOT NULL,
        IsActive BIT NOT NULL DEFAULT 1,
        CreatedDateTime DATETIME NOT NULL DEFAULT GETDATE()
    );

    INSERT INTO dbo.PullingModuleConfig (ModuleID, ModuleName)
    VALUES
        (1, 'Pulling Module 1'),
        (2, 'Pulling Module 2'),
        (3, 'Pulling Module 3');
END
GO


-- 2. Module Supervisor Assignment
IF OBJECT_ID('dbo.PullingModuleSupervisor', 'U') IS NULL
BEGIN
    CREATE TABLE dbo.PullingModuleSupervisor (
        ID INT IDENTITY(1,1) PRIMARY KEY,
        ModuleID INT NOT NULL,
        SupervisorName NVARCHAR(200) NOT NULL,
        EffectiveDateTime DATETIME NOT NULL DEFAULT GETDATE(),
        IsActive BIT NOT NULL DEFAULT 1
    );
END
GO


-- 3. Job Assignment to Module (LINK TO WPS JOBS)
IF OBJECT_ID('dbo.PullingModuleAssignment', 'U') IS NULL
BEGIN
    CREATE TABLE dbo.PullingModuleAssignment (
        JobKey NVARCHAR(100) PRIMARY KEY,  -- links to WPS
        ModuleID INT NOT NULL,
        ModuleStatus NVARCHAR(50) NOT NULL DEFAULT 'UNASSIGNED',
        AssignedDateTime DATETIME NOT NULL DEFAULT GETDATE(),
        LastUpdateDateTime DATETIME NOT NULL DEFAULT GETDATE()
    );
END
GO


-- 4. Movement / Activity History
IF OBJECT_ID('dbo.PullingModuleHistory', 'U') IS NULL
BEGIN
    CREATE TABLE dbo.PullingModuleHistory (
        HistoryID INT IDENTITY(1,1) PRIMARY KEY,
        JobKey NVARCHAR(100) NOT NULL,
        FromModuleID INT NULL,
        ToModuleID INT NULL,
        ActionType NVARCHAR(50) NOT NULL, -- ASSIGNED, MOVED, STARTED, PAUSED, COMPLETED
        QtyCompleted INT NULL,
        ActionBy NVARCHAR(200) NULL,
        ActionDateTime DATETIME NOT NULL DEFAULT GETDATE(),
        Notes NVARCHAR(500) NULL
    );
END
GO