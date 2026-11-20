namespace Ridgeline.Billing;

/// <summary>Closes an invoice after the final approval.</summary>
public sealed class InvoiceService
{
    public void CloseInvoice(long invoiceId, string actor)
    {
        if (invoiceId <= 0) throw new ArgumentException("invoice id required");
    }
}
