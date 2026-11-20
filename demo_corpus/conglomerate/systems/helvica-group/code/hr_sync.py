# Helvica Group HR sync.
# Every employee reports to exactly one manager; no self-reporting.
def validate_manager(employee_id, manager_id):
    if employee_id == manager_id:
        raise ValueError("an employee cannot manage themselves")
    # UPDATE employee SET manager_id = ? WHERE employee_id = ?
