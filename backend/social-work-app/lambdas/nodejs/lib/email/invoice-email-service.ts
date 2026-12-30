import { InvoiceReport } from '../models/invoice';

const MONTH_NAMES = [
    'January',
    'February',
    'March',
    'April',
    'May',
    'June',
    'July',
    'August',
    'September',
    'October',
    'November',
    'December',
] as const;

export function formatBillingMonth(billingMonth: string): string {
    const [year, month] = billingMonth.split('-').map(Number);

    return `${MONTH_NAMES[month - 1]} ${year}`;
}

export function invoiceSubject(report: InvoiceReport): string {
    return `Monthly Invoice for ${report.compactName} Compact`;
}

export function invoiceBody(report: InvoiceReport): string {
    return `Please find attached the monthly invoices for the ${report.compactName} Compact for ${formatBillingMonth(report.billingMonth)}. `
        + `Billable licenses: ${report.totalBillable}. `
        + `Total owed: $${report.totalOwed.toFixed(2)}.`;
}
