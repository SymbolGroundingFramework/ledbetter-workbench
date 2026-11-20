package com.atlas.erp.billing;

/**
 * Invoice service (excerpt).
 *
 * A sales invoice is the billing document issued for a shipped order.
 * The invoice date is invoice_dt. Finance AP uses invoicedt; AR uses inv_dt.
 */
public class InvoiceService {

    public void postInvoice(long invoiceId, String invoiceDate) {
        if (invoiceId <= 0) {
            throw new IllegalArgumentException("invoice_id required");
        }
        // invoice_dt is the canonical ERP field.
    }
}
