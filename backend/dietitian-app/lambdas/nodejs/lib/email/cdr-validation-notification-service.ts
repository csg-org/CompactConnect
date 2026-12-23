import { BaseEmailService } from './base-email-service';

/**
 * One license that failed validation against the external CDR credential service.
 */
export interface CdrValidationFailedLicense {
    providerFirstName: string;
    providerLastName: string;
    providerId: string;
    licenseType: string;
    // The credential id the state uploaded. Not present when the state did not upload one.
    rdCredId?: string;
    // The license fields that did not match CDR, from givenName, familyName and dateOfBirth
    mismatchedFields?: string[];
}

interface FailureDescription {
    subject: string;
    // Explains what was wrong with the licenses listed after it
    problem: string;
    // 'identifiers' lists the license's First Name, Last Name, Credential ID and Provider ID. 'discrepancies' lists
    // its First Name, Last Name, Credential ID and what did not agree with CDR.
    columns: 'identifiers' | 'discrepancies';
    // For 'discrepancies', whether the credential being invalid is one of them
    credentialInvalid?: boolean;
}

const DISCREPANCY_LABELS: Record<string, string> = {
    givenName: 'First Name',
    familyName: 'Last Name',
    dateOfBirth: 'Date of Birth'
};

const CREDENTIAL_INVALID_LABEL = 'Credentials Invalid';

// Shown in place of a credential ID that was not uploaded
const NO_VALUE = '\u2014';

// An email lists at most this many licenses. When there are more, the email lists the first of them and attaches a
// CSV file of all of them, so a large upload does not make an email too long to read (or for mail clients to show).
const MAX_TABLE_ROWS = 50;

const REMEDIATION_TEXT = 'To correct this, please upload the license again with the correct Registered Dietitian ' +
    'credential ID (rdCredId). If this license is validated through another process, upload it with ' +
    'alternateValidationPath set to true. If the license should not be active, please upload it as inactive.';

// The message JurisdictionClient.getJurisdictionConfiguration throws when there is no such configuration
const JURISDICTION_NOT_FOUND_MESSAGE = 'Jurisdiction configuration not found';

/**
 * Service for the emails that tell a state its uploaded licenses could not be validated against the external CDR
 * credential service. Each email lists every affected license for one kind of failure, so a large upload produces
 * one email per kind of failure rather than one per license.
 */
export class CdrValidationNotificationService extends BaseEmailService {
    private async getJurisdictionOperationsRecipients(compact: string, jurisdiction: string): Promise<string[]> {
        try {
            const jurisdictionConfig = await this.jurisdictionClient.getJurisdictionConfiguration(
                compact, jurisdiction
            );

            return jurisdictionConfig.jurisdictionOperationsTeamEmails ?? [];
        } catch (error) {
            // A state that has no configuration is noted and skipped: there is nobody to send to, and trying again
            // would not change that.
            if (error instanceof Error && error.message.startsWith(JURISDICTION_NOT_FOUND_MESSAGE)) {
                this.logger.warn('No jurisdiction configuration for CDR validation notification email', {
                    compact: compact,
                    jurisdiction: jurisdiction,
                });
                return [];
            }
            // Anything else (e.g. DynamoDB being unavailable) says nothing about who to send to. Fail, so the
            // request is retried rather than the state never being told.
            throw error;
        }
    }

    /** What did not agree with CDR for this license, e.g. "Credentials Invalid, First Name, Date of Birth" */
    private getDiscrepancies(license: CdrValidationFailedLicense, failure: FailureDescription): string {
        const discrepancies = failure.credentialInvalid ? [CREDENTIAL_INVALID_LABEL] : [];

        for (const field of license.mismatchedFields ?? []) {
            discrepancies.push(DISCREPANCY_LABELS[field] ?? field);
        }
        return discrepancies.join(', ');
    }

