I. Application Structure
  1. Dashboard
    Landing page for the application
  
    Currently a placeholder with no active functionality
  
  2. Staff Management
    Manage all staff members and their core attributes:
    
    Add staff by name
    
    Assign role: Manager, Assistant, or Staff
    
    Set fixed availability attributes (for staff with consistent schedules)
    
    Mark staff as Active or Inactive
    
    Define specific day-by-day availability for fixed-schedule staff
    
  3. Availability Editor
    Define monthly availability for each staff member:
    
    Select Year and Month
    
    Choose a staff member and set availability per day
    
    Availability codes:
    
    OFF — Not working
    
    AM — Available for morning shift
    
    AE — Available for evening shift
    
    AA — Available all day
    
    UM — Unavailable for morning
    
    UE — Unavailable for evening
    
    UA — Unavailable all day
    
    This page is primarily used for staff with fluctuating schedules.
    
  4. Manual Schedule Editor
    Tools for generating and adjusting monthly schedules:
    
    Select Year and Month
    
    Optional toggle for using 2 or 3 staff per shift
    
    Load Month
    
    Builds the calendar grid aligned to correct weekdays
    
    Fill Schedule
    
    Automatically generates a schedule based on availability
    
    Save Schedule
    
    Stores the schedule in the database
    
    Export CSV
    
    Outputs the schedule for external use
    
    Clear Schedule
    
    Removes all assignments for the selected month
    
    Optional Features
    Filtered Staff Dropdowns
    
    Each shift dropdown only shows staff available for that specific day and shift
    
    Allows partial manual scheduling before auto-filling remaining shifts
    
    “None” Option
    
    Used when fewer staff are needed for certain shifts
    
    Supports mid-month changes (e.g., switching from 2 → 3 staff per shift)
    
  Beta Status
    This application is still under active development.
    Known areas for improvement include:
    
    UI polish
    
    Additional validation
    
    Expanded reporting tools
    
    Enhanced schedule visualization
    
    Bug reports and feature requests are welcome.
    
    Project Goals
    Provide barn managers with a reliable, user-friendly scheduling tool
    
    Support both fixed and fluctuating staff availability
    
    Automate repetitive scheduling tasks
    
    Maintain flexibility for manual adjustments
    
    Ensure long-term maintainability and extensibility
  
  Contributions
    Contributions, suggestions, and feedback are welcome as the project evolves.
