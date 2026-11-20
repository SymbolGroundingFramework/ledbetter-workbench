-- PL-SQL: assign a manager, enforcing the no-self-report rule.
CREATE OR REPLACE PROCEDURE assign_manager (
  p_employee_id IN NUMBER,
  p_manager_id  IN NUMBER
) AS
BEGIN
  IF p_employee_id = p_manager_id THEN
    RAISE_APPLICATION_ERROR(-20001, 'an employee cannot manage themselves');
  END IF;
  UPDATE employee SET manager_id = p_manager_id WHERE employee_id = p_employee_id;
END;
/
