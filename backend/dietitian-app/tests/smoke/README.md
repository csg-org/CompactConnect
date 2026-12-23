# Smoke Tests

This directory contains smoke tests for the Compact Connect API. Smoke tests are end-to-end integration tests that run against a test environment to verify that critical functionality works as expected.

## Overview

Smoke tests validate that key features of the Compact Connect API are working correctly in a test environment. They make real API calls and interact with actual AWS services (DynamoDB, Cognito, etc.) to ensure the system behaves correctly end-to-end.

## Prerequisites

Before running smoke tests, you must complete the following setup:

### 1. Sandbox/Test Environment

You must have access to a deployed sandbox environment of the Compact Connect API. The sandbox should be deployed with the following configuration:

- **Security Profile**: Your `cdk.context.json` file must have `"security_profile": "VULNERABLE"` set. This allows the smoke tests to create users programmatically using the boto3 Cognito client.

### 2. Registered Provider User

You must have a registered provider user in your sandbox environment. This user will be used by the smoke tests to authenticate and perform various operations.

**To create a registered provider user:**
1. Register a provider user through the normal registration flow in your sandbox environment
2. Ensure the user has at least one active license record
3. Note the user's email address and password - you'll need these for the environment variables

### 3. AWS Credentials

Ensure your AWS credentials are configured with appropriate permissions to:
- Access DynamoDB tables in the sandbox environment
- Access Cognito user pools in the sandbox environment
- Access other AWS services used by the smoke tests

