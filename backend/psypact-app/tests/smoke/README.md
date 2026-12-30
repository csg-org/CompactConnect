# Smoke Tests

This directory contains smoke tests for the Compact Connect API. Smoke tests are end-to-end integration tests that run against a test environment to verify that critical functionality works as expected.

Run them from this directory's entry scripts (`python3 tests/smoke/<file>.py` with the working directory `backend/psypact-app`). Shared bodies that match Cosmetology or Compact Connect live in the assembled `backend/common-python/.assembled/common_smoke_test/` tree. PsyPact-only replacements stay in the entry scripts. `encumbrance_smoke_tests.py` and `home_jurisdiction_change_smoke_tests.py` are PsyPact scripts; the Compact Connect home-jurisdiction copy is not imported yet.

## Overview

Smoke tests validate that key features of the Compact Connect API are working correctly in a test environment. They make real API calls and interact with actual AWS services (DynamoDB, Cognito, etc.) to ensure the system behaves correctly end-to-end.

## Prerequisites

Before running smoke tests, you must complete the following setup:

### 1. Sandbox/Test Environment

You must have access to a deployed sandbox environment of the Compact Connect API. The sandbox should be deployed with the following configuration:

- **Security Profile**: Your `cdk.context.json` file must have `"security_profile": "VULNERABLE"` set. This allows the smoke tests to create users programmatically using the boto3 Cognito client.

### 2. Provider user

Query provider, account recovery, home jurisdiction, investigation, public search, encumbrance, military affiliation, and the application workflow each create a Cognito user and provider records for that run, then delete them. Those scripts do not use a pre-registered practitioner.

`practitioner_email_update_smoke_tests.py` still signs in as the practitioner named by `CC_TEST_PROVIDER_USER_USERNAME` and `CC_TEST_PROVIDER_USER_PASSWORD`.

### 3. AWS Credentials

Log in with an SSO profile that can run the Cognito commands the tests use to create users, including `AdminCreateUser`. A read-only session will fail when a test creates a provider or staff user.

The profile also needs permission to:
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
   - `CC_TEST_PROVIDER_DYNAMO_TABLE_NAME`: DynamoDB table name for provider data
   - `CC_TEST_COMPACT_CONFIGURATION_DYNAMO_TABLE_NAME`: DynamoDB table name for compact configuration
   - `CC_TEST_DATA_EVENT_DYNAMO_TABLE_NAME`: DynamoDB table name for data events
   - `CC_TEST_STAFF_USER_DYNAMO_TABLE_NAME`: DynamoDB table name for staff users
   - `CC_TEST_COGNITO_STAFF_USER_POOL_ID`: Cognito user pool ID for staff users
   - `CC_TEST_COGNITO_STAFF_USER_POOL_CLIENT_ID`: Cognito client ID for staff users
   - `CC_TEST_COGNITO_PROVIDER_USER_POOL_ID`: Cognito user pool ID for provider users
   - `CC_TEST_COGNITO_PROVIDER_USER_POOL_CLIENT_ID`: Cognito client ID for provider users
   - `CC_TEST_PROVIDER_ID`: Only `practitioner_email_update_smoke_tests.py` reads the standing provider id. The other provider scripts replace this for the run.
   - `CC_TEST_PROVIDER_USER_USERNAME`: Email address for `practitioner_email_update_smoke_tests.py`
   - `CC_TEST_PROVIDER_USER_PASSWORD`: Password for that email-update user
   - `ENVIRONMENT_NAME`: Name of your sandbox environment
   - `AWS_DEFAULT_REGION`: AWS region where your sandbox is deployed (e.g., `us-east-1`)

   **Optional Variables (for specific tests):**
   - `SANDBOX_AUTHORIZE_NET_API_LOGIN_ID`: Authorize.net API login ID for payment processing tests
   - `SANDBOX_AUTHORIZE_NET_TRANSACTION_KEY`: Authorize.net transaction key for payment processing tests
   - `CC_TEST_RATE_LIMITING_DYNAMO_TABLE_NAME`: DynamoDB table name for rate limiting
   - `CC_TEST_SSN_DYNAMO_TABLE_NAME`: DynamoDB table name for SSN data
   - `CC_TEST_GET_PROVIDER_SSN_LAMBDA_NAME`: Lambda function name for SSN retrieval
   - `CC_TEST_APPLICATION_TABLE_NAME`: DynamoDB table name for practitioner applications. Required by the expiry scenario.
   - `CC_TEST_APPLICATION_EXPIRY_WAIT_SECONDS`: When set, `application_workflow_smoke_tests.py` runs only the expiry and reopen scenario. Leave it empty to run the caller-driven scenarios instead. The sandbox for the expiry run needs `"sandbox": true` and `application_workflow_lifetime_seconds` shorter than this wait. Do not set that lifetime while running the caller-driven scenarios.

