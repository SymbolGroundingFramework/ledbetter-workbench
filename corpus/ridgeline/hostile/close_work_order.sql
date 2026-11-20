-- Stored procedure export: no tables, but a real artifact.
CREATE OR REPLACE PROCEDURE ops.close_work_order (
    p_wo_id IN NUMBER,
    p_closed_by IN VARCHAR2
) AS
BEGIN
    UPDATE ops.work_order
       SET wo_status = 'CLOSED'
     WHERE wo_id = p_wo_id;
    COMMIT;
END;
/