1. Configure your AWS profile to use SSO:
   ```bash
   aws configure sso
   ```
   Follow the prompts to set up your SSO profile using the values from your IAM identity center login
   (see [AWS CLI SSO Configuration](https://docs.aws.amazon.com/cli/latest/userguide/cli-configure-sso.html#sso-configure-profile-token-auto-sso))

2. Log in to AWS SSO:
   ```bash
   aws sso login --profile <your-profile-name>
   ```

3. Set your AWS profile environment variable (if not using the default profile):
   ```bash
   export AWS_PROFILE=<your-profile-name>
   ```
### 4. Python Dependencies

Install the required Python packages. The smoke tests use the same dependencies as the main codebase. Ensure you have:
- Python 3.x
- All dependencies from the project's requirements files

## Environment Variables Setup

1. **Copy the example environment file:**
   ```bash
   cp smoke_tests_env_example.json smoke_tests_env.json
   ```

2. **Edit `smoke_tests_env.json`** with your sandbox environment values:

   **Required Variables:**
   - `CC_TEST_API_BASE_URL`: Base URL for the Compact Connect API (e.g., `https://api.sandbox.compactconnect.org`)
   - `CC_TEST_STATE_API_BASE_URL`: Base URL for the state API
   - `CC_TEST_STATE_AUTH_URL`: OAuth2 token endpoint for state authentication
   - `CC_TEST_COGNITO_STATE_AUTH_USER_POOL_ID`: Cognito user pool ID for state auth
   - `CC_TEST_PROVIDER_DYNAMO_TABLE_NAME`: DynamoDB table name for provider data
   - `CC_TEST_COMPACT_CONFIGURATION_DYNAMO_TABLE_NAME`: DynamoDB table name for compact configuration
   - `CC_TEST_DATA_EVENT_DYNAMO_TABLE_NAME`: DynamoDB table name for data events
   - `CC_TEST_STAFF_USER_DYNAMO_TABLE_NAME`: DynamoDB table name for staff users
   - `CC_TEST_COGNITO_STAFF_USER_POOL_ID`: Cognito user pool ID for staff users
   - `CC_TEST_COGNITO_STAFF_USER_POOL_CLIENT_ID`: Cognito client ID for staff users
   - `CC_TEST_COGNITO_PROVIDER_USER_POOL_ID`: Cognito user pool ID for provider users
   - `CC_TEST_COGNITO_PROVIDER_USER_POOL_CLIENT_ID`: Cognito client ID for provider users
   - `CC_TEST_PROVIDER_USER_USERNAME`: Email address of your registered provider user
   - `CC_TEST_PROVIDER_USER_PASSWORD`: Password for your registered provider user
   - `ENVIRONMENT_NAME`: Name of your sandbox environment
   - `AWS_DEFAULT_REGION`: AWS region where your sandbox is deployed (e.g., `us-east-1`)

   **Optional Variables (for specific tests):**
   - `SANDBOX_AUTHORIZE_NET_API_LOGIN_ID`: Authorize.net API login ID for payment processing tests
   - `SANDBOX_AUTHORIZE_NET_TRANSACTION_KEY`: Authorize.net transaction key for payment processing tests
   - `CC_TEST_ROLLBACK_STEP_FUNCTION_ARN`: Step function ARN for rollback tests
   - `CC_TEST_RATE_LIMITING_DYNAMO_TABLE_NAME`: DynamoDB table name for rate limiting
   - `CC_TEST_SSN_DYNAMO_TABLE_NAME`: DynamoDB table name for SSN data
   - `CC_TEST_GET_PROVIDER_SSN_LAMBDA_NAME`: Lambda function name for SSN retrieval

3. **Important:** Never commit `smoke_tests_env.json` to version control. It contains sensitive credentials and should be in `.gitignore`.

## Running Smoke Tests

### Running Individual Test Files

Each test file can be run independently from the compact-connect folder:

```bash
# Navigate to the compact-connect directory
cd backend/compact-connect

# Run a specific test file
python3 tests/smoke/purchasing_privileges_smoke_tests.py
python3 tests/smoke/military_affiliation_smoke_tests.py
python3 tests/smoke/query_provider_smoke_tests.py
```

## Special Test Requirements

### Tests Requiring Manual Input

Some tests require manual interaction:

- **`practitioner_email_update_smoke_tests.py`**: Requires you to manually enter email verification codes sent to your email address.

### Tests With Account Requirements

- **`ssn_migration_smoke_tests.py`**: Requires the `CC_TEST_PROVIDER_MOCK_SSN` and `CC_TEST_PROVIDER_ORIGINAL_PROVIDER_ID` env vars set to the SSN the test provider's records are currently stored under, and the `CC_TEST_PROVIDER_USER_BUCKET_NAME` env var set to the provider users S3 bucket name. The full migration test temporarily deletes and then restores the test provider's Cognito account (Cognito account deletion is part of the feature under test), so avoid running other provider-user tests concurrently.

### Tests Creating Test Data

Many tests create temporary test data (staff users, configurations, etc.) and clean it up automatically. However, if a test fails partway through, you may need to manually clean up test data.

## Troubleshooting

### Common Issues

1. **"ResourceNotFoundException" when accessing DynamoDB tables**
   - Verify that your `smoke_tests_env.json` has the correct table names for your sandbox environment
   - Ensure your AWS credentials have permissions to access the tables
   - Check that the tables exist in the specified region

2. **"Failed to authenticate" or Cognito errors**
   - Verify that `CC_TEST_PROVIDER_USER_USERNAME` and `CC_TEST_PROVIDER_USER_PASSWORD` are correct
   - Ensure the provider user exists and is registered in your sandbox environment
   - Check that `security_profile: "VULNERABLE"` is set in your `cdk.context.json`


### Triage Test Failures

If a test fails, you can consider the following steps to triage the cause of the failures:

1. Review CloudWatch logs for Lambda functions that were invoked
2. Check DynamoDB tables directly using the AWS Console or CLI
3. Check Cognito user pools to see if test users were created

## Contributing

When adding new smoke tests:

1. Follow the existing pattern in other test files
2. Use `SmokeTestFailureException` for test failures
3. Include cleanup logic for any test data created
4. Add appropriate docstrings explaining what the test does
5. Update this README with information about your new test if there are any special requirements

## Additional Resources

- See individual test files for specific requirements and usage examples
- Check `smoke_common.py` for shared utilities and helper functions
- Review `config.py` to understand how environment variables are loaded


## CDR credential validation smoke tests

`cdr_validation_smoke_tests.py` uploads a license for each CDR validation outcome (id not uploaded, not found, not valid, valid but details differ, not valid and details differ, plus a valid control), checks the result stored on the license record, and sends each failure email to an address you choose.

It needs the CDR endpoint and token configured, and a Secrets Manager secret holding the CDR test practitioners.

The practitioners are real people, so their ids, names and birthdays live only in AWS Secrets Manager in the sandbox account, never in `smoke_tests_env.json` or anywhere in the repo. The script reads the secret `compact-connect/smoke-tests/<ENVIRONMENT_NAME>/cdr-test-practitioners` (override the name with `CC_TEST_CDR_PRACTITIONERS_SECRET_NAME`). Create it in the AWS console as plaintext JSON:

```json
{
  "notFoundId": "an id CDR has no record of",
  "invalid": {"rdCredId": "...", "givenName": "...", "familyName": "...", "dateOfBirth": "YYYY-MM-DD"},
  "valid": {"rdCredId": "...", "givenName": "...", "familyName": "...", "dateOfBirth": "YYYY-MM-DD"}
}
```

`invalid` is an id CDR reports as not valid and `valid` one it reports as valid. The name and birthday must be what CDR holds for that id. Your AWS credentials need `secretsmanager:GetSecretValue` on the secret. The license upload and the test provider records created from these details are deleted at the end of each case.

```bash
# from backend/dietitian-app
python tests/smoke/cdr_validation_smoke_tests.py --email you@example.com
python tests/smoke/cdr_validation_smoke_tests.py --email you@example.com --cases not_found invalid
```

The state's operations team emails are pointed at your address for the run and restored afterwards. The original list is only put back 30 seconds after the last case, which is usually enough for the emails to be sent to your address. It is a fixed wait, not a check that they were sent: if the listener or email service is running slowly an email can still go to the state's real contacts, so use a state that is only used for testing. The run fails, and says what to do by hand, if the original emails cannot be restored, the app client or staff user cannot be deleted, or a case's provider records cannot be deleted. Ctrl+C during the wait still restores and cleans up. The script checks the stored results itself; check the inbox yourself for the emails.

The `many_licenses` case uploads 60 made-up licenses together without an `rdCredId`. It needs no practitioner details and makes no request to CDR. The email for it should list the first 50 licenses, say that only the first 50 of the 60 are listed, and attach a CSV of all 60 (with their license types). It relies on the listener batching all 60 together, so if you get two smaller emails and no CSV, run `--cases many_licenses` again.
