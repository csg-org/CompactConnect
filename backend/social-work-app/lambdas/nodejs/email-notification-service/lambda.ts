import type { LambdaInterface } from '@aws-lambda-powertools/commons/types';
import { Logger } from '@aws-lambda-powertools/logger';
import { DynamoDBClient } from '@aws-sdk/client-dynamodb';
import { SESv2Client } from '@aws-sdk/client-sesv2';
import { S3Client } from '@aws-sdk/client-s3';
import { Context } from 'aws-lambda';

import { EnvironmentVariablesService } from '../lib/environment-variables-service';
import { CompactConfigurationClient } from '../lib/compact-configuration-client';
import { JurisdictionClient } from '../lib/jurisdiction-client';
import { EmailNotificationService, EncumbranceNotificationService, InvestigationNotificationService } from '../lib/email';
import { EmailNotificationEvent, EmailNotificationResponse } from '../lib/models/email-notification-service-event';

const environmentVariables = new EnvironmentVariablesService();
const logger = new Logger({ logLevel: environmentVariables.getLogLevel() });

interface LambdaProperties {
    dynamoDBClient: DynamoDBClient;
    sesClient: SESv2Client;
    s3Client?: S3Client;
}

export class Lambda implements LambdaInterface {
    private readonly emailService: EmailNotificationService;
    private readonly encumbranceService: EncumbranceNotificationService;
    private readonly investigationService: InvestigationNotificationService;

    constructor(props: LambdaProperties) {
        const compactConfigurationClient = new CompactConfigurationClient({
            logger: logger,
            dynamoDBClient: props.dynamoDBClient,
        });

        const jurisdictionClient = new JurisdictionClient({
            logger: logger,
            dynamoDBClient: props.dynamoDBClient,
        });

        this.encumbranceService = new EncumbranceNotificationService({
            logger: logger,
            sesClient: props.sesClient,
            compactConfigurationClient: compactConfigurationClient,
            jurisdictionClient: jurisdictionClient
        });

        this.emailService = new EmailNotificationService({
            logger: logger,
            sesClient: props.sesClient,
            s3Client: props.s3Client,
            compactConfigurationClient: compactConfigurationClient,
            jurisdictionClient: jurisdictionClient
        });

        this.investigationService = new InvestigationNotificationService({
            logger: logger,
            sesClient: props.sesClient,
            compactConfigurationClient: compactConfigurationClient,
            jurisdictionClient: jurisdictionClient
        });
    }

