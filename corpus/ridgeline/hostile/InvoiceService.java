package com.ridgeline.billing;

/** Closes an invoice after the final approval. */
public class InvoiceService {
    public void closeInvoice(long invoiceId, String actor) {
        if (invoiceId <= 0) {
            throw new IllegalArgumentException("invoice id required");
        }
        // In production this calls the ERP service.
    }
}
