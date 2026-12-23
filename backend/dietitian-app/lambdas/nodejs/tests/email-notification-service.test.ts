import { mockClient } from 'aws-sdk-client-mock';
import 'aws-sdk-client-mock-jest';
import { DynamoDBClient, GetItemCommand } from '@aws-sdk/client-dynamodb';
import { SESv2Client, SendEmailCommand } from '@aws-sdk/client-sesv2';
import { S3Client, GetObjectCommand } from '@aws-sdk/client-s3';
import { Readable } from 'stream';
import { sdkStreamMixin } from '@smithy/util-stream';
import { Lambda } from '../email-notification-service/lambda';
import { EmailNotificationEvent } from '../lib/models/email-notification-service-event';
import { describe, it, beforeAll, beforeEach, jest } from '@jest/globals';

const SAMPLE_EVENT: EmailNotificationEvent = {
    template: 'transactionBatchSettlementFailure',
    recipientType: 'COMPACT_OPERATIONS_TEAM',
    compact: 'diet',
    templateVariables: {}
};

const SAMPLE_COMPACT_CONFIGURATION = {
    'pk': { S: 'diet#CONFIGURATION' },
    'sk': { S: 'diet#CONFIGURATION' },
    'compactAdverseActionsNotificationEmails': { L: [{ S: 'adverse@example.com' }]},
    'compactCommissionFee': {
        M: {
            'feeAmount': { N: '3.5' },
            'feeType': { S: 'FLAT_RATE' }
        }
    },
    'compactAbbr': { S: 'diet' },
    'compactName': { S: 'Dietitian' },
    'compactOperationsTeamEmails': { L: [{ S: 'operations@example.com' }]},
    'compactSummaryReportNotificationEmails': { L: [{ S: 'summary@example.com' }]},
    'dateOfUpdate': { S: '2024-12-10T19:27:28+00:00' },
    'type': { S: 'compact' }
};

const SAMPLE_JURISDICTION_CONFIGURATION = {
    'pk': { S: 'diet#CONFIGURATION' },
    'sk': { S: 'diet#JURISDICTION#oh' },
    'jurisdictionName': { S: 'Ohio' },
    'jurisdictionSummaryReportNotificationEmails': { L: [{ S: 'ohio@example.com' }]},
    'type': { S: 'jurisdiction' }
};

/*
 * Double casting to allow us to pass a mock in for the real thing
 */
const asDynamoDBClient = (mock: ReturnType<typeof mockClient>) =>
    mock as unknown as DynamoDBClient;

const asSESClient = (mock: ReturnType<typeof mockClient>) =>
    mock as unknown as SESv2Client;

const asS3Client = (mock: ReturnType<typeof mockClient>) =>
    mock as unknown as S3Client;