    /**
     * Lambda handler for email notification service
     *
     * This handler sends an email notification based on the requested email template.
     * See README in this directory for information on using this service.
     *
     * @param event - Email notification event
     * @param context - Lambda context
     * @returns Email notification response
     */
    @logger.injectLambdaContext({ resetKeys: true })
    public async handler(event: EmailNotificationEvent, _context: Context): Promise<EmailNotificationResponse> {
        logger.info('Processing event', { template: event.template, compact: event.compact, jurisdiction: event.jurisdiction });

        // Check if FROM_ADDRESS is configured
        if (environmentVariables.getFromAddress() === 'NONE') {
            logger.info('No from address configured for environment');
            return {
                message: 'No from address configured for environment, unable to send email'
            };
        }

        switch (event.template) {
        case 'licenseEncumbranceProviderNotification':
            if (!event.templateVariables.providerFirstName
                || !event.templateVariables.providerLastName
                || !event.templateVariables.encumberedJurisdiction
                || !event.templateVariables.licenseType
                || !event.templateVariables.effectiveStartDate) {
                throw new Error('Missing required template variables for licenseEncumbranceProviderNotification template.');
            }
            await this.encumbranceService.sendLicenseEncumbranceProviderNotificationEmail(
                event.compact,
                event.specificEmails || [],
                event.templateVariables.providerFirstName,
                event.templateVariables.providerLastName,
                event.templateVariables.encumberedJurisdiction,
                event.templateVariables.licenseType,
                event.templateVariables.effectiveStartDate
            );
            break;
        case 'licenseEncumbranceStateNotification':
            if (!event.jurisdiction) {
                throw new Error('Missing required jurisdiction field for licenseEncumbranceStateNotification template.');
            }
            if (!event.templateVariables.providerFirstName
                || !event.templateVariables.providerLastName
                || !event.templateVariables.providerId
                || !event.templateVariables.encumberedJurisdiction
                || !event.templateVariables.licenseType
                || !event.templateVariables.effectiveStartDate) {
                throw new Error('Missing required template variables for licenseEncumbranceStateNotification template.');
            }
            await this.encumbranceService.sendLicenseEncumbranceStateNotificationEmail(
                event.compact,
                event.jurisdiction,
                event.templateVariables.providerFirstName,
                event.templateVariables.providerLastName,
                event.templateVariables.providerId,
                event.templateVariables.encumberedJurisdiction,
                event.templateVariables.licenseType,
                event.templateVariables.effectiveStartDate
            );
            break;
        case 'licenseEncumbranceLiftingProviderNotification':
            if (!event.templateVariables.providerFirstName
                || !event.templateVariables.providerLastName
                || !event.templateVariables.liftedJurisdiction
                || !event.templateVariables.licenseType
                || !event.templateVariables.effectiveLiftDate) {
                throw new Error('Missing required template variables for licenseEncumbranceLiftingProviderNotification template.');
            }
            await this.encumbranceService.sendLicenseEncumbranceLiftingProviderNotificationEmail(
                event.compact,
                event.specificEmails || [],
                event.templateVariables.providerFirstName,
                event.templateVariables.providerLastName,
                event.templateVariables.liftedJurisdiction,
                event.templateVariables.licenseType,
                event.templateVariables.effectiveLiftDate
            );
            break;
        case 'licenseEncumbranceLiftingStateNotification':
            if (!event.jurisdiction) {
                throw new Error('Missing required jurisdiction field for licenseEncumbranceLiftingStateNotification template.');
            }
            if (!event.templateVariables.providerFirstName
                || !event.templateVariables.providerLastName
                || !event.templateVariables.providerId
                || !event.templateVariables.liftedJurisdiction
                || !event.templateVariables.licenseType
                || !event.templateVariables.effectiveLiftDate) {
                throw new Error('Missing required template variables for licenseEncumbranceLiftingStateNotification template.');
            }
            await this.encumbranceService.sendLicenseEncumbranceLiftingStateNotificationEmail(
                event.compact,
                event.jurisdiction,
                event.templateVariables.providerFirstName,
                event.templateVariables.providerLastName,
                event.templateVariables.providerId,
                event.templateVariables.liftedJurisdiction,
                event.templateVariables.licenseType,
                event.templateVariables.effectiveLiftDate
            );
            break;
        case 'privilegeEncumbranceProviderNotification':
            if (!event.templateVariables.providerFirstName
                || !event.templateVariables.providerLastName
                || !event.templateVariables.encumberedJurisdiction
                || !event.templateVariables.licenseType
                || !event.templateVariables.effectiveStartDate) {
                throw new Error('Missing required template variables for privilegeEncumbranceProviderNotification template.');
            }
            await this.encumbranceService.sendPrivilegeEncumbranceProviderNotificationEmail(
                event.compact,
                event.specificEmails || [],
                event.templateVariables.providerFirstName,
                event.templateVariables.providerLastName,
                event.templateVariables.encumberedJurisdiction,
                event.templateVariables.licenseType,
                event.templateVariables.effectiveStartDate
            );
            break;
        case 'privilegeEncumbranceStateNotification':
            if (!event.jurisdiction) {
                throw new Error('Missing required jurisdiction field for privilegeEncumbranceStateNotification template.');
            }
            if (!event.templateVariables.providerFirstName
                || !event.templateVariables.providerLastName
                || !event.templateVariables.providerId
                || !event.templateVariables.encumberedJurisdiction
                || !event.templateVariables.licenseType
                || !event.templateVariables.effectiveStartDate) {
                throw new Error('Missing required template variables for privilegeEncumbranceStateNotification template.');
            }
            await this.encumbranceService.sendPrivilegeEncumbranceStateNotificationEmail(
                event.compact,
                event.jurisdiction,
                event.templateVariables.providerFirstName,
                event.templateVariables.providerLastName,
                event.templateVariables.providerId,
                event.templateVariables.encumberedJurisdiction,
                event.templateVariables.licenseType,
                event.templateVariables.effectiveStartDate
            );
            break;
        case 'privilegeEncumbranceLiftingProviderNotification':
            if (!event.templateVariables.providerFirstName
                || !event.templateVariables.providerLastName
                || !event.templateVariables.liftedJurisdiction
                || !event.templateVariables.licenseType
                || !event.templateVariables.effectiveLiftDate) {
                throw new Error('Missing required template variables for privilegeEncumbranceLiftingProviderNotification template.');
            }
            await this.encumbranceService.sendPrivilegeEncumbranceLiftingProviderNotificationEmail(
                event.compact,
                event.specificEmails || [],
                event.templateVariables.providerFirstName,
                event.templateVariables.providerLastName,
                event.templateVariables.liftedJurisdiction,
                event.templateVariables.licenseType,
                event.templateVariables.effectiveLiftDate
            );
            break;
        case 'privilegeEncumbranceLiftingStateNotification':
            if (!event.jurisdiction) {
                throw new Error('Missing required jurisdiction field for privilegeEncumbranceLiftingStateNotification template.');
            }
            if (!event.templateVariables.providerFirstName
                || !event.templateVariables.providerLastName
                || !event.templateVariables.providerId
                || !event.templateVariables.liftedJurisdiction
                || !event.templateVariables.licenseType
                || !event.templateVariables.effectiveLiftDate) {
                throw new Error('Missing required template variables for privilegeEncumbranceLiftingStateNotification template.');
            }
            await this.encumbranceService.sendPrivilegeEncumbranceLiftingStateNotificationEmail(
                event.compact,
                event.jurisdiction,
                event.templateVariables.providerFirstName,
                event.templateVariables.providerLastName,
                event.templateVariables.providerId,
                event.templateVariables.liftedJurisdiction,
                event.templateVariables.licenseType,
                event.templateVariables.effectiveLiftDate
            );
            break;
        case 'licenseInvestigationStateNotification':
            if (!event.jurisdiction) {
                throw new Error('No jurisdiction provided for license investigation state notification email');
            }
            if (!event.templateVariables?.providerFirstName
                || !event.templateVariables?.providerLastName
                || !event.templateVariables?.providerId
                || !event.templateVariables?.investigationJurisdiction
                || !event.templateVariables?.licenseType) {
                throw new Error('Missing required template variables for licenseInvestigationStateNotification template.');
            }
            await this.investigationService.sendLicenseInvestigationStateNotificationEmail(
                event.compact,
                event.jurisdiction,
                event.templateVariables.providerFirstName,
                event.templateVariables.providerLastName,
                event.templateVariables.providerId,
                event.templateVariables.investigationJurisdiction,
                event.templateVariables.licenseType
            );
            break;
        case 'licenseInvestigationClosedStateNotification':
            if (!event.jurisdiction) {
                throw new Error('No jurisdiction provided for license investigation closed state notification email');
            }
            if (!event.templateVariables?.providerFirstName
                || !event.templateVariables?.providerLastName
                || !event.templateVariables?.providerId
                || !event.templateVariables?.investigationJurisdiction
                || !event.templateVariables?.licenseType) {
                throw new Error('Missing required template variables for licenseInvestigationClosedStateNotification template.');
            }
            await this.investigationService.sendLicenseInvestigationClosedStateNotificationEmail(
                event.compact,
                event.jurisdiction,
                event.templateVariables.providerFirstName,
                event.templateVariables.providerLastName,
                event.templateVariables.providerId,
                event.templateVariables.investigationJurisdiction,
                event.templateVariables.licenseType
            );
            break;
        case 'privilegeInvestigationStateNotification':
            if (!event.jurisdiction) {
                throw new Error('No jurisdiction provided for privilege investigation state notification email');
            }
            if (!event.templateVariables?.providerFirstName
                || !event.templateVariables?.providerLastName
                || !event.templateVariables?.providerId
                || !event.templateVariables?.investigationJurisdiction
                || !event.templateVariables?.licenseType) {
                throw new Error('Missing required template variables for privilegeInvestigationStateNotification template.');
            }
            await this.investigationService.sendPrivilegeInvestigationStateNotificationEmail(
                event.compact,
                event.jurisdiction,
                event.templateVariables.providerFirstName,
                event.templateVariables.providerLastName,
                event.templateVariables.providerId,
                event.templateVariables.investigationJurisdiction,
                event.templateVariables.licenseType
            );
            break;
        case 'privilegeInvestigationClosedStateNotification':
            if (!event.jurisdiction) {
                throw new Error('No jurisdiction provided for privilege investigation closed state notification email');
            }
            if (!event.templateVariables?.providerFirstName
                || !event.templateVariables?.providerLastName
                || !event.templateVariables?.providerId
                || !event.templateVariables?.investigationJurisdiction
                || !event.templateVariables?.licenseType) {
                throw new Error('Missing required template variables for privilegeInvestigationClosedStateNotification template.');
            }
            await this.investigationService.sendPrivilegeInvestigationClosedStateNotificationEmail(
                event.compact,
                event.jurisdiction,
                event.templateVariables.providerFirstName,
                event.templateVariables.providerLastName,
                event.templateVariables.providerId,
                event.templateVariables.investigationJurisdiction,
                event.templateVariables.licenseType
            );
            break;
        case 'CompactInvoiceReporting':
            if (!event.templateVariables?.reportS3Path
                || !event.templateVariables?.billingMonth
                || event.templateVariables.totalBillable === undefined
                || event.templateVariables.totalOwed === undefined) {
                throw new Error('Missing required template variables for CompactInvoiceReporting template');
            }
            await this.emailService.sendCompactInvoiceEmail(
                event.compact,
                event.templateVariables.reportS3Path,
                event.templateVariables.billingMonth,
                event.templateVariables.totalBillable,
                event.templateVariables.totalOwed,
                event.recipientType,
                event.specificEmails
            );
            break;
        case 'homeJurisdictionChangeNotification':
            if (!event.jurisdiction) {
                throw new Error('Missing required jurisdiction field for home jurisdiction change notification template.');
            }
            if (!event.templateVariables?.providerFirstName
                || !event.templateVariables?.providerLastName
                || !event.templateVariables?.providerId
                || !event.templateVariables?.previousJurisdiction
                || !event.templateVariables?.newJurisdiction) {
                throw new Error('Missing required template variables for home jurisdiction change notification template.');
            }
            await this.emailService.sendHomeJurisdictionChangeStateNotificationEmail(
                event.compact,
                event.jurisdiction,
                event.templateVariables.providerFirstName,
                event.templateVariables.providerLastName,
                event.templateVariables.providerId,
                event.templateVariables.previousJurisdiction,
                event.templateVariables.newJurisdiction
            );
            break;
        case 'staffUserInactivityNotification':
            if (!event.templateVariables?.staffUserFirstName
                || !event.templateVariables?.staffUserLastName
                || !event.templateVariables?.staffUserEmail
                || !event.templateVariables?.deactivationDate
                || !event.templateVariables?.inactivityPeriodDays) {
                throw new Error('Missing required template variables for staffUserInactivityNotification template.');
            }
            await this.emailService.sendStaffUserInactivityNotificationEmail(
                event.compact,
                event.specificEmails || [],
                event.templateVariables.staffUserFirstName,
                event.templateVariables.staffUserLastName,
                event.templateVariables.staffUserEmail,
                event.templateVariables.deactivationDate,
                event.templateVariables.inactivityPeriodDays
            );
            break;
        default:
            logger.info('Unsupported email template provided', { template: event.template });
            throw new Error(`Unsupported email template: ${event.template}`);
        }

        logger.info('Completing handler');
        return {
            message: 'Email message sent'
        };
    }
}
