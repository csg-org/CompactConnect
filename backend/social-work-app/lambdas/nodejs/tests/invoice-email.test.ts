import { mockClient } from 'aws-sdk-client-mock';
import 'aws-sdk-client-mock-jest';
import { DynamoDBClient, GetItemCommand } from '@aws-sdk/client-dynamodb';
import { SESv2Client, SendEmailCommand } from '@aws-sdk/client-sesv2';
import { S3Client, GetObjectCommand } from '@aws-sdk/client-s3';
import { Lambda } from '../email-notification-service/lambda';
import { describe, it, beforeEach } from '@jest/globals';

const KEY = 'compact/socw/reports/invoices/2026/09/invoice-2026-09-run-2026-10-02T060000Z.zip';

describe('socw monthly invoice email', () => {
    const dynamo = mockClient(DynamoDBClient);
    const ses = mockClient(SESv2Client);
    const s3 = mockClient(S3Client);

    beforeEach(() => {
        process.env.AWS_REGION = 'us-east-1';
        process.env.COMPACT_CONFIGURATION_TABLE_NAME = 'compact-table';
        process.env.FROM_ADDRESS = 'noreply@example.org';
        process.env.UI_BASE_PATH_URL = 'https://app.test.compactconnect.org';
        process.env.INVOICE_REPORTS_BUCKET_NAME = 'invoice-reports';
        dynamo.reset();
        ses.reset();
        s3.reset();
        dynamo.on(GetItemCommand).resolves({
            Item: {
                pk: { S: 'socw#CONFIGURATION' },
                sk: { S: 'socw#CONFIGURATION' },
                compactAbbr: { S: 'socw' },
                compactName: { S: 'Social Work' },
                compactOperationsTeamEmails: { L: [{ S: 'operations@example.com' }]},
                compactAdverseActionsNotificationEmails: { L: []},
                type: { S: 'compact' },
            },
        });
        ses.on(SendEmailCommand).resolves({ MessageId: 'sent' });
        s3.on(GetObjectCommand).resolves({
            Body: { transformToByteArray: async () => Buffer.from('zip-bytes') } as any,
        });
    });

    it('attaches the stored zip and sends it to compact operations', async () => {
        const lambda = new Lambda({
            dynamoDBClient: dynamo as unknown as DynamoDBClient,
            sesClient: ses as unknown as SESv2Client,
            s3Client: s3 as unknown as S3Client,
        });

        const response = await lambda.handler({
            template: 'CompactInvoiceReporting',
            recipientType: 'COMPACT_OPERATIONS_TEAM',
            compact: 'socw',
            templateVariables: { reportS3Path: KEY, billingMonth: '2026-09', totalBillable: 2, totalOwed: 40 },
        } as any, {} as any);

        expect(response).toEqual({ message: 'Email message sent' });
        expect(s3).toHaveReceivedCommandWith(GetObjectCommand, { Bucket: 'invoice-reports', Key: KEY });

        const raw = ses.commandCalls(SendEmailCommand)[0].args[0].input.Content?.Raw?.Data;
        const email = Buffer.from(raw as Uint8Array).toString('utf8');

        expect(email).toContain('operations@example.com');
        expect(email).toContain('invoice-2026-09-run-2026-10-02T060000Z.zip');
    });
});
