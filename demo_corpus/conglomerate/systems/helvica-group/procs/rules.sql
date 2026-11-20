-- Helvica Group: assign a manager, enforcing no self-report.
CREATE PROCEDURE usp_AssignManager @employee_id INT, @manager_id INT AS
BEGIN
  IF @employee_id = @manager_id
    THROW 50010, 'an employee cannot manage themselves', 1;
  UPDATE employee SET manager_id = @manager_id WHERE employee_id = @employee_id;
END