describe('EmailNotificationServiceLambda', () => {
    let lambda: Lambda;
    let mockDynamoDBClient: ReturnType<typeof mockClient>;
    let mockSESClient: ReturnType<typeof mockClient>;
    let mockS3Client: ReturnType<typeof mockClient>;

    beforeAll(async () => {
        process.env.DEBUG = 'true';
        process.env.COMPACT_CONFIGURATION_TABLE_NAME = 'compact-table';
        process.env.AWS_REGION = 'us-east-1';
    });

    beforeEach(() => {
        jest.clearAllMocks();
        mockDynamoDBClient = mockClient(DynamoDBClient);
        mockSESClient = mockClient(SESv2Client);
        mockS3Client = mockClient(S3Client);

        // Reset environment variables
        process.env.FROM_ADDRESS = 'noreply@example.org';
        process.env.UI_BASE_PATH_URL = 'https://app.test.compactconnect.org';
        process.env.TRANSACTION_REPORTS_BUCKET_NAME = 'test-transaction-reports-bucket';

        // Set up default successful responses
        mockDynamoDBClient.on(GetItemCommand).callsFake((input) => {
            const key = input.Key;

            if (key.sk.S === 'diet#CONFIGURATION') {
                return Promise.resolve({
                    Item: SAMPLE_COMPACT_CONFIGURATION
                });
            } else if (key.sk.S === 'diet#JURISDICTION#oh') {
                return Promise.resolve({
                    Item: SAMPLE_JURISDICTION_CONFIGURATION
                });
            }
            return Promise.resolve({});
        });

        mockSESClient.on(SendEmailCommand).resolves({
            MessageId: 'message-id-123'
        });

        // Note: SESv2 with nodemailer 7.0.7 uses SendEmailCommand for all email sending

        // Create a mock stream that implements the required AWS SDK interfaces
        const mockStream = sdkStreamMixin(
            new Readable({
                read() {
                    this.push(Buffer.from('test data'));
                    this.push(null);
                }
            })
        );

        // Mock S3 response
        mockS3Client.on(GetObjectCommand).resolves({
            Body: mockStream
        });

        lambda = new Lambda({
            dynamoDBClient: asDynamoDBClient(mockDynamoDBClient),
            sesClient: asSESClient(mockSESClient),
            s3Client: asS3Client(mockS3Client)
        });
    });

    it('should return early when FROM_ADDRESS is NONE', async () => {
        process.env.FROM_ADDRESS = 'NONE';

        const response = await lambda.handler(SAMPLE_EVENT, {} as any);

        expect(response).toEqual({
            message: 'No from address configured for environment, unable to send email'
        });

        // Verify no calls were made to DynamoDB or SES
        expect(mockDynamoDBClient).not.toHaveReceivedAnyCommand();
        expect(mockSESClient).not.toHaveReceivedAnyCommand();
    });

    it('should successfully send transaction batch settlement failure email', async () => {
        const response = await lambda.handler(SAMPLE_EVENT, {} as any);

        expect(response).toEqual({
            message: 'Email message sent'
        });

        // Verify DynamoDB was queried for compact configuration
        expect(mockDynamoDBClient).toHaveReceivedCommandWith(GetItemCommand, {
            TableName: 'compact-table',
            Key: {
                'pk': { S: 'diet#CONFIGURATION' },
                'sk': { S: 'diet#CONFIGURATION' }
            }
        });

        // Verify email was sent with correct parameters
        expect(mockSESClient).toHaveReceivedCommandWith(SendEmailCommand, {
            Destination: {
                ToAddresses: ['operations@example.com']
            },
            Content: {
                Simple: {
                    Body: {
                        Html: {
                            Charset: 'UTF-8',
                            Data: expect.stringContaining('A transaction settlement error was detected')
                        }
                    },
                    Subject: {
                        Charset: 'UTF-8',
                        Data: 'Transactions Failed to Settle for Dietitian Payment Processor'
                    }
                }
            },
            FromEmailAddress: 'CompactConnect <noreply@example.org>'
        });
    });

    it('should include detailed error information for failed transactions', async () => {
        const eventWithFailedTransactions: EmailNotificationEvent = {
            ...SAMPLE_EVENT,
            templateVariables: {
                batchFailureErrorMessage: JSON.stringify({
                    message: 'Settlement errors detected in one or more transactions.',
                    failedTransactionIds: ['tx-123', 'tx-456', 'tx-789']
                })
            }
        };

        const response = await lambda.handler(eventWithFailedTransactions, {} as any);

        expect(response).toEqual({
            message: 'Email message sent'
        });

        // Get the actual HTML content for detailed validation
        const emailCall = mockSESClient.commandCalls(SendEmailCommand)[0];
        const htmlContent = emailCall.args[0].input.Content?.Simple?.Body?.Html?.Data;

        expect(htmlContent).toBeDefined();
        expect(htmlContent).toContain('A transaction settlement error was detected within the payment processing account for the compact.');
        expect(htmlContent).toContain('Please reach out to your payment processing representative if needed to determine the cause.');
        expect(htmlContent).toContain('Detailed Error Information:');
        expect(htmlContent).toContain('Error Message: Settlement errors detected in one or more transactions.');
        expect(htmlContent).toContain('Failed Transaction IDs: tx-123, tx-456, tx-789');
    });

    it('should include detailed error information for unsettled transactions', async () => {
        const eventWithUnsettledTransactions: EmailNotificationEvent = {
            ...SAMPLE_EVENT,
            templateVariables: {
                batchFailureErrorMessage: JSON.stringify({
                    message: 'One or more transactions have not settled in over 48 hours.',
                    unsettledTransactionIds: ['unsettled-tx-001', 'unsettled-tx-002']
                })
            }
        };

        const response = await lambda.handler(eventWithUnsettledTransactions, {} as any);

        expect(response).toEqual({
            message: 'Email message sent'
        });

        // Get the actual HTML content for detailed validation
        const emailCall = mockSESClient.commandCalls(SendEmailCommand)[0];
        const htmlContent = emailCall.args[0].input.Content?.Simple?.Body?.Html?.Data;

        expect(htmlContent).toBeDefined();
        expect(htmlContent).toContain('A transaction settlement error was detected within the payment processing account for the compact.');
        expect(htmlContent).toContain('Please reach out to your payment processing representative if needed to determine the cause.');
        expect(htmlContent).toContain('Detailed Error Information:');
        expect(htmlContent).toContain('Error Message: One or more transactions have not settled in over 48 hours.');
        expect(htmlContent).toContain('Unsettled Transaction IDs (older than 48 hours): unsettled-tx-001, unsettled-tx-002');
    });

    it('should throw error for unsupported template', async () => {
        const event: EmailNotificationEvent = {
            ...SAMPLE_EVENT,
            template: 'unsupportedTemplate'
        };

        await expect(lambda.handler(event, {} as any))
            .rejects
            .toThrow('Unsupported email template: unsupportedTemplate');

        // Verify no AWS calls were made
        expect(mockDynamoDBClient).not.toHaveReceivedAnyCommand();
        expect(mockSESClient).not.toHaveReceivedAnyCommand();
    });

    describe('Compact Transaction Report', () => {
        const SAMPLE_COMPACT_TRANSACTION_REPORT_EVENT: EmailNotificationEvent = {
            template: 'CompactTransactionReporting',
            recipientType: 'COMPACT_SUMMARY_REPORT',
            compact: 'diet',
            templateVariables: {
                reportS3Path: 'compact/diet/reports/test-report.zip',
                reportingCycle: 'weekly',
                startDate: '2024-03-01',
                endDate: '2024-03-07'
            }
        };

        it('should successfully send compact transaction report email', async () => {
            const response = await lambda.handler(SAMPLE_COMPACT_TRANSACTION_REPORT_EVENT, {} as any);

            expect(response).toEqual({
                message: 'Email message sent'
            });

            // Verify DynamoDB was queried for compact configuration
            expect(mockDynamoDBClient).toHaveReceivedCommandWith(GetItemCommand, {
                TableName: 'compact-table',
                Key: {
                    'pk': { S: 'diet#CONFIGURATION' },
                    'sk': { S: 'diet#CONFIGURATION' }
                }
            });

            // Verify S3 was queried for the report
            expect(mockS3Client).toHaveReceivedCommandWith(GetObjectCommand, {
                Bucket: 'test-transaction-reports-bucket',
                Key: 'compact/diet/reports/test-report.zip'
            });

            // Verify email was sent with correct parameters
            expect(mockSESClient).toHaveReceivedCommandWith(SendEmailCommand, {
                Content: {
                    Raw: {
                        Data: expect.any(Uint8Array)
                    }
                }
            });

            // Get the raw email data and verify it contains the attachments
            const rawEmailData = mockSESClient.commandCalls(SendEmailCommand)[0].args[0].input.Content?.Raw?.Data;

            expect(rawEmailData).toBeDefined();
            const rawEmailString = Buffer.from(rawEmailData || new Uint8Array()).toString();

            expect(rawEmailString).toContain('Content-Type: application/zip;');
            expect(rawEmailString).toContain('name=settled-transaction-report-2024-03-01--2024-03-07.zip');
            expect(rawEmailString).toContain('Content-Disposition: attachment;');
            expect(rawEmailString).toContain('filename=settled-transaction-report-2024-03-01--2024-03-07.zip');
            expect(rawEmailString).toContain('Weekly Report for Dietitian');
            expect(rawEmailString).toContain('Please find');
            expect(rawEmailString).toContain('transaction reports for the compact');
            expect(rawEmailString).toContain('2024-03-01');
            expect(rawEmailString).toContain('2024-03-07');
            expect(rawEmailString).toContain('To: summary@example.com');
        });

        it('should throw error when no recipients found', async () => {
            // Mock empty recipients list
            mockDynamoDBClient.on(GetItemCommand).resolves({
                Item: {
                    ...SAMPLE_COMPACT_CONFIGURATION,
                    compactSummaryReportNotificationEmails: { L: []}
                }
            });

            await expect(lambda.handler(SAMPLE_COMPACT_TRANSACTION_REPORT_EVENT, {} as any))
                .rejects
                .toThrow('No recipients found for compact diet with recipient type COMPACT_SUMMARY_REPORT');
        });

        it('should throw error when required template variables are missing', async () => {
            const eventWithMissingVariables: EmailNotificationEvent = {
                ...SAMPLE_COMPACT_TRANSACTION_REPORT_EVENT,
                templateVariables: {}
            };

            await expect(lambda.handler(eventWithMissingVariables, {} as any))
                .rejects
                .toThrow('Missing required template variables for CompactTransactionReporting template');
        });

        it('should throw error when S3 fails to return compact report', async () => {
            mockS3Client.on(GetObjectCommand).resolves({
                Body: undefined
            });

            await expect(lambda.handler(SAMPLE_COMPACT_TRANSACTION_REPORT_EVENT, {} as any))
                .rejects
                .toThrow('Failed to retrieve report from S3: compact/diet/reports/test-report.zip');
        });
    });

    describe('Jurisdiction Transaction Report', () => {
        const SAMPLE_JURISDICTION_TRANSACTION_REPORT_EVENT: EmailNotificationEvent = {
            template: 'JurisdictionTransactionReporting',
            recipientType: 'JURISDICTION_SUMMARY_REPORT',
            compact: 'diet',
            jurisdiction: 'oh',
            templateVariables: {
                reportS3Path: 'compact/diet/reports/jurisdiction-transactions/jurisdiction/oh/reporting-cycle/weekly/2024/03/07/transaction-report.zip',
                reportingCycle: 'weekly',
                startDate: '2024-03-01',
                endDate: '2024-03-07'
            }
        };

        it('should successfully send jurisdiction transaction report email', async () => {
            const response = await lambda.handler(SAMPLE_JURISDICTION_TRANSACTION_REPORT_EVENT, {} as any);

            expect(response).toEqual({
                message: 'Email message sent'
            });

            // Verify DynamoDB was queried for jurisdiction configuration
            expect(mockDynamoDBClient).toHaveReceivedCommandWith(GetItemCommand, {
                TableName: 'compact-table',
                Key: {
                    'pk': { S: 'diet#CONFIGURATION' },
                    'sk': { S: 'diet#JURISDICTION#oh' }
                }
            });

            // Verify S3 was queried for the report
            expect(mockS3Client).toHaveReceivedCommandWith(GetObjectCommand, {
                Bucket: 'test-transaction-reports-bucket',
                Key: 'compact/diet/reports/jurisdiction-transactions/jurisdiction/oh/reporting-cycle/weekly/2024/03/07/transaction-report.zip'
            });

            // Verify email was sent with correct parameters
            expect(mockSESClient).toHaveReceivedCommandWith(SendEmailCommand, {
                Content: {
                    Raw: {
                        Data: expect.any(Uint8Array)
                    }
                }
            });

            // Get the raw email data and verify it contains the attachments
            const rawEmailData = mockSESClient.commandCalls(SendEmailCommand)[0].args[0].input.Content?.Raw?.Data;

            expect(rawEmailData).toBeDefined();
            const rawEmailString = Buffer.from(rawEmailData || new Uint8Array()).toString();

            expect(rawEmailString).toContain('Content-Type: application/zip;');
            expect(rawEmailString).toContain('name=oh-settled-transaction-report-2024-03-01--2024-03-07.zip');
            expect(rawEmailString).toContain('Content-Disposition: attachment;');
            expect(rawEmailString).toContain('filename=oh-settled-transaction-report-2024-03-01--2024-03-07.zip');
            expect(rawEmailString).toContain('Ohio Weekly Report for Dietitian');
            expect(rawEmailString).toContain('Please find attached the');
            expect(rawEmailString).toContain('transaction report for your jurisdiction');
            expect(rawEmailString).toContain('2024-03-01');
            expect(rawEmailString).toContain('2024-03-07');
            expect(rawEmailString).toContain('To: ohio@example.com');
        });

        it('should throw error when no recipients found', async () => {
            // Mock empty recipients list
            mockDynamoDBClient.on(GetItemCommand).resolves({
                Item: {
                    ...SAMPLE_JURISDICTION_CONFIGURATION,
                    jurisdictionSummaryReportNotificationEmails: { L: []}
                }
            });

            await expect(lambda.handler(SAMPLE_JURISDICTION_TRANSACTION_REPORT_EVENT, {} as any))
                .rejects
                .toThrow('No recipients found for jurisdiction oh in compact diet');
        });

        it('should throw error when required template variables are missing', async () => {
            const eventWithMissingVariables: EmailNotificationEvent = {
                ...SAMPLE_JURISDICTION_TRANSACTION_REPORT_EVENT,
                templateVariables: {}
            };

            await expect(lambda.handler(eventWithMissingVariables, {} as any))
                .rejects
                .toThrow('Missing required template variables for JurisdictionTransactionReporting template');
        });

        it('should throw error when jurisdiction is missing', async () => {
            const eventWithMissingJurisdiction: EmailNotificationEvent = {
                ...SAMPLE_JURISDICTION_TRANSACTION_REPORT_EVENT,
                jurisdiction: undefined
            };

            await expect(lambda.handler(eventWithMissingJurisdiction, {} as any))
                .rejects
                .toThrow('Missing required jurisdiction field for JurisdictionTransactionReporting template');
        });

        it('should throw error when S3 fails to return jurisdiction report', async () => {
            mockS3Client.on(GetObjectCommand).resolves({
                Body: undefined
            });

            await expect(lambda.handler(SAMPLE_JURISDICTION_TRANSACTION_REPORT_EVENT, {} as any))
                .rejects
                .toThrow('Failed to retrieve report from S3: compact/diet/reports/jurisdiction-transactions/jurisdiction/oh/reporting-cycle/weekly/2024/03/07/transaction-report.zip');
        });
    });

    describe('Privilege Deactivation Jurisdiction Notification', () => {
        const SAMPLE_PRIVILEGE_DEACTIVATION_JURISDICTION_NOTIFICATION_EVENT: EmailNotificationEvent = {
            template: 'privilegeDeactivationJurisdictionNotification',
            recipientType: 'JURISDICTION_SUMMARY_REPORT',
            compact: 'diet',
            jurisdiction: 'oh',
            templateVariables: {
                privilegeId: '123',
                providerFirstName: 'John',
                providerLastName: 'Doe'
            }
        };

        it('should successfully send privilege deactivation jurisdiction notification email', async () => {
            const response = await lambda.handler(
                SAMPLE_PRIVILEGE_DEACTIVATION_JURISDICTION_NOTIFICATION_EVENT, {} as any);

            expect(response).toEqual({
                message: 'Email message sent'
            });

            // Verify DynamoDB was queried for jurisdiction configuration
            expect(mockDynamoDBClient).toHaveReceivedCommandWith(GetItemCommand, {
                TableName: 'compact-table',
                Key: {
                    'pk': { S: 'diet#CONFIGURATION' },
                    'sk': { S: 'diet#JURISDICTION#oh' }
                }
            });

            // Verify email was sent with correct parameters
            expect(mockSESClient).toHaveReceivedCommandWith(SendEmailCommand, {
                Destination: {
                    ToAddresses: ['ohio@example.com']
                },
                Content: {
                    Simple: {
                        Body: {
                            Html: {
                                Charset: 'UTF-8',
                                Data: expect.stringContaining('<!DOCTYPE html>')
                            }
                        },
                        Subject: {
                            Charset: 'UTF-8',
                            Data: 'A Privilege was Deactivated in the Dietitian Compact'
                        }
                    }
                },
                FromEmailAddress: 'CompactConnect <noreply@example.org>'
            }
            );
        });
    });

    describe('Privilege Deactivation Provider Notification', () => {
        const SAMPLE_PRIVILEGE_DEACTIVATION_PROVIDER_NOTIFICATION_EVENT: EmailNotificationEvent = {
            template: 'privilegeDeactivationProviderNotification',
            recipientType: 'SPECIFIC',
            compact: 'diet',
            specificEmails: ['specific@example.com'],
            templateVariables: {
                privilegeId: '123',
            }
        };

        it('should successfully send privilege deactivation provider notification email', async () => {
            const response = await lambda.handler(SAMPLE_PRIVILEGE_DEACTIVATION_PROVIDER_NOTIFICATION_EVENT, {} as any);

            expect(response).toEqual({
                message: 'Email message sent'
            });

            // Verify email was sent with correct parameters
            expect(mockSESClient).toHaveReceivedCommandWith(SendEmailCommand, {
                Destination: {
                    ToAddresses: ['specific@example.com']
                },
                Content: {
                    Simple: {
                        Body: {
                            Html: {
                                Charset: 'UTF-8',
                                Data: expect.stringContaining('<!DOCTYPE html>')
                            }
                        },
                        Subject: {
                            Charset: 'UTF-8',
                            Data: 'Your Privilege 123 is Deactivated'
                        }
                    }
                },
                FromEmailAddress: 'CompactConnect <noreply@example.org>'

            });
        });

        it('should throw error when no recipients specified for provider privilege deactivation notification email', async () => {
            const eventWithMissingRecipients: EmailNotificationEvent = {
                ...SAMPLE_PRIVILEGE_DEACTIVATION_PROVIDER_NOTIFICATION_EVENT,
                recipientType: 'SPECIFIC',
                specificEmails: []
            };

            await expect(lambda.handler(eventWithMissingRecipients, {} as any))
                .rejects
                .toThrow('No recipients specified for provider privilege deactivation notification email');
        });
    });
    describe('Privilege Purchase Provider Notification', () => {
        const SAMPLE_PRIVILEGE_PURCHASE_PROVIDER_NOTIFICATION_EVENT: EmailNotificationEvent = {
            template: 'privilegePurchaseProviderNotification',
            recipientType: 'SPECIFIC',
            compact: 'diet',
            specificEmails: ['provider@example.com'],
            templateVariables: {
                transactionDate: '12/12/2004',
                privileges: [
                    {
                        privilegeId: 'DIET-OH-019',
                        jurisdiction: 'OH',
                        licenseTypeAbbrev: 'diet'
                    }
                ],
                totalCost: '45.0',
                costLineItems: [
                    {
                        name: 'OH diet fee', quantity: '2', unitPrice: '45'
                    },
                    {
                        name: 'cc fees', quantity: '1', unitPrice: '3.5'
                    }
                ]
            }
        };

        it('should successfully send privilege purchase provider notification email', async () => {
            const response = await lambda.handler(SAMPLE_PRIVILEGE_PURCHASE_PROVIDER_NOTIFICATION_EVENT, {} as any);

            expect(response).toEqual({
                message: 'Email message sent'
            });

            // Verify email was sent with correct parameters
            expect(mockSESClient).toHaveReceivedCommandWith(SendEmailCommand, {
                Destination: {
                    ToAddresses: ['provider@example.com']
                },
                Content: {
                    Simple: {
                        Body: {
                            Html: {
                                Charset: 'UTF-8',
                                Data: expect.stringContaining('<!DOCTYPE html>')
                            }
                        },
                        Subject: {
                            Charset: 'UTF-8',
                            Data: 'CompactConnect Privilege Purchase Confirmation'
                        }
                    }
                },
                FromEmailAddress: 'CompactConnect <noreply@example.org>'
            });
        });

        it('should throw error when no recipients found', async () => {
            // Mock empty recipients list
            SAMPLE_PRIVILEGE_PURCHASE_PROVIDER_NOTIFICATION_EVENT.specificEmails = [];

            await expect(lambda.handler(SAMPLE_PRIVILEGE_PURCHASE_PROVIDER_NOTIFICATION_EVENT, {} as any))
                .rejects
                .toThrow('No recipients found');
        });
    });

    describe('Privilege Expiration Reminder', () => {
        const SAMPLE_PRIVILEGE_EXPIRATION_REMINDER_EVENT: EmailNotificationEvent = {
            template: 'privilegeExpirationReminder',
            recipientType: 'SPECIFIC',
            compact: 'diet',
            specificEmails: ['provider@example.com'],
            templateVariables: {
                providerFirstName: 'Mary',
                expirationDate: '2026-02-16',
                privileges: [
                    {
                        jurisdiction: 'Ohio',
                        licenseType: 'dietitian',
                        privilegeId: 'DIET-OH-001',
                        dateOfExpiration: '2026-02-16',
                    },
                    {
                        jurisdiction: 'Kentucky',
                        licenseType: 'dietitian',
                        privilegeId: 'DIET-KY-002',
                        dateOfExpiration: '2026-03-01',
                    },
                ],
            },
        };

        it('should successfully send privilege expiration reminder email with new payload', async () => {
            const response = await lambda.handler(SAMPLE_PRIVILEGE_EXPIRATION_REMINDER_EVENT, {} as any);

            expect(response).toEqual({
                message: 'Email message sent'
            });

            expect(mockSESClient).toHaveReceivedCommandTimes(SendEmailCommand, 1);
            const sendCall = mockSESClient.commandCalls(SendEmailCommand)[0];
            const input = sendCall.args[0].input;

            expect(input.Destination?.ToAddresses).toEqual(['provider@example.com']);
            expect(input.Content?.Simple?.Subject?.Data).toBe('Your CompactConnect Privileges Expire on February 16, 2026');
            const htmlData = input.Content?.Simple?.Body?.Html?.Data ?? '';

            expect(htmlData).toContain('Hi Mary,');
            expect(htmlData).toContain('Your compact privilege(s) to practice expires on');
            expect(htmlData).toContain('02/16/2026');
            expect(htmlData).toContain('Ohio, dietitian');
            expect(htmlData).toContain('#DIET-OH-001');
            expect(htmlData).toContain('Kentucky, dietitian');
            expect(htmlData).toContain('#DIET-KY-002');
            expect(htmlData).toContain('03/01/2026');
            // Verify two-column table headers are present
            expect(htmlData).toContain('Privilege');
            expect(htmlData).toContain('Expires');
        });

        it('should throw error when no recipients found', async () => {
            const eventWithNoRecipients: EmailNotificationEvent = {
                ...SAMPLE_PRIVILEGE_EXPIRATION_REMINDER_EVENT,
                specificEmails: []
            };

            await expect(lambda.handler(eventWithNoRecipients, {} as any))
                .rejects
                .toThrow('No recipients found for privilege expiration reminder email');
        });

        it('should throw error when required template variables missing', async () => {
            const eventMissingVars: EmailNotificationEvent = {
                ...SAMPLE_PRIVILEGE_EXPIRATION_REMINDER_EVENT,
                templateVariables: {}
            };

            await expect(lambda.handler(eventMissingVars, {} as any))
                .rejects
                .toThrow('Missing required template variables for privilegeExpirationReminder template');
        });

        it('should throw error when privileges array is empty', async () => {
            const eventEmptyPrivileges: EmailNotificationEvent = {
                ...SAMPLE_PRIVILEGE_EXPIRATION_REMINDER_EVENT,
                templateVariables: {
                    ...SAMPLE_PRIVILEGE_EXPIRATION_REMINDER_EVENT.templateVariables,
                    privileges: []
                }
            };

            await expect(lambda.handler(eventEmptyPrivileges, {} as any))
                .rejects
                .toThrow('privilegeExpirationReminder template requires a non-empty privileges array');
        });

        it('should throw error when privilege row missing required fields', async () => {
            const eventInvalidPrivilege: EmailNotificationEvent = {
                ...SAMPLE_PRIVILEGE_EXPIRATION_REMINDER_EVENT,
                templateVariables: {
                    ...SAMPLE_PRIVILEGE_EXPIRATION_REMINDER_EVENT.templateVariables,
                    privileges: [
                        {
                            jurisdiction: 'Ohio',
                            licenseType: 'dietitian',
                            privilegeId: 'DIET-OH-001',
                            dateOfExpiration: '2026-02-16',
                        },
                        {
                            jurisdiction: 'Kentucky',
                            privilegeId: 'DIET-KY-002',
                            dateOfExpiration: '2026-03-01',
                            // missing licenseType
                        },
                    ],
                }
            };

            await expect(lambda.handler(eventInvalidPrivilege, {} as any))
                .rejects
                .toThrow(/Invalid privilege at index 1/);
        });
    });

    describe('Multiple Registration Attempt Notification', () => {
        const SAMPLE_MULTIPLE_REGISTRATION_ATTEMPT_NOTIFICATION_EVENT: EmailNotificationEvent = {
            template: 'multipleRegistrationAttemptNotification',
            recipientType: 'SPECIFIC',
            compact: 'diet',
            specificEmails: ['user@example.com'],
            templateVariables: {}
        };

        it('should successfully send multiple registration attempt notification email', async () => {
            const response = await lambda.handler(SAMPLE_MULTIPLE_REGISTRATION_ATTEMPT_NOTIFICATION_EVENT, {} as any);

            expect(response).toEqual({
                message: 'Email message sent'
            });

            // Verify email was sent with correct parameters
            expect(mockSESClient).toHaveReceivedCommandWith(SendEmailCommand, {
                Destination: {
                    ToAddresses: ['user@example.com']
                },
                Content: {
                    Simple: {
                        Body: {
                            Html: {
                                Charset: 'UTF-8',
                                Data: expect.stringContaining('<!DOCTYPE html>')
                            }
                        },
                        Subject: {
                            Charset: 'UTF-8',
                            Data: 'Registration Attempt Notification - CompactConnect'
                        }
                    }
                },
                FromEmailAddress: 'CompactConnect <noreply@example.org>'
            });
        });

        it('should throw error when no recipients found', async () => {
            const eventWithNoRecipients: EmailNotificationEvent = {
                ...SAMPLE_MULTIPLE_REGISTRATION_ATTEMPT_NOTIFICATION_EVENT,
                specificEmails: []
            };

            await expect(lambda.handler(eventWithNoRecipients, {} as any))
                .rejects
                .toThrow('No recipients found for multiple registration attempt notification email');
        });
    });

    describe('SSN Correction Reregistration Notification', () => {
        const SAMPLE_SSN_CORRECTION_REREGISTRATION_NOTIFICATION_EVENT: EmailNotificationEvent = {
            template: 'ssnCorrectionReregistrationNotification',
            recipientType: 'SPECIFIC',
            compact: 'diet',
            specificEmails: ['user@example.com'],
            templateVariables: {}
        };

        it('should successfully send ssn correction reregistration notification email', async () => {
            const response = await lambda.handler(SAMPLE_SSN_CORRECTION_REREGISTRATION_NOTIFICATION_EVENT, {} as any);

            expect(response).toEqual({
                message: 'Email message sent'
            });

            // Verify email was sent with correct parameters
            expect(mockSESClient).toHaveReceivedCommandWith(SendEmailCommand, {
                Destination: {
                    ToAddresses: ['user@example.com']
                },
                Content: {
                    Simple: {
                        Body: {
                            Html: {
                                Charset: 'UTF-8',
                                Data: expect.stringContaining('<!DOCTYPE html>')
                            }
                        },
                        Subject: {
                            Charset: 'UTF-8',
                            Data: 'Action Required: Registration Update - CompactConnect'
                        }
                    }
                },
                FromEmailAddress: 'CompactConnect <noreply@example.org>'
            });
        });

        it('should throw error when no recipients found', async () => {
            const eventWithNoRecipients: EmailNotificationEvent = {
                ...SAMPLE_SSN_CORRECTION_REREGISTRATION_NOTIFICATION_EVENT,
                specificEmails: []
            };

            await expect(lambda.handler(eventWithNoRecipients, {} as any))
                .rejects
                .toThrow('No recipients found for ssn correction reregistration notification email');
        });
    });

    describe('License Encumbrance Provider Notification', () => {
        const SAMPLE_LICENSE_ENCUMBRANCE_PROVIDER_NOTIFICATION_EVENT: EmailNotificationEvent = {
            template: 'licenseEncumbranceProviderNotification',
            recipientType: 'SPECIFIC',
            compact: 'diet',
            specificEmails: ['provider@example.com'],
            templateVariables: {
                providerFirstName: 'John',
                providerLastName: 'Doe',
                encumberedJurisdiction: 'OH',
                licenseType: 'Audiologist',
                effectiveStartDate: 'January 15, 2024'
            }
        };

        it('should successfully send license encumbrance provider notification email', async () => {
            const response = await lambda.handler(SAMPLE_LICENSE_ENCUMBRANCE_PROVIDER_NOTIFICATION_EVENT, {} as any);

            expect(response).toEqual({
                message: 'Email message sent'
            });

            expect(mockSESClient).toHaveReceivedCommandWith(SendEmailCommand, {
                Destination: {
                    ToAddresses: ['provider@example.com']
                },
                Content: {
                    Simple: {
                        Body: {
                            Html: {
                                Charset: 'UTF-8',
                                Data: expect.stringContaining('Your Audiologist license in Ohio is encumbered')
                            }
                        },
                        Subject: {
                            Charset: 'UTF-8',
                            Data: 'Your Audiologist license in Ohio is encumbered'
                        }
                    }
                },
                FromEmailAddress: 'CompactConnect <noreply@example.org>'
            });
        });

        it('should throw error when required template variables are missing', async () => {
            const eventWithMissingVariables: EmailNotificationEvent = {
                ...SAMPLE_LICENSE_ENCUMBRANCE_PROVIDER_NOTIFICATION_EVENT,
                templateVariables: {}
            };

            await expect(lambda.handler(eventWithMissingVariables, {} as any))
                .rejects
                .toThrow('Missing required template variables for licenseEncumbranceProviderNotification template.');
        });
    });

    describe('License Encumbrance State Notification', () => {
        const SAMPLE_LICENSE_ENCUMBRANCE_STATE_NOTIFICATION_EVENT: EmailNotificationEvent = {
            template: 'licenseEncumbranceStateNotification',
            recipientType: 'JURISDICTION_ADVERSE_ACTIONS',
            compact: 'diet',
            jurisdiction: 'ca',
            templateVariables: {
                providerFirstName: 'John',
                providerLastName: 'Doe',
                providerId: 'provider-123',
                encumberedJurisdiction: 'OH',
                licenseType: 'Audiologist',
                effectiveStartDate: 'January 15, 2024'
            }
        };

        it('should successfully send license encumbrance state notification email', async () => {
            const mockJurisdictionConfig = {
                'pk': { S: 'diet#CONFIGURATION' },
                'sk': { S: 'diet#JURISDICTION#ca' },
                'jurisdictionName': { S: 'California' },
                'jurisdictionAdverseActionsNotificationEmails': { L: [{ S: 'ca-adverse@example.com' }]},
                'type': { S: 'jurisdiction' }
            };

            mockDynamoDBClient.on(GetItemCommand).callsFake((input) => {
                if (input.Key.sk.S === 'diet#JURISDICTION#ca') {
                    return Promise.resolve({ Item: mockJurisdictionConfig });
                }
                return Promise.resolve({ Item: SAMPLE_COMPACT_CONFIGURATION });
            });

            const response = await lambda.handler(SAMPLE_LICENSE_ENCUMBRANCE_STATE_NOTIFICATION_EVENT, {} as any);

            expect(response).toEqual({
                message: 'Email message sent'
            });

            expect(mockSESClient).toHaveReceivedCommandWith(SendEmailCommand, {
                Destination: {
                    ToAddresses: ['ca-adverse@example.com']
                },
                Content: {
                    Simple: {
                        Body: {
                            Html: {
                                Charset: 'UTF-8',
                                Data: expect.stringContaining('License Encumbrance Notification - John Doe')
                            }
                        },
                        Subject: {
                            Charset: 'UTF-8',
                            Data: 'License Encumbrance Notification - John Doe'
                        }
                    }
                },
                FromEmailAddress: 'CompactConnect <noreply@example.org>'
            });
        });

        it('should include provider detail link with correct environment URL', async () => {
            const mockJurisdictionConfig = {
                'pk': { S: 'diet#CONFIGURATION' },
                'sk': { S: 'diet#JURISDICTION#ca' },
                'jurisdictionAdverseActionsNotificationEmails': { L: [{ S: 'ca-adverse@example.com' }]},
                'type': { S: 'jurisdiction' }
            };

            mockDynamoDBClient.on(GetItemCommand).callsFake((input) => {
                if (input.Key.sk.S === 'diet#JURISDICTION#ca') {
                    return Promise.resolve({ Item: mockJurisdictionConfig });
                }
                return Promise.resolve({ Item: SAMPLE_COMPACT_CONFIGURATION });
            });

            await lambda.handler(SAMPLE_LICENSE_ENCUMBRANCE_STATE_NOTIFICATION_EVENT, {} as any);

            const emailData = mockSESClient.commandCalls(
                SendEmailCommand)[0].args[0].input.Content?.Simple?.Body?.Html?.Data;

            expect(emailData).toContain('Provider Details: <a href="https://app.test.compactconnect.org/diet/Licensing/provider-123" target="_blank">https://app.test.compactconnect.org/diet/Licensing/provider-123</a>');
        });

        it('should throw error when required template variables are missing', async () => {
            const eventWithMissingVariables: EmailNotificationEvent = {
                ...SAMPLE_LICENSE_ENCUMBRANCE_STATE_NOTIFICATION_EVENT,
                templateVariables: {}
            };

            await expect(lambda.handler(eventWithMissingVariables, {} as any))
                .rejects
                .toThrow('Missing required template variables for licenseEncumbranceStateNotification template.');
        });

        it('should throw error when jurisdiction is missing', async () => {
            const eventWithMissingJurisdiction: EmailNotificationEvent = {
                ...SAMPLE_LICENSE_ENCUMBRANCE_STATE_NOTIFICATION_EVENT,
                jurisdiction: undefined
            };

            await expect(lambda.handler(eventWithMissingJurisdiction, {} as any))
                .rejects
                .toThrow('Missing required jurisdiction field for licenseEncumbranceStateNotification template.');
        });
    });

    describe('License Encumbrance Lifting Provider Notification', () => {
        const SAMPLE_LICENSE_ENCUMBRANCE_LIFTING_PROVIDER_NOTIFICATION_EVENT: EmailNotificationEvent = {
            template: 'licenseEncumbranceLiftingProviderNotification',
            recipientType: 'SPECIFIC',
            compact: 'diet',
            specificEmails: ['provider@example.com'],
            templateVariables: {
                providerFirstName: 'John',
                providerLastName: 'Doe',
                liftedJurisdiction: 'OH',
                licenseType: 'Audiologist',
                effectiveLiftDate: 'February 15, 2024'
            }
        };

        it('should successfully send license encumbrance lifting provider notification email', async () => {
            const response = await lambda.handler(
                SAMPLE_LICENSE_ENCUMBRANCE_LIFTING_PROVIDER_NOTIFICATION_EVENT, {} as any
            );

            expect(response).toEqual({
                message: 'Email message sent'
            });

            expect(mockSESClient).toHaveReceivedCommandWith(SendEmailCommand, {
                Destination: {
                    ToAddresses: ['provider@example.com']
                },
                Content: {
                    Simple: {
                        Body: {
                            Html: {
                                Charset: 'UTF-8',
                                Data: expect.stringContaining('Your Audiologist license in Ohio is no longer encumbered')
                            }
                        },
                        Subject: {
                            Charset: 'UTF-8',
                            Data: 'Your Audiologist license in Ohio is no longer encumbered'
                        }
                    }
                },
                FromEmailAddress: 'CompactConnect <noreply@example.org>'
            });
        });

        it('should throw error when required template variables are missing', async () => {
            const eventWithMissingVariables: EmailNotificationEvent = {
                ...SAMPLE_LICENSE_ENCUMBRANCE_LIFTING_PROVIDER_NOTIFICATION_EVENT,
                templateVariables: {}
            };

            await expect(lambda.handler(eventWithMissingVariables, {} as any))
                .rejects
                .toThrow('Missing required template variables for licenseEncumbranceLiftingProviderNotification template.');
        });
    });

    describe('License Encumbrance Lifting State Notification', () => {
        const SAMPLE_LICENSE_ENCUMBRANCE_LIFTING_STATE_NOTIFICATION_EVENT: EmailNotificationEvent = {
            template: 'licenseEncumbranceLiftingStateNotification',
            recipientType: 'JURISDICTION_ADVERSE_ACTIONS',
            compact: 'diet',
            jurisdiction: 'ca',
            templateVariables: {
                providerFirstName: 'John',
                providerLastName: 'Doe',
                providerId: 'provider-123',
                liftedJurisdiction: 'OH',
                licenseType: 'Audiologist',
                effectiveLiftDate: 'February 15, 2024'
            }
        };

        it('should successfully send license encumbrance lifting state notification email', async () => {
            const mockJurisdictionConfig = {
                'pk': { S: 'diet#CONFIGURATION' },
                'sk': { S: 'diet#JURISDICTION#ca' },
                'jurisdictionAdverseActionsNotificationEmails': { L: [{ S: 'ca-adverse@example.com' }]},
                'type': { S: 'jurisdiction' }
            };

            mockDynamoDBClient.on(GetItemCommand).callsFake((input) => {
                if (input.Key.sk.S === 'diet#JURISDICTION#ca') {
                    return Promise.resolve({ Item: mockJurisdictionConfig });
                }
                return Promise.resolve({ Item: SAMPLE_COMPACT_CONFIGURATION });
            });

            const response = await lambda.handler(
                SAMPLE_LICENSE_ENCUMBRANCE_LIFTING_STATE_NOTIFICATION_EVENT, {} as any
            );

            expect(response).toEqual({
                message: 'Email message sent'
            });

            expect(mockSESClient).toHaveReceivedCommandWith(SendEmailCommand, {
                Destination: {
                    ToAddresses: ['ca-adverse@example.com']
                },
                Content: {
                    Simple: {
                        Body: {
                            Html: {
                                Charset: 'UTF-8',
                                Data: expect.stringContaining('License Encumbrance Lifted Notification - John Doe')
                            }
                        },
                        Subject: {
                            Charset: 'UTF-8',
                            Data: 'License Encumbrance Lifted Notification - John Doe'
                        }
                    }
                },
                FromEmailAddress: 'CompactConnect <noreply@example.org>'
            });
        });

        it('should throw error when required template variables are missing', async () => {
            const eventWithMissingVariables: EmailNotificationEvent = {
                ...SAMPLE_LICENSE_ENCUMBRANCE_LIFTING_STATE_NOTIFICATION_EVENT,
                templateVariables: {}
            };

            await expect(lambda.handler(eventWithMissingVariables, {} as any))
                .rejects
                .toThrow('Missing required template variables for licenseEncumbranceLiftingStateNotification template.');
        });

        it('should throw error when jurisdiction is missing', async () => {
            const eventWithMissingJurisdiction: EmailNotificationEvent = {
                ...SAMPLE_LICENSE_ENCUMBRANCE_LIFTING_STATE_NOTIFICATION_EVENT,
                jurisdiction: undefined
            };

            await expect(lambda.handler(eventWithMissingJurisdiction, {} as any))
                .rejects
                .toThrow('Missing required jurisdiction field for licenseEncumbranceLiftingStateNotification template.');
        });
    });

    describe('Privilege Encumbrance Provider Notification', () => {
        const SAMPLE_PRIVILEGE_ENCUMBRANCE_PROVIDER_NOTIFICATION_EVENT: EmailNotificationEvent = {
            template: 'privilegeEncumbranceProviderNotification',
            recipientType: 'SPECIFIC',
            compact: 'diet',
            specificEmails: ['provider@example.com'],
            templateVariables: {
                providerFirstName: 'John',
                providerLastName: 'Doe',
                encumberedJurisdiction: 'OH',
                licenseType: 'Audiologist',
                effectiveStartDate: 'January 15, 2024'
            }
        };

        it('should successfully send privilege encumbrance provider notification email', async () => {
            const response = await lambda.handler(SAMPLE_PRIVILEGE_ENCUMBRANCE_PROVIDER_NOTIFICATION_EVENT, {} as any);

            expect(response).toEqual({
                message: 'Email message sent'
            });

            expect(mockSESClient).toHaveReceivedCommandWith(SendEmailCommand, {
                Destination: {
                    ToAddresses: ['provider@example.com']
                },
                Content: {
                    Simple: {
                        Body: {
                            Html: {
                                Charset: 'UTF-8',
                                Data: expect.stringContaining('Your Audiologist privilege in Ohio is encumbered')
                            }
                        },
                        Subject: {
                            Charset: 'UTF-8',
                            Data: 'Your Audiologist privilege in Ohio is encumbered'
                        }
                    }
                },
                FromEmailAddress: 'CompactConnect <noreply@example.org>'
            });
        });

        it('should throw error when required template variables are missing', async () => {
            const eventWithMissingVariables: EmailNotificationEvent = {
                ...SAMPLE_PRIVILEGE_ENCUMBRANCE_PROVIDER_NOTIFICATION_EVENT,
                templateVariables: {}
            };

            await expect(lambda.handler(eventWithMissingVariables, {} as any))
                .rejects
                .toThrow('Missing required template variables for privilegeEncumbranceProviderNotification template.');
        });
    });

    describe('Privilege Encumbrance State Notification', () => {
        const SAMPLE_PRIVILEGE_ENCUMBRANCE_STATE_NOTIFICATION_EVENT: EmailNotificationEvent = {
            template: 'privilegeEncumbranceStateNotification',
            recipientType: 'JURISDICTION_ADVERSE_ACTIONS',
            compact: 'diet',
            jurisdiction: 'ca',
            templateVariables: {
                providerFirstName: 'John',
                providerLastName: 'Doe',
                providerId: 'provider-123',
                encumberedJurisdiction: 'OH',
                licenseType: 'Audiologist',
                effectiveStartDate: 'January 15, 2024'
            }
        };

        it('should successfully send privilege encumbrance state notification email', async () => {
            const mockJurisdictionConfig = {
                'pk': { S: 'diet#CONFIGURATION' },
                'sk': { S: 'diet#JURISDICTION#ca' },
                'jurisdictionAdverseActionsNotificationEmails': { L: [{ S: 'ca-adverse@example.com' }]},
                'type': { S: 'jurisdiction' }
            };

            mockDynamoDBClient.on(GetItemCommand).callsFake((input) => {
                if (input.Key.sk.S === 'diet#JURISDICTION#ca') {
                    return Promise.resolve({ Item: mockJurisdictionConfig });
                }
                return Promise.resolve({ Item: SAMPLE_COMPACT_CONFIGURATION });
            });

            const response = await lambda.handler(SAMPLE_PRIVILEGE_ENCUMBRANCE_STATE_NOTIFICATION_EVENT, {} as any);

            expect(response).toEqual({
                message: 'Email message sent'
            });

            expect(mockSESClient).toHaveReceivedCommandWith(SendEmailCommand, {
                Destination: {
                    ToAddresses: ['ca-adverse@example.com']
                },
                Content: {
                    Simple: {
                        Body: {
                            Html: {
                                Charset: 'UTF-8',
                                Data: expect.stringContaining('Privilege Encumbrance Notification - John Doe')
                            }
                        },
                        Subject: {
                            Charset: 'UTF-8',
                            Data: 'Privilege Encumbrance Notification - John Doe'
                        }
                    }
                },
                FromEmailAddress: 'CompactConnect <noreply@example.org>'
            });
        });

        it('should throw error when required template variables are missing', async () => {
            const eventWithMissingVariables: EmailNotificationEvent = {
                ...SAMPLE_PRIVILEGE_ENCUMBRANCE_STATE_NOTIFICATION_EVENT,
                templateVariables: {}
            };

            await expect(lambda.handler(eventWithMissingVariables, {} as any))
                .rejects
                .toThrow('Missing required template variables for privilegeEncumbranceStateNotification template.');
        });

        it('should throw error when jurisdiction is missing', async () => {
            const eventWithMissingJurisdiction: EmailNotificationEvent = {
                ...SAMPLE_PRIVILEGE_ENCUMBRANCE_STATE_NOTIFICATION_EVENT,
                jurisdiction: undefined
            };

            await expect(lambda.handler(eventWithMissingJurisdiction, {} as any))
                .rejects
                .toThrow('Missing required jurisdiction field for privilegeEncumbranceStateNotification template.');
        });
    });

    describe('Privilege Encumbrance Lifting Provider Notification', () => {
        const SAMPLE_PRIVILEGE_ENCUMBRANCE_LIFTING_PROVIDER_NOTIFICATION_EVENT: EmailNotificationEvent = {
            template: 'privilegeEncumbranceLiftingProviderNotification',
            recipientType: 'SPECIFIC',
            compact: 'diet',
            specificEmails: ['provider@example.com'],
            templateVariables: {
                providerFirstName: 'John',
                providerLastName: 'Doe',
                liftedJurisdiction: 'OH',
                licenseType: 'Audiologist',
                effectiveLiftDate: 'February 15, 2024'
            }
        };

        it('should successfully send privilege encumbrance lifting provider notification email', async () => {
            const response = await lambda.handler(
                SAMPLE_PRIVILEGE_ENCUMBRANCE_LIFTING_PROVIDER_NOTIFICATION_EVENT, {} as any
            );

            expect(response).toEqual({
                message: 'Email message sent'
            });

            expect(mockSESClient).toHaveReceivedCommandWith(SendEmailCommand, {
                Destination: {
                    ToAddresses: ['provider@example.com']
                },
                Content: {
                    Simple: {
                        Body: {
                            Html: {
                                Charset: 'UTF-8',
                                Data: expect.stringContaining('Your Audiologist privilege in Ohio is no longer encumbered')
                            }
                        },
                        Subject: {
                            Charset: 'UTF-8',
                            Data: 'Your Audiologist privilege in Ohio is no longer encumbered'
                        }
                    }
                },
                FromEmailAddress: 'CompactConnect <noreply@example.org>'
            });
        });

        it('should throw error when required template variables are missing', async () => {
            const eventWithMissingVariables: EmailNotificationEvent = {
                ...SAMPLE_PRIVILEGE_ENCUMBRANCE_LIFTING_PROVIDER_NOTIFICATION_EVENT,
                templateVariables: {}
            };

            await expect(lambda.handler(eventWithMissingVariables, {} as any))
                .rejects
                .toThrow('Missing required template variables for privilegeEncumbranceLiftingProviderNotification template.');
        });
    });

    describe('Privilege Encumbrance Lifting State Notification', () => {
        const SAMPLE_PRIVILEGE_ENCUMBRANCE_LIFTING_STATE_NOTIFICATION_EVENT: EmailNotificationEvent = {
            template: 'privilegeEncumbranceLiftingStateNotification',
            recipientType: 'JURISDICTION_ADVERSE_ACTIONS',
            compact: 'diet',
            jurisdiction: 'ca',
            templateVariables: {
                providerFirstName: 'John',
                providerLastName: 'Doe',
                providerId: 'provider-123',
                liftedJurisdiction: 'OH',
                licenseType: 'Audiologist',
                effectiveLiftDate: 'February 15, 2024'
            }
        };

        it('should successfully send privilege encumbrance lifting state notification email', async () => {
            const mockJurisdictionConfig = {
                'pk': { S: 'diet#CONFIGURATION' },
                'sk': { S: 'diet#JURISDICTION#ca' },
                'jurisdictionAdverseActionsNotificationEmails': { L: [{ S: 'ca-adverse@example.com' }]},
                'type': { S: 'jurisdiction' }
            };

            mockDynamoDBClient.on(GetItemCommand).callsFake((input) => {
                if (input.Key.sk.S === 'diet#JURISDICTION#ca') {
                    return Promise.resolve({ Item: mockJurisdictionConfig });
                }
                return Promise.resolve({ Item: SAMPLE_COMPACT_CONFIGURATION });
            });

            const response = await lambda.handler(
                SAMPLE_PRIVILEGE_ENCUMBRANCE_LIFTING_STATE_NOTIFICATION_EVENT, {} as any
            );

            expect(response).toEqual({
                message: 'Email message sent'
            });

            expect(mockSESClient).toHaveReceivedCommandWith(SendEmailCommand, {
                Destination: {
                    ToAddresses: ['ca-adverse@example.com']
                },
                Content: {
                    Simple: {
                        Body: {
                            Html: {
                                Charset: 'UTF-8',
                                Data: expect.stringContaining('Privilege Encumbrance Lifted Notification - John Doe')
                            }
                        },
                        Subject: {
                            Charset: 'UTF-8',
                            Data: 'Privilege Encumbrance Lifted Notification - John Doe'
                        }
                    }},
                FromEmailAddress: 'CompactConnect <noreply@example.org>'
            });
        });

        it('should throw error when required template variables are missing', async () => {
            const eventWithMissingVariables: EmailNotificationEvent = {
                ...SAMPLE_PRIVILEGE_ENCUMBRANCE_LIFTING_STATE_NOTIFICATION_EVENT,
                templateVariables: {}
            };

            await expect(lambda.handler(eventWithMissingVariables, {} as any))
                .rejects
                .toThrow('Missing required template variables for privilegeEncumbranceLiftingStateNotification template.');
        });

        it('should throw error when jurisdiction is missing', async () => {
            const eventWithMissingJurisdiction: EmailNotificationEvent = {
                ...SAMPLE_PRIVILEGE_ENCUMBRANCE_LIFTING_STATE_NOTIFICATION_EVENT,
                jurisdiction: undefined
            };

            await expect(lambda.handler(eventWithMissingJurisdiction, {} as any))
                .rejects
                .toThrow('Missing required jurisdiction field for privilegeEncumbranceLiftingStateNotification template.');
        });
    });

    describe('Provider Email Verification Code', () => {
        const SAMPLE_PROVIDER_EMAIL_VERIFICATION_CODE_EVENT: EmailNotificationEvent = {
            template: 'providerEmailVerificationCode',
            recipientType: 'SPECIFIC',
            compact: 'diet',
            specificEmails: ['newuser@example.com'],
            templateVariables: {
                verificationCode: '1234'
            }
        };

        it('should successfully send provider email verification code email', async () => {
            const response = await lambda.handler(SAMPLE_PROVIDER_EMAIL_VERIFICATION_CODE_EVENT, {} as any);

            expect(response).toEqual({
                message: 'Email message sent'
            });

            // Verify email was sent
            expect(mockSESClient).toHaveReceivedCommandWith(SendEmailCommand, {
                Destination: {
                    ToAddresses: ['newuser@example.com']
                },
                Content: {
                    Simple: {
                        Body: {
                            Html: {
                                Charset: 'UTF-8',
                                Data: expect.any(String)
                            }
                        },
                        Subject: {
                            Charset: 'UTF-8',
                            Data: 'Verify Your New Email Address - CompactConnect'
                        }
                    }
                },
                FromEmailAddress: 'CompactConnect <noreply@example.org>'
            });

            // Get the actual HTML content for detailed validation
            const emailCall = mockSESClient.commandCalls(SendEmailCommand)[0];
            const htmlContent = emailCall.args[0].input.Content?.Simple?.Body?.Html?.Data;

            expect(htmlContent).toBeDefined();
            expect(htmlContent).toContain('Please use the following verification code to complete your email address change');
            expect(htmlContent).toContain('<h2>1234</h2>');
            expect(htmlContent).toContain('This code will expire in 15 minutes');
            expect(htmlContent).toContain('If you did not request this email change, please contact support immediately');
            expect(htmlContent).toContain('Email Update Verification');
        });

        it('should throw error when no recipients found', async () => {
            const eventWithNoRecipients: EmailNotificationEvent = {
                ...SAMPLE_PROVIDER_EMAIL_VERIFICATION_CODE_EVENT,
                specificEmails: []
            };

            await expect(lambda.handler(eventWithNoRecipients, {} as any))
                .rejects
                .toThrow('No recipients found for provider email verification code email');
        });

        it('should throw error when verification code is missing', async () => {
            const eventWithMissingCode: EmailNotificationEvent = {
                ...SAMPLE_PROVIDER_EMAIL_VERIFICATION_CODE_EVENT,
                templateVariables: {}
            };

            await expect(lambda.handler(eventWithMissingCode, {} as any))
                .rejects
                .toThrow('Missing required template variables for providerEmailVerificationCode template');
        });
    });

    describe('Provider Email Change Notification', () => {
        const SAMPLE_PROVIDER_EMAIL_CHANGE_NOTIFICATION_EVENT: EmailNotificationEvent = {
            template: 'providerEmailChangeNotification',
            recipientType: 'SPECIFIC',
            compact: 'diet',
            specificEmails: ['olduser@example.com'],
            templateVariables: {
                newEmailAddress: 'newuser@example.com'
            }
        };

        it('should successfully send provider email change notification email', async () => {
            const response = await lambda.handler(SAMPLE_PROVIDER_EMAIL_CHANGE_NOTIFICATION_EVENT, {} as any);

            expect(response).toEqual({
                message: 'Email message sent'
            });

            // Verify email was sent with correct parameters
            expect(mockSESClient).toHaveReceivedCommandWith(SendEmailCommand, {
                Destination: {
                    ToAddresses: ['olduser@example.com']
                },
                Content: {
                    Simple: {
                        Body: {
                            Html: {
                                Charset: 'UTF-8',
                                Data: expect.any(String)
                            }
                        },
                        Subject: {
                            Charset: 'UTF-8',
                            Data: 'Email Address Changed - CompactConnect'
                        }
                    }},
                FromEmailAddress: 'CompactConnect <noreply@example.org>'
            });

            // Get the actual HTML content for detailed validation
            const emailCall = mockSESClient.commandCalls(SendEmailCommand)[0];
            const htmlContent = emailCall.args[0].input.Content?.Simple?.Body?.Html?.Data;

            expect(htmlContent).toBeDefined();
            expect(htmlContent).toContain('This is to notify you that your CompactConnect account email address has been changed to the following:');
            expect(htmlContent).toContain('newuser@example.com');
        });

        it('should throw error when no recipients found', async () => {
            const eventWithNoRecipients: EmailNotificationEvent = {
                ...SAMPLE_PROVIDER_EMAIL_CHANGE_NOTIFICATION_EVENT,
                specificEmails: []
            };

            await expect(lambda.handler(eventWithNoRecipients, {} as any))
                .rejects
                .toThrow('No recipients found for provider email change notification email');
        });

        it('should throw error when new email address is missing', async () => {
            const eventWithMissingEmail: EmailNotificationEvent = {
                ...SAMPLE_PROVIDER_EMAIL_CHANGE_NOTIFICATION_EVENT,
                templateVariables: {}
            };

            await expect(lambda.handler(eventWithMissingEmail, {} as any))
                .rejects
                .toThrow('Missing required template variables for providerEmailChangeNotification template');
        });
    });

    describe('Provider Account Recovery Confirmation', () => {
        const SAMPLE_PROVIDER_ACCOUNT_RECOVERY_CONFIRMATION_EVENT: EmailNotificationEvent = {
            template: 'providerAccountRecoveryConfirmation',
            recipientType: 'SPECIFIC',
            compact: 'diet',
            specificEmails: ['user@example.com'],
            templateVariables: {
                providerId: 'provider-123',
                recoveryToken: 'secure-recovery-token-abc123'
            }
        };

        it('should successfully send provider account recovery confirmation email', async () => {
            const response = await lambda.handler(SAMPLE_PROVIDER_ACCOUNT_RECOVERY_CONFIRMATION_EVENT, {} as any);

            expect(response).toEqual({
                message: 'Email message sent'
            });

            // Verify email was sent with correct parameters
            expect(mockSESClient).toHaveReceivedCommandWith(SendEmailCommand, {
                Destination: {
                    ToAddresses: ['user@example.com']
                },
                Content: {
                    Simple: {
                        Body: {
                            Html: {
                                Charset: 'UTF-8',
                                Data: expect.any(String)
                            }
                        },
                        Subject: {
                            Charset: 'UTF-8',
                            Data: 'Confirm Account Recovery - CompactConnect'
                        }
                    }},
                FromEmailAddress: 'CompactConnect <noreply@example.org>'
            });

            // Get the actual HTML content for detailed validation
            const emailCall = mockSESClient.commandCalls(SendEmailCommand)[0];
            const htmlContent = emailCall.args[0].input.Content?.Simple?.Body?.Html?.Data;

            expect(htmlContent).toBeDefined();
            expect(htmlContent).toContain('A request was made to recover access to your CompactConnect user account.');
            expect(htmlContent).toContain('Confirm Account Recovery');

            // Verify recovery URL is correctly formatted (HTML encoded in email)
            const expectedRecoveryUrl = 'https://app.test.compactconnect.org/Dashboard?bypass=recovery-practitioner-dietitian&amp;compact=diet&amp;providerId=provider-123&amp;recoveryId=secure-recovery-token-abc123';

            expect(htmlContent).toContain(expectedRecoveryUrl);
        });

        it('should throw error when no recipients found', async () => {
            const eventWithNoRecipients: EmailNotificationEvent = {
                ...SAMPLE_PROVIDER_ACCOUNT_RECOVERY_CONFIRMATION_EVENT,
                specificEmails: []
            };

            await expect(lambda.handler(eventWithNoRecipients, {} as any))
                .rejects
                .toThrow('No recipients found for provider account recovery confirmation email');
        });

        it('should throw error when providerId is missing', async () => {
            const eventWithMissingProviderId: EmailNotificationEvent = {
                ...SAMPLE_PROVIDER_ACCOUNT_RECOVERY_CONFIRMATION_EVENT,
                templateVariables: {
                    recoveryToken: 'secure-recovery-token-abc123'
                }
            };

            await expect(lambda.handler(eventWithMissingProviderId, {} as any))
                .rejects
                .toThrow('Missing required template variables for providerAccountRecoveryConfirmation template');
        });

        it('should throw error when recoveryToken is missing', async () => {
            const eventWithMissingRecoveryToken: EmailNotificationEvent = {
                ...SAMPLE_PROVIDER_ACCOUNT_RECOVERY_CONFIRMATION_EVENT,
                templateVariables: {
                    providerId: 'provider-123'
                }
            };

            await expect(lambda.handler(eventWithMissingRecoveryToken, {} as any))
                .rejects
                .toThrow('Missing required template variables for providerAccountRecoveryConfirmation template');
        });
    });

    describe('Military Audit Approved Notification', () => {
        const SAMPLE_MILITARY_AUDIT_APPROVED_NOTIFICATION_EVENT: EmailNotificationEvent = {
            template: 'militaryAuditApprovedNotification',
            recipientType: 'SPECIFIC',
            compact: 'diet',
            specificEmails: ['provider@example.com'],
            templateVariables: {}
        };

        it('should successfully send military audit approved notification email', async () => {
            const response = await lambda.handler(SAMPLE_MILITARY_AUDIT_APPROVED_NOTIFICATION_EVENT, {} as any);

            expect(response).toEqual({
                message: 'Email message sent'
            });

            // Verify email was sent with correct parameters
            expect(mockSESClient).toHaveReceivedCommandWith(SendEmailCommand, {
                Destination: {
                    ToAddresses: ['provider@example.com']
                },
                Content: {
                    Simple: {
                        Body: {
                            Html: {
                                Charset: 'UTF-8',
                                Data: expect.any(String)
                            }
                        },
                        Subject: {
                            Charset: 'UTF-8',
                            Data: 'Military Status Documentation Approved - CompactConnect'
                        }
                    }
                },
                FromEmailAddress: 'CompactConnect <noreply@example.org>'
            });

            // Get the actual HTML content for detailed validation
            const emailCall = mockSESClient.commandCalls(SendEmailCommand)[0];
            const htmlContent = emailCall.args[0].input.Content?.Simple?.Body?.Html?.Data;

            expect(htmlContent).toBeDefined();
            expect(htmlContent).toContain('This message is to notify you that your military status documentation has been reviewed and approved by the compact staff.');
            expect(htmlContent).toContain('Military Status Documentation Approved - CompactConnect');
        });

        it('should throw error when no recipients found', async () => {
            const eventWithNoRecipients: EmailNotificationEvent = {
                ...SAMPLE_MILITARY_AUDIT_APPROVED_NOTIFICATION_EVENT,
                specificEmails: []
            };

            await expect(lambda.handler(eventWithNoRecipients, {} as any))
                .rejects
                .toThrow('No recipients found for military audit approved notification email');
        });
    });

    describe('Military Audit Declined Notification', () => {
        const SAMPLE_MILITARY_AUDIT_DECLINED_NOTIFICATION_EVENT: EmailNotificationEvent = {
            template: 'militaryAuditDeclinedNotification',
            recipientType: 'SPECIFIC',
            compact: 'diet',
            specificEmails: ['provider@example.com'],
            templateVariables: {
                auditNote: 'The documentation provided was incomplete and did not meet the required standards.'
            }
        };

        it('should successfully send military audit declined notification email', async () => {
            const response = await lambda.handler(SAMPLE_MILITARY_AUDIT_DECLINED_NOTIFICATION_EVENT, {} as any);

            expect(response).toEqual({
                message: 'Email message sent'
            });

            // Verify email was sent with correct parameters
            expect(mockSESClient).toHaveReceivedCommandWith(SendEmailCommand, {
                Destination: {
                    ToAddresses: ['provider@example.com']
                },
                Content: {
                    Simple: {
                        Body: {
                            Html: {
                                Charset: 'UTF-8',
                                Data: expect.any(String)
                            }
                        },
                        Subject: {
                            Charset: 'UTF-8',
                            Data: 'Military Status Documentation Declined - CompactConnect'
                        }
                    }
                },
                FromEmailAddress: 'CompactConnect <noreply@example.org>'
            });

            // Get the actual HTML content for detailed validation
            const emailCall = mockSESClient.commandCalls(SendEmailCommand)[0];
            const htmlContent = emailCall.args[0].input.Content?.Simple?.Body?.Html?.Data;

            expect(htmlContent).toBeDefined();
            expect(htmlContent).toContain('This message is to notify you that your military status documentation has been reviewed and declined by the compact staff.');
            expect(htmlContent).toContain('Military Status Documentation Declined - CompactConnect');
            expect(htmlContent).toContain('The documentation provided was incomplete and did not meet the required standards.');
        });

        it('should throw error when no recipients found', async () => {
            const eventWithNoRecipients: EmailNotificationEvent = {
                ...SAMPLE_MILITARY_AUDIT_DECLINED_NOTIFICATION_EVENT,
                specificEmails: []
            };

            await expect(lambda.handler(eventWithNoRecipients, {} as any))
                .rejects
                .toThrow('No recipients found for military audit declined notification email');
        });
    });

    describe('License Investigation State Notification', () => {
        const SAMPLE_LICENSE_INVESTIGATION_STATE_NOTIFICATION_EVENT: EmailNotificationEvent = {
            template: 'licenseInvestigationStateNotification',
            recipientType: 'JURISDICTION_ADVERSE_ACTIONS',
            compact: 'diet',
            jurisdiction: 'ca',
            templateVariables: {
                providerFirstName: 'John',
                providerLastName: 'Doe',
                providerId: 'provider-123',
                investigationJurisdiction: 'OH',
                licenseType: 'Audiologist'
            }
        };

        it('should successfully send license investigation state notification email', async () => {
            const mockCaJurisdictionConfig = {
                'pk': { S: 'diet#CONFIGURATION' },
                'sk': { S: 'diet#JURISDICTION#ca' },
                'jurisdictionAdverseActionsNotificationEmails': { L: [{ S: 'ca-adverse@example.com' }]},
                'type': { S: 'jurisdiction' }
            };

            const mockOhJurisdictionConfig = {
                'pk': { S: 'diet#CONFIGURATION' },
                'sk': { S: 'diet#JURISDICTION#oh' },
                'jurisdictionName': { S: 'Ohio' },
                'type': { S: 'jurisdiction' }
            };

            mockDynamoDBClient.on(GetItemCommand).callsFake((input) => {
                if (input.Key.sk.S === 'diet#JURISDICTION#ca') {
                    return Promise.resolve({ Item: mockCaJurisdictionConfig });
                } else if (input.Key.sk.S === 'diet#JURISDICTION#oh') {
                    return Promise.resolve({ Item: mockOhJurisdictionConfig });
                }
                return Promise.resolve({ Item: SAMPLE_COMPACT_CONFIGURATION });
            });

            const response = await lambda.handler(SAMPLE_LICENSE_INVESTIGATION_STATE_NOTIFICATION_EVENT, {} as any);

            expect(response).toEqual({
                message: 'Email message sent'
            });

            expect(mockSESClient).toHaveReceivedCommandWith(SendEmailCommand, {
                Destination: {
                    ToAddresses: ['ca-adverse@example.com']
                },
                Content: {
                    Simple: {
                        Body: {
                            Html: {
                                Charset: 'UTF-8',
                                Data: expect.stringContaining('John Doe holding Audiologist license in Ohio is under investigation')
                            }
                        },
                        Subject: {
                            Charset: 'UTF-8',
                            Data: 'John Doe holding Audiologist license in Ohio is under investigation'
                        }
                    }
                },
                FromEmailAddress: 'CompactConnect <noreply@example.org>'
            });
        });

        it('should throw error when jurisdiction is missing', async () => {
            const eventWithMissingJurisdiction: EmailNotificationEvent = {
                ...SAMPLE_LICENSE_INVESTIGATION_STATE_NOTIFICATION_EVENT,
                jurisdiction: undefined
            };

            await expect(lambda.handler(eventWithMissingJurisdiction, {} as any))
                .rejects
                .toThrow('No jurisdiction provided for license investigation state notification email');
        });

        it('should throw error when required template variables are missing', async () => {
            const eventWithMissingVariables: EmailNotificationEvent = {
                ...SAMPLE_LICENSE_INVESTIGATION_STATE_NOTIFICATION_EVENT,
                templateVariables: {}
            };

            await expect(lambda.handler(eventWithMissingVariables, {} as any))
                .rejects
                .toThrow('Missing required template variables for licenseInvestigationStateNotification template.');
        });
    });

    describe('License Investigation Closed State Notification', () => {
        const SAMPLE_LICENSE_INVESTIGATION_CLOSED_STATE_NOTIFICATION_EVENT: EmailNotificationEvent = {
            template: 'licenseInvestigationClosedStateNotification',
            recipientType: 'JURISDICTION_ADVERSE_ACTIONS',
            compact: 'diet',
            jurisdiction: 'ca',
            templateVariables: {
                providerFirstName: 'John',
                providerLastName: 'Doe',
                providerId: 'provider-123',
                investigationJurisdiction: 'OH',
                licenseType: 'Audiologist'
            }
        };

        it('should successfully send license investigation closed state notification email', async () => {
            const mockCaJurisdictionConfig = {
                'pk': { S: 'diet#CONFIGURATION' },
                'sk': { S: 'diet#JURISDICTION#ca' },
                'jurisdictionAdverseActionsNotificationEmails': { L: [{ S: 'ca-adverse@example.com' }]},
                'type': { S: 'jurisdiction' }
            };

            const mockOhJurisdictionConfig = {
                'pk': { S: 'diet#CONFIGURATION' },
                'sk': { S: 'diet#JURISDICTION#oh' },
                'jurisdictionName': { S: 'Ohio' },
                'type': { S: 'jurisdiction' }
            };

            mockDynamoDBClient.on(GetItemCommand).callsFake((input) => {
                if (input.Key.sk.S === 'diet#JURISDICTION#ca') {
                    return Promise.resolve({ Item: mockCaJurisdictionConfig });
                } else if (input.Key.sk.S === 'diet#JURISDICTION#oh') {
                    return Promise.resolve({ Item: mockOhJurisdictionConfig });
                }
                return Promise.resolve({ Item: SAMPLE_COMPACT_CONFIGURATION });
            });

            const response = await lambda.handler(
                SAMPLE_LICENSE_INVESTIGATION_CLOSED_STATE_NOTIFICATION_EVENT, {} as any
            );

            expect(response).toEqual({
                message: 'Email message sent'
            });

            expect(mockSESClient).toHaveReceivedCommandWith(SendEmailCommand, {
                Destination: {
                    ToAddresses: ['ca-adverse@example.com']
                },
                Content: {
                    Simple: {
                        Body: {
                            Html: {
                                Charset: 'UTF-8',
                                Data: expect.stringContaining('Investigation on John Doe')
                            }
                        },
                        Subject: {
                            Charset: 'UTF-8',
                            Data: expect.stringMatching(/Investigation on John Doe.s Audiologist license in Ohio has been closed/)
                        }
                    }
                },
                FromEmailAddress: 'CompactConnect <noreply@example.org>'
            });
        });

        it('should throw error when jurisdiction is missing', async () => {
            const eventWithMissingJurisdiction: EmailNotificationEvent = {
                ...SAMPLE_LICENSE_INVESTIGATION_CLOSED_STATE_NOTIFICATION_EVENT,
                jurisdiction: undefined
            };

            await expect(lambda.handler(eventWithMissingJurisdiction, {} as any))
                .rejects
                .toThrow('No jurisdiction provided for license investigation closed state notification email');
        });

        it('should throw error when required template variables are missing', async () => {
            const eventWithMissingVariables: EmailNotificationEvent = {
                ...SAMPLE_LICENSE_INVESTIGATION_CLOSED_STATE_NOTIFICATION_EVENT,
                templateVariables: {}
            };

            await expect(lambda.handler(eventWithMissingVariables, {} as any))
                .rejects
                .toThrow('Missing required template variables for licenseInvestigationClosedStateNotification template.');
        });
    });

    describe('Privilege Investigation State Notification', () => {
        const SAMPLE_PRIVILEGE_INVESTIGATION_STATE_NOTIFICATION_EVENT: EmailNotificationEvent = {
            template: 'privilegeInvestigationStateNotification',
            recipientType: 'JURISDICTION_ADVERSE_ACTIONS',
            compact: 'diet',
            jurisdiction: 'ca',
            templateVariables: {
                providerFirstName: 'John',
                providerLastName: 'Doe',
                providerId: 'provider-123',
                investigationJurisdiction: 'OH',
                licenseType: 'Audiologist'
            }
        };

        it('should successfully send privilege investigation state notification email', async () => {
            const mockCaJurisdictionConfig = {
                'pk': { S: 'diet#CONFIGURATION' },
                'sk': { S: 'diet#JURISDICTION#ca' },
                'jurisdictionAdverseActionsNotificationEmails': { L: [{ S: 'ca-adverse@example.com' }]},
                'type': { S: 'jurisdiction' }
            };

            const mockOhJurisdictionConfig = {
                'pk': { S: 'diet#CONFIGURATION' },
                'sk': { S: 'diet#JURISDICTION#oh' },
                'jurisdictionName': { S: 'Ohio' },
                'type': { S: 'jurisdiction' }
            };

            mockDynamoDBClient.on(GetItemCommand).callsFake((input) => {
                if (input.Key.sk.S === 'diet#JURISDICTION#ca') {
                    return Promise.resolve({ Item: mockCaJurisdictionConfig });
                } else if (input.Key.sk.S === 'diet#JURISDICTION#oh') {
                    return Promise.resolve({ Item: mockOhJurisdictionConfig });
                }
                return Promise.resolve({ Item: SAMPLE_COMPACT_CONFIGURATION });
            });

            const response = await lambda.handler(SAMPLE_PRIVILEGE_INVESTIGATION_STATE_NOTIFICATION_EVENT, {} as any);

            expect(response).toEqual({
                message: 'Email message sent'
            });

            expect(mockSESClient).toHaveReceivedCommandWith(SendEmailCommand, {
                Destination: {
                    ToAddresses: ['ca-adverse@example.com']
                },
                Content: {
                    Simple: {
                        Body: {
                            Html: {
                                Charset: 'UTF-8',
                                Data: expect.stringContaining('John Doe holding Audiologist privilege in Ohio is under investigation')
                            }
                        },
                        Subject: {
                            Charset: 'UTF-8',
                            Data: 'John Doe holding Audiologist privilege in Ohio is under investigation'
                        }
                    }
                },
                FromEmailAddress: 'CompactConnect <noreply@example.org>'
            });
        });

        it('should throw error when jurisdiction is missing', async () => {
            const eventWithMissingJurisdiction: EmailNotificationEvent = {
                ...SAMPLE_PRIVILEGE_INVESTIGATION_STATE_NOTIFICATION_EVENT,
                jurisdiction: undefined
            };

            await expect(lambda.handler(eventWithMissingJurisdiction, {} as any))
                .rejects
                .toThrow('No jurisdiction provided for privilege investigation state notification email');
        });

        it('should throw error when required template variables are missing', async () => {
            const eventWithMissingVariables: EmailNotificationEvent = {
                ...SAMPLE_PRIVILEGE_INVESTIGATION_STATE_NOTIFICATION_EVENT,
                templateVariables: {}
            };

            await expect(lambda.handler(eventWithMissingVariables, {} as any))
                .rejects
                .toThrow('Missing required template variables for privilegeInvestigationStateNotification template.');
        });
    });

    describe('Privilege Investigation Closed State Notification', () => {
        const SAMPLE_PRIVILEGE_INVESTIGATION_CLOSED_STATE_NOTIFICATION_EVENT: EmailNotificationEvent = {
            template: 'privilegeInvestigationClosedStateNotification',
            recipientType: 'JURISDICTION_ADVERSE_ACTIONS',
            compact: 'diet',
            jurisdiction: 'ca',
            templateVariables: {
                providerFirstName: 'John',
                providerLastName: 'Doe',
                providerId: 'provider-123',
                investigationJurisdiction: 'OH',
                licenseType: 'Audiologist'
            }
        };

        it('should successfully send privilege investigation closed state notification email', async () => {
            const mockCaJurisdictionConfig = {
                'pk': { S: 'diet#CONFIGURATION' },
                'sk': { S: 'diet#JURISDICTION#ca' },
                'jurisdictionAdverseActionsNotificationEmails': { L: [{ S: 'ca-adverse@example.com' }]},
                'type': { S: 'jurisdiction' }
            };

            const mockOhJurisdictionConfig = {
                'pk': { S: 'diet#CONFIGURATION' },
                'sk': { S: 'diet#JURISDICTION#oh' },
                'jurisdictionName': { S: 'Ohio' },
                'type': { S: 'jurisdiction' }
            };

            mockDynamoDBClient.on(GetItemCommand).callsFake((input) => {
                if (input.Key.sk.S === 'diet#JURISDICTION#ca') {
                    return Promise.resolve({ Item: mockCaJurisdictionConfig });
                } else if (input.Key.sk.S === 'diet#JURISDICTION#oh') {
                    return Promise.resolve({ Item: mockOhJurisdictionConfig });
                }
                return Promise.resolve({ Item: SAMPLE_COMPACT_CONFIGURATION });
            });

            const response = await lambda.handler(
                SAMPLE_PRIVILEGE_INVESTIGATION_CLOSED_STATE_NOTIFICATION_EVENT, {} as any
            );

            expect(response).toEqual({
                message: 'Email message sent'
            });

            expect(mockSESClient).toHaveReceivedCommandWith(SendEmailCommand, {
                Destination: {
                    ToAddresses: ['ca-adverse@example.com']
                },
                Content: {
                    Simple: {
                        Body: {
                            Html: {
                                Charset: 'UTF-8',
                                Data: expect.stringContaining('Investigation on John Doe')
                            }
                        },
                        Subject: {
                            Charset: 'UTF-8',
                            Data: expect.stringMatching(/Investigation on John Doe.s Audiologist privilege in Ohio has been closed/)
                        }
                    }
                },
                FromEmailAddress: 'CompactConnect <noreply@example.org>'
            });
        });

        it('should throw error when jurisdiction is missing', async () => {
            const eventWithMissingJurisdiction: EmailNotificationEvent = {
                ...SAMPLE_PRIVILEGE_INVESTIGATION_CLOSED_STATE_NOTIFICATION_EVENT,
                jurisdiction: undefined
            };

            await expect(lambda.handler(eventWithMissingJurisdiction, {} as any))
                .rejects
                .toThrow('No jurisdiction provided for privilege investigation closed state notification email');
        });

        it('should throw error when required template variables are missing', async () => {
            const eventWithMissingVariables: EmailNotificationEvent = {
                ...SAMPLE_PRIVILEGE_INVESTIGATION_CLOSED_STATE_NOTIFICATION_EVENT,
                templateVariables: {}
            };

            await expect(lambda.handler(eventWithMissingVariables, {} as any))
                .rejects
                .toThrow('Missing required template variables for privilegeInvestigationClosedStateNotification template.');
        });
    });

    describe('Home Jurisdiction Change New State Notification', () => {
        const SAMPLE_HOME_JURISDICTION_CHANGE_NEW_STATE_NOTIFICATION_EVENT: EmailNotificationEvent = {
            template: 'homeJurisdictionChangeNewStateNotification',
            recipientType: 'JURISDICTION_OPERATIONS_TEAM',
            compact: 'diet',
            jurisdiction: 'oh',
            templateVariables: {
                providerFirstName: 'John',
                providerLastName: 'Doe',
                providerId: 'provider-123',
                previousJurisdiction: 'TX',
                newJurisdiction: 'OH'
            }
        };

        it('should throw error when required template variables are missing', async () => {
            const eventWithMissingVariables: EmailNotificationEvent = {
                ...SAMPLE_HOME_JURISDICTION_CHANGE_NEW_STATE_NOTIFICATION_EVENT,
                templateVariables: {}
            };

            await expect(lambda.handler(eventWithMissingVariables, {} as any))
                .rejects
                .toThrow('Missing required template variables for home jurisdiction change notification template.');
        });
    });

    describe('CDR Validation Failure Notifications', () => {
        const OH_LICENSE = {
            providerFirstName: 'John',
            providerLastName: 'Doe',
            providerId: 'provider-123',
            licenseType: 'dietitian',
            rdCredId: 'RD-111'
        };
        const KY_LICENSE = {
            providerFirstName: 'Jane',
            providerLastName: 'Smith',
            providerId: 'provider-456',
            licenseType: 'dietitian',
            rdCredId: 'RD-222',
            mismatchedFields: ['givenName', 'dateOfBirth']
        };

        const buildEvent = (template: string, licenses: any[]): EmailNotificationEvent => ({
            template,
            recipientType: 'JURISDICTION_OPERATIONS_TEAM',
            compact: 'diet',
            jurisdiction: 'oh',
            templateVariables: { licenses }
        });

        const mockJurisdictionWithOperationsEmails = (emails: string[]) => {
            mockDynamoDBClient.on(GetItemCommand).callsFake((input) => {
                if (input.Key.sk.S === 'diet#JURISDICTION#oh') {
                    return Promise.resolve({
                        Item: {
                            'pk': { S: 'diet#CONFIGURATION' },
                            'sk': { S: 'diet#JURISDICTION#oh' },
                            'jurisdictionName': { S: 'Ohio' },
                            'jurisdictionOperationsTeamEmails': { L: emails.map((email) => ({ S: email })) },
                            'type': { S: 'jurisdiction' }
                        }
                    });
                }
                return Promise.resolve({ Item: SAMPLE_COMPACT_CONFIGURATION });
            });
        };

        const sentHtml = () => {
            const calls = mockSESClient.commandCalls(SendEmailCommand);

            expect(calls).toHaveLength(1);
            return calls[0].args[0].input.Content?.Simple?.Body?.Html?.Data as string;
        };

        const cases = [
            {
                template: 'cdrValidationIdNotUploaded',
                subject: 'Licenses uploaded without a credential ID (1 license)',
                text: 'uploaded without a Registered Dietitian credential ID'
            },
            {
                template: 'cdrValidationIdNotFound',
                subject: 'Credential IDs not found (1 license)',
                text: 'could not be found'
            },
            {
                template: 'cdrValidationIdInvalid',
                subject: 'Credential IDs are not valid (1 license)',
                text: 'the credential is not valid'
            },
            {
                template: 'cdrValidationDetailsMismatch',
                subject: 'Credential details do not match licenses (1 license)',
                text: 'do not match the license'
            },
            {
                template: 'cdrValidationIdInvalidAndDetailsMismatch',
                subject: 'Credential IDs are not valid and details do not match licenses (1 license)',
                text: 'the credential is not valid and the details on file for it do not match the license'
            }
        ];

        cases.forEach(({ template, subject, text }) => {
            it(`should send the ${template} email to the jurisdiction operations team`, async () => {
                mockJurisdictionWithOperationsEmails(['ops@example.com', 'ops2@example.com']);

                const response = await lambda.handler(buildEvent(template, [OH_LICENSE]), {} as any);

                expect(response).toEqual({ message: 'Email message sent' });
                expect(mockSESClient).toHaveReceivedCommandWith(SendEmailCommand, {
                    Destination: { ToAddresses: ['ops@example.com', 'ops2@example.com']},
                    Content: {
                        Simple: {
                            Body: { Html: { Charset: 'UTF-8', Data: expect.stringContaining(text) }},
                            Subject: { Charset: 'UTF-8', Data: subject }
                        }
                    },
                    FromEmailAddress: 'CompactConnect <noreply@example.org>'
                });
                const html = sentHtml();

                expect(html).toContain('>John<');
                expect(html).toContain('>Doe<');
                expect(html).toContain('alternateValidationPath');
                // the license type is only in the CSV
                expect(html).not.toContain('dietitian</td>');
                expect(html).not.toContain('License type');
            });

            it(`should require a jurisdiction for ${template}`, async () => {
                const event = { ...buildEvent(template, [OH_LICENSE]), jurisdiction: undefined };

                await expect(lambda.handler(event, {} as any))
                    .rejects
                    .toThrow(`No jurisdiction provided for ${template} email`);
            });

            it(`should require at least one license for ${template}`, async () => {
                for (const licenses of [[], undefined]) {
                    await expect(lambda.handler({
                        ...buildEvent(template, []),
                        templateVariables: licenses ? { licenses } : {}
                    }, {} as any))
                        .rejects
                        .toThrow(`Missing required template variables for ${template} template.`);
                }
            });

            it(`should require each license to identify the provider for ${template}`, async () => {
                await expect(lambda.handler(buildEvent(template, [{ ...OH_LICENSE, providerLastName: '' }]), {} as any))
                    .rejects
                    .toThrow(`Missing required template variables for ${template} template.`);
            });

            it(`should not send ${template} when the state has no operations contacts`, async () => {
                mockJurisdictionWithOperationsEmails([]);

                const response = await lambda.handler(buildEvent(template, [OH_LICENSE]), {} as any);

                expect(response).toEqual({ message: 'Email message sent' });
                expect(mockSESClient).not.toHaveReceivedCommand(SendEmailCommand);
            });
        });

        it('should list every license in one email, and pluralize the subject', async () => {
            mockJurisdictionWithOperationsEmails(['ops@example.com']);

            await lambda.handler(buildEvent('cdrValidationIdNotFound', [OH_LICENSE, KY_LICENSE]), {} as any);

            const html = sentHtml();

            expect(mockSESClient.commandCalls(SendEmailCommand)[0].args[0].input.Content?.Simple?.Subject?.Data)
                .toBe('Credential IDs not found (2 licenses)');

            expect(html).toContain('>John<');
            expect(html).toContain('>Doe<');
            expect(html).toContain('>Jane<');
            expect(html).toContain('>Smith<');
            expect(html).toContain('RD-111');
            expect(html).toContain('RD-222');
        });

        const tableHeaders = (html: string): string[] =>
            [...html.matchAll(/<th [^>]*>([^<]*)<\/th>/g)].map((match) => match[1]);

        const tableCells = (html: string): string[][] =>
            [...html.matchAll(/<tr>((?:<td [^>]*>[^<]*<\/td>)+)<\/tr>/g)]
                .map((row) => [...row[1].matchAll(/<td [^>]*>([^<]*)<\/td>/g)].map((cell) => cell[1]));

        ['cdrValidationIdNotUploaded', 'cdrValidationIdNotFound', 'cdrValidationIdInvalid'].forEach((template) => {
            it(`should list First Name, Last Name, Credential ID and Provider ID for ${template}`, async () => {
                mockJurisdictionWithOperationsEmails(['ops@example.com']);

                await lambda.handler(buildEvent(template, [OH_LICENSE, KY_LICENSE]), {} as any);

                const html = sentHtml();

                expect(tableHeaders(html)).toEqual(['First Name', 'Last Name', 'Credential ID', 'Provider ID']);
                expect(tableCells(html)).toEqual([
                    ['John', 'Doe', 'RD-111', 'provider-123'],
                    ['Jane', 'Smith', 'RD-222', 'provider-456']
                ]);
                // this email says nothing about what did not match
                expect(html).not.toContain('Discrepancy');
                expect(html).not.toContain('Credentials Invalid');
            });
        });

        it('should show a dash for a credential id that was not uploaded', async () => {
            mockJurisdictionWithOperationsEmails(['ops@example.com']);

            await lambda.handler(
                buildEvent('cdrValidationIdNotUploaded', [{ ...OH_LICENSE, rdCredId: undefined }]),
                {} as any
            );

            expect(tableCells(sentHtml())).toEqual([['John', 'Doe', '\u2014', 'provider-123']]);
        });

        it('should list First Name, Last Name, Credential ID and Discrepancy for the details mismatch email', async () => {
            mockJurisdictionWithOperationsEmails(['ops@example.com']);

            await lambda.handler(buildEvent('cdrValidationDetailsMismatch', [
                KY_LICENSE,
                { ...OH_LICENSE, mismatchedFields: ['givenName', 'familyName', 'dateOfBirth']}
            ]), {} as any);

            const html = sentHtml();

            expect(tableHeaders(html)).toEqual(['First Name', 'Last Name', 'Credential ID', 'Discrepancy']);
            expect(tableCells(html)).toEqual([
                ['Jane', 'Smith', 'RD-222', 'First Name, Date of Birth'],
                ['John', 'Doe', 'RD-111', 'First Name, Last Name, Date of Birth']
            ]);
            expect(html).not.toContain('Credentials Invalid');
            expect(html).not.toContain('provider-456');
        });

        it('should say the credential is invalid first, in the discrepancy of the invalid and mismatch email', async () => {
            mockJurisdictionWithOperationsEmails(['ops@example.com']);

            await lambda.handler(buildEvent('cdrValidationIdInvalidAndDetailsMismatch', [
                KY_LICENSE,
                { ...OH_LICENSE, mismatchedFields: ['familyName']}
            ]), {} as any);

            expect(tableHeaders(sentHtml())).toEqual(['First Name', 'Last Name', 'Credential ID', 'Discrepancy']);
            expect(tableCells(sentHtml())).toEqual([
                ['Jane', 'Smith', 'RD-222', 'Credentials Invalid, First Name, Date of Birth'],
                ['John', 'Doe', 'RD-111', 'Credentials Invalid, Last Name']
            ]);
        });

        it('should escape what came from the upload so it cannot change the email', async () => {
            mockJurisdictionWithOperationsEmails(['ops@example.com']);

            await lambda.handler(buildEvent('cdrValidationIdNotFound', [{
                ...OH_LICENSE,
                providerFirstName: '<script>alert(1)</script>',
                providerLastName: 'O\'Brien & "Sons"',
                rdCredId: '<img src=x>'
            }]), {} as any);

            const html = sentHtml();

            expect(html).not.toContain('<script>alert(1)</script>');
            expect(html).not.toContain('<img src=x>');
            expect(html).toContain('&lt;script&gt;alert(1)&lt;/script&gt;');
            expect(html).toContain('O&#39;Brien &amp; &quot;Sons&quot;');
        });

        describe('when there are a lot of licenses', () => {
            const licenseNumber = (index: number) => ({
                providerFirstName: `First${index}`,
                providerLastName: `Last${index}`,
                providerId: `provider-${index}`,
                licenseType: 'dietitian',
                rdCredId: `RD-${index}`,
                mismatchedFields: ['familyName']
            });

            // The parts of the raw message that was sent: each one's headers, and its body decoded
            const sentParts = (): { headers: string; body: string }[] => {
                const raw = Buffer.from(
                    mockSESClient.commandCalls(SendEmailCommand)[0].args[0].input.Content?.Raw?.Data as Uint8Array
                ).toString('utf8');
                const boundary = /boundary="([^"]+)"/.exec(raw)?.[1] as string;

                return raw.split(`--${boundary}`).slice(1, -1).map((part) => {
                    const [headers, ...rest] = part.trim().split('\r\n\r\n');
                    const body = rest.join('\r\n\r\n');

                    if (/Content-Transfer-Encoding: base64/i.test(headers)) {
                        return { headers, body: Buffer.from(body.replace(/\r\n/g, ''), 'base64').toString('utf8') };
                    }
                    return {
                        headers,
                        body: body.replace(/=\r\n/g, '').replace(/=([0-9A-F]{2})/g, (_, hex) =>
                            String.fromCharCode(parseInt(hex, 16)))
                    };
                });
            };

            const attachmentOf = (): { filename: string; csv: string } => {
                const parts = sentParts();

                expect(parts).toHaveLength(2);
                const attachment = parts[1];

                expect(attachment.headers).toContain('Content-Type: text/csv');
                return {
                    filename: /filename="?([^"\r\n;]+)"?/.exec(attachment.headers)?.[1] as string,
                    csv: attachment.body
                };
            };

            const sentRawHtml = (): string => sentParts()[0].body;

            it('should send only a table when there are 50 licenses', async () => {
                mockJurisdictionWithOperationsEmails(['ops@example.com']);

                await lambda.handler(
                    buildEvent('cdrValidationIdNotFound', Array.from({ length: 50 }, (_, i) => licenseNumber(i))),
                    {} as any
                );

                const html = sentHtml();

                expect(tableCells(html)).toHaveLength(50);
                expect(html).not.toContain('attached CSV');
            });

            it('should list the first 50 and attach a CSV of all of them when there are more', async () => {
                mockJurisdictionWithOperationsEmails(['ops@example.com']);

                await lambda.handler(
                    buildEvent('cdrValidationDetailsMismatch', Array.from({ length: 51 }, (_, i) => licenseNumber(i))),
                    {} as any
                );

                const { filename, csv } = attachmentOf();
                const lines = csv.split('\r\n');

                expect(filename).toMatch(/^diet-oh-cdrValidationDetailsMismatch-\d{4}-\d{2}-\d{2}\.csv$/);
                expect(lines[0]).toBe(
                    '\uFEFF"First Name","Last Name","Credential ID","Provider ID","License type","Discrepancy"'
                );
                expect(lines).toHaveLength(52);
                expect(lines[51]).toBe('"First50","Last50","RD-50","provider-50","dietitian","Last Name"');
                expect(sentRawHtml()).toContain('Only the first 50 of the 51 licenses are listed above');
            });

            it('should have the license type, but no discrepancy, in the CSV of the id emails', async () => {
                mockJurisdictionWithOperationsEmails(['ops@example.com']);

                await lambda.handler(
                    buildEvent('cdrValidationIdInvalid', Array.from({ length: 51 }, (_, i) => licenseNumber(i))),
                    {} as any
                );

                const lines = attachmentOf().csv.split('\r\n');

                expect(lines[0]).toBe('\uFEFF"First Name","Last Name","Credential ID","Provider ID","License type"');
                expect(lines[1]).toBe('"First0","Last0","RD-0","provider-0","dietitian"');
            });

            it('should stop a value from an upload from running as a formula in a spreadsheet', async () => {
                mockJurisdictionWithOperationsEmails(['ops@example.com']);
                const licenses = Array.from({ length: 51 }, (_, i) => licenseNumber(i));

                licenses[0] = {
                    ...licenses[0],
                    providerFirstName: '=HYPERLINK("http://example.com")',
                    providerLastName: 'Smith, "Jr"'
                };

                await lambda.handler(buildEvent('cdrValidationIdNotFound', licenses), {} as any);

                expect(attachmentOf().csv.split('\r\n')[1]).toBe(
                    '"\'=HYPERLINK(""http://example.com"")","Smith, ""Jr""","RD-0","provider-0","dietitian"'
                );
            });
        });

        it('should not send an email when the state configuration is missing', async () => {
            mockDynamoDBClient.on(GetItemCommand).callsFake((input) => {
                if (input.Key.sk.S === 'diet#JURISDICTION#oh') {
                    return Promise.resolve({});
                }
                return Promise.resolve({ Item: SAMPLE_COMPACT_CONFIGURATION });
            });

            await lambda.handler(buildEvent('cdrValidationIdNotFound', [OH_LICENSE]), {} as any);

            expect(mockSESClient).not.toHaveReceivedCommand(SendEmailCommand);
        });

        it('should fail, so the request is retried, when the state configuration cannot be read', async () => {
            mockDynamoDBClient.on(GetItemCommand).callsFake((input) => {
                if (input.Key.sk.S === 'diet#JURISDICTION#oh') {
                    return Promise.reject(new Error('DynamoDB is unavailable'));
                }
                return Promise.resolve({ Item: SAMPLE_COMPACT_CONFIGURATION });
            });

            await expect(lambda.handler(buildEvent('cdrValidationIdNotFound', [OH_LICENSE]), {} as any))
                .rejects
                .toThrow('DynamoDB is unavailable');

            expect(mockSESClient).not.toHaveReceivedCommand(SendEmailCommand);
        });
    });
});