3. **Important:** Never commit `smoke_tests_env.json` to version control. It contains sensitive credentials and should be in `.gitignore`.

### Compact configuration

Provider smoke tests use the compact configuration that is already in the environment. They do not create it. Home jurisdiction, investigation, and encumbrance generate privileges for every live member other than the provider's home state. In the internal test lane those live members are Colorado and Utah.

Set `configuredStates` on the existing compact item. Do not replace the rest of the item. `CC_TEST_COMPACT_CONFIGURATION_DYNAMO_TABLE_NAME` is the table name.

```bash
aws dynamodb update-item \
  --table-name "$CC_TEST_COMPACT_CONFIGURATION_DYNAMO_TABLE_NAME" \
  --key '{"pk":{"S":"psypact#CONFIGURATION"},"sk":{"S":"psypact#CONFIGURATION"}}' \
  --update-expression "SET configuredStates = :states" \
  --expression-attribute-values '{
    ":states": {"L": [
      {"M": {"postalAbbreviation": {"S": "co"}, "isLive": {"BOOL": true}}},
      {"M": {"postalAbbreviation": {"S": "ut"}, "isLive": {"BOOL": true}}}
    ]}
  }'
```

`compact_configuration_smoke_tests.py` only checks the public active-member list. The shared write tests it used to call replace the compact item and a jurisdiction item, and they do not put the previous records back. Do not run those writes in a lane that already has configuration you need to keep. That includes beta, prod, and any shared lane other people are using.

## Running Smoke Tests

### Running Individual Test Files

Each test file can be run independently from the psypact-app folder:

```bash
# Navigate to the psypact-app directory
cd backend/psypact-app

# Run a specific test file
python3 tests/smoke/encumbrance_smoke_tests.py
python3 tests/smoke/investigation_smoke_tests.py
python3 tests/smoke/public_search_smoke_tests.py
python3 tests/smoke/home_jurisdiction_change_smoke_tests.py
python3 tests/smoke/query_provider_smoke_tests.py
python3 tests/smoke/application_workflow_smoke_tests.py
```

## Special Test Requirements

### Tests Requiring Manual Input

Some tests require manual interaction:

- **`practitioner_email_update_smoke_tests.py`**: Requires you to manually enter email verification codes sent to your email address.
- **`account_recovery_smoke_tests.py`**: The wrong-password checks run on their own. The recovery flow after that waits for the recovery email. Run the file directly when you can read that inbox.

### Tests Creating Test Data

Many tests create temporary staff users and provider records and delete those when the run ends. They do not create or clean up compact and jurisdiction configuration records. If a test fails partway through, you may need to manually clean up the staff user or provider it created.

`provider_fixture.py` creates a provider Cognito user for a test email, writes that user's provider, license, and authorization records by calling the PSYPRO migration planner, and deletes the user and that partition when the run ends. Query provider, account recovery, home jurisdiction, investigation, public search, encumbrance, military affiliation, and the application workflow use it. The provider id is the one the migration derives from the email. The fixture will not replace records that are already there.

`application_workflow_smoke_tests.py` uses that fixture. A passing run checks that every execution it started reached Succeeded, except a generation an abort scenario stopped. A failed run stops only this run's still-running executions. The caller-driven run reopens an application after an admin deactivation and after the script aborts its running execution. Each of those stops is run once before reviewers exist and once after section reviews have been saved. After reopen, the same reviewers edit those reviews, and the script checks that the original review objects were updated. It also saves a random yes or no for each version-1 attestation returned on education, conduct history, home state, acknowledgements, and payment, then checks that those answers are still on the same sections.

Every scenario that leaves `started` pays first. The script posts a sandbox nonce to `POST .../applications/{applicationId}/payment`, waits for `staff-review`, and checks `authorizationPayment` for `apit` at $200 with a `transactionId`. The nonce comes from `paymentProcessorPublicFields` on the compact configuration item. Upload sandbox payment credentials before this run. The script does not upload them. `attestation_answers_are_saved` deactivates from `started` and does not pay. Resubmit, staff transition, override, deactivate, and reopen do not charge again.

## Troubleshooting

### Common Issues

1. **"ResourceNotFoundException" when accessing DynamoDB tables**
   - Verify that your `smoke_tests_env.json` has the correct table names for your sandbox environment
   - Ensure your AWS credentials have permissions to access the tables
   - Check that the tables exist in the specified region

2. **"Failed to authenticate" or Cognito errors**
   - For the email-update script, verify that `CC_TEST_PROVIDER_USER_USERNAME` and `CC_TEST_PROVIDER_USER_PASSWORD` are correct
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