    private escapeHtml(value: string): string {
        return value
            .replace(/&/g, '&amp;')
            .replace(/</g, '&lt;')
            .replace(/>/g, '&gt;')
            .replace(/"/g, '&quot;')
            .replace(/'/g, '&#39;');
    }

    /**
     * A table of the licenses with the columns the failure calls for. Everything in it came from an upload, so
     * everything in it is escaped.
     */
    private buildTable(licenses: CdrValidationFailedLicense[], failure: FailureDescription): string {
        const lastColumn = failure.columns === 'identifiers' ? 'Provider ID' : 'Discrepancy';
        const cellStyle = 'padding:8px 10px;border-bottom:1px solid #E5E7EB;vertical-align:top;word-break:break-word;';
        const headerStyle = `${cellStyle}background-color:#F4F6F8;color:#767676;font-weight:bold;text-align:left;`;
        const cell = (value: string, style: string = cellStyle) => `<td style="${style}">${this.escapeHtml(value)}</td>`;

        const header = ['First Name', 'Last Name', 'Credential ID', lastColumn]
            .map((title) => `<th style="${headerStyle}">${title}</th>`)
            .join('');
        const rows = licenses.map((license) => {
            const lastValue = failure.columns === 'identifiers'
                ? license.providerId
                : this.getDiscrepancies(license, failure);

            return '<tr>' +
                cell(license.providerFirstName) +
                cell(license.providerLastName) +
                cell(license.rdCredId || NO_VALUE) +
                cell(lastValue) +
                '</tr>';
        });

        return '<table role="presentation" width="100%" cellpadding="0" cellspacing="0" ' +
            'style="border-collapse:collapse;width:100%;font-size:13px;">' +
            `<thead><tr>${header}</tr></thead><tbody>${rows.join('')}</tbody></table>`;
    }

    /** A CSV of every license, which also gives each one's license type, for a spreadsheet */
    private buildCsv(licenses: CdrValidationFailedLicense[], failure: FailureDescription): string {
        const hasDiscrepancies = failure.columns === 'discrepancies';
        const header = ['First Name', 'Last Name', 'Credential ID', 'Provider ID', 'License type'];

        if (hasDiscrepancies) {
            header.push('Discrepancy');
        }
        const rows = licenses.map((license) => {
            const row = [
                license.providerFirstName,
                license.providerLastName,
                license.rdCredId ?? '',
                license.providerId,
                license.licenseType
            ];

            if (hasDiscrepancies) {
                row.push(this.getDiscrepancies(license, failure));
            }
            return row;
        });

        // The byte order mark makes Excel read names with accents as UTF-8
        return '\uFEFF' + [header, ...rows].map((row) => row.map((value) => this.csvCell(value)).join(',')).join('\r\n');
    }

    private csvCell(value: string): string {
        // A value that starts with one of these is run as a formula by spreadsheets, and values here come from an upload
        const safe = /^[=+\-@\t\r]/.test(value) ? `'${value}` : value;

        return `"${safe.replace(/"/g, '""')}"`;
    }

    private async sendFailureEmail(
        compact: string,
        jurisdiction: string,
        licenses: CdrValidationFailedLicense[],
        failure: FailureDescription,
        templateName: string
    ): Promise<void> {
        this.logger.info('Sending CDR validation failure email', {
            compact: compact,
            jurisdiction: jurisdiction,
            template: templateName,
            licenseCount: licenses.length
        });

        const recipients = await this.getJurisdictionOperationsRecipients(compact, jurisdiction);

        if (recipients.length === 0) {
            this.logger.warn('No recipients found for CDR validation failure notification', {
                compact: compact,
                jurisdiction: jurisdiction,
                template: templateName
            });
            return;
        }

        const compactConfig = await this.compactConfigurationClient.getCompactConfiguration(compact);
        const report = this.getNewEmailTemplate();
        const noun = licenses.length === 1 ? 'license' : 'licenses';
        const subject = `${failure.subject} (${licenses.length} ${noun})`;
        const tooManyForTable = licenses.length > MAX_TABLE_ROWS;
        const closingText = (tooManyForTable
            ? `Only the first ${MAX_TABLE_ROWS} of the ${licenses.length} licenses are listed above. ` +
                'All of them, including their license types, are in the attached CSV file.\n\n'
            : '') +
            `${REMEDIATION_TEXT}\n\n` +
            `This message was sent because of a license uploaded to the ${compactConfig.compactName} compact.`;

        this.insertHeader(report, subject);
        this.insertBody(report, failure.problem, 'left', true, { padding: { top: 24, bottom: 16, right: 40, left: 40 }});
        this.insertHtml(report, this.buildTable(licenses.slice(0, MAX_TABLE_ROWS), failure));
        this.insertBody(report, closingText, 'left', true);
        this.insertFooter(report);

        const htmlContent = this.renderTemplate(report);

        if (tooManyForTable) {
            await this.sendEmailWithAttachments({
                htmlContent,
                subject,
                recipients,
                errorMessage: `Unable to send ${templateName} email`,
                attachments: [
                    {
                        filename: `${compact}-${jurisdiction}-${templateName}-${new Date().toISOString().slice(0, 10)}.csv`,
                        content: this.buildCsv(licenses, failure),
                        contentType: 'text/csv; charset=utf-8'
                    }
                ]
            });
        } else {
            await this.sendEmail({
                htmlContent,
                subject,
                recipients,
                errorMessage: `Unable to send ${templateName} email`
            });
        }
    }

    /** No credential ID was uploaded, so there was nothing to validate */
    public async sendIdNotUploadedEmail(
        compact: string, jurisdiction: string, licenses: CdrValidationFailedLicense[]
    ): Promise<void> {
        await this.sendFailureEmail(compact, jurisdiction, licenses, {
            subject: 'Licenses uploaded without a credential ID',
            problem: 'The following licenses were uploaded without a Registered Dietitian credential ID ' +
                '(rdCredId), so their credentials could not be validated:',
            columns: 'identifiers'
        }, 'cdrValidationIdNotUploaded');
    }

    /** The credential ID does not exist in CDR */
    public async sendIdNotFoundEmail(
        compact: string, jurisdiction: string, licenses: CdrValidationFailedLicense[]
    ): Promise<void> {
        await this.sendFailureEmail(compact, jurisdiction, licenses, {
            subject: 'Credential IDs not found',
            problem: 'The Registered Dietitian credential ID uploaded for each of the following licenses could not ' +
                'be found:',
            columns: 'identifiers'
        }, 'cdrValidationIdNotFound');
    }

    /** The credential ID exists in CDR but the credential is not valid */
    public async sendIdInvalidEmail(
        compact: string, jurisdiction: string, licenses: CdrValidationFailedLicense[]
    ): Promise<void> {
        await this.sendFailureEmail(compact, jurisdiction, licenses, {
            subject: 'Credential IDs are not valid',
            problem: 'The Registered Dietitian credential ID uploaded for each of the following licenses was ' +
                'found, but the credential is not valid:',
            columns: 'identifiers'
        }, 'cdrValidationIdInvalid');
    }

    /** The credential is valid, but belongs to someone whose details differ from the license */
    public async sendDetailsMismatchEmail(
        compact: string, jurisdiction: string, licenses: CdrValidationFailedLicense[]
    ): Promise<void> {
        await this.sendFailureEmail(compact, jurisdiction, licenses, {
            subject: 'Credential details do not match licenses',
            problem: 'The Registered Dietitian credential ID uploaded for each of the following licenses is valid, ' +
                'but the details on file for that credential do not match the license:',
            columns: 'discrepancies'
        }, 'cdrValidationDetailsMismatch');
    }

    /** The credential is not valid, and the details on file for it also differ from the license */
    public async sendIdInvalidAndDetailsMismatchEmail(
        compact: string, jurisdiction: string, licenses: CdrValidationFailedLicense[]
    ): Promise<void> {
        await this.sendFailureEmail(compact, jurisdiction, licenses, {
            subject: 'Credential IDs are not valid and details do not match licenses',
            problem: 'The Registered Dietitian credential ID uploaded for each of the following licenses was found, ' +
                'but the credential is not valid and the details on file for it do not match the license:',
            columns: 'discrepancies',
            credentialInvalid: true
        }, 'cdrValidationIdInvalidAndDetailsMismatch');
    }
}
