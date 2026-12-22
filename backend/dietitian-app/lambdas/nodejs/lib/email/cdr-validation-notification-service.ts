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
    // Whether to say which fields did not match
    includeMismatchedFields: boolean;
    // Whether to show the credential id that was uploaded
    includeCredentialId: boolean;
}

const MISMATCHED_FIELD_LABELS: Record<string, string> = {
    givenName: 'first name',
    familyName: 'last name',
    dateOfBirth: 'date of birth'
};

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

    private formatLicense(license: CdrValidationFailedLicense, failure: FailureDescription): string {
        let line = `- ${license.providerFirstName} ${license.providerLastName} ` +
            `(Provider ID: ${license.providerId}, License type: ${license.licenseType}`;

        if (failure.includeCredentialId && license.rdCredId) {
            line += `, Credential ID: ${license.rdCredId}`;
        }
        line += ')';

        if (failure.includeMismatchedFields && license.mismatchedFields?.length) {
            const fields = license.mismatchedFields.map((field) => MISMATCHED_FIELD_LABELS[field] ?? field);

            line += ` - does not match: ${fields.join(', ')}`;
        }

        return line;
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
        const bodyText = `${failure.problem}\n\n` +
            `${licenses.map((license) => this.formatLicense(license, failure)).join('\n')}\n\n` +
            `${REMEDIATION_TEXT}\n\n` +
            `This message was sent because of a license uploaded to the ${compactConfig.compactName} compact.`;

        this.insertHeader(report, subject);
        this.insertBody(report, bodyText, 'left', true);
        this.insertFooter(report);

        const htmlContent = this.renderTemplate(report);

        await this.sendEmail({
            htmlContent,
            subject,
            recipients,
            errorMessage: `Unable to send ${templateName} email`
        });
    }

    /** No credential ID was uploaded, so there was nothing to validate */
    public async sendIdNotUploadedEmail(
        compact: string, jurisdiction: string, licenses: CdrValidationFailedLicense[]
    ): Promise<void> {
        await this.sendFailureEmail(compact, jurisdiction, licenses, {
            subject: 'Licenses uploaded without a credential ID',
            problem: 'The following licenses were uploaded without a Registered Dietitian credential ID ' +
                '(rdCredId), so their credentials could not be validated:',
            includeMismatchedFields: false,
            includeCredentialId: false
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
            includeMismatchedFields: false,
            includeCredentialId: true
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
            includeMismatchedFields: false,
            includeCredentialId: true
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
            includeMismatchedFields: true,
            includeCredentialId: true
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
            includeMismatchedFields: true,
            includeCredentialId: true
        }, 'cdrValidationIdInvalidAndDetailsMismatch');
    }
}
