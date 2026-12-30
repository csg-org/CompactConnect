# CompactConnect - Backend developer documentation

## Looking for technical user documentation?
[Find it here](./docs/README.md)

## Introduction

This is an [AWS-CDK](https://aws.amazon.com/cdk/) based project for the backend components of the licensure compact system.

## Table of Contents
- **[Prerequisites](#prerequisites)**
- **[Environment Config](#environment-config)**
- **[Installing Dependencies](#installing-dependencies)**
- **[Local Development](#local-development)**
- **[Tests](#tests)**
- **[Applications](#applications)**
- **[Deployment](#deployment)**
- **[StatSig Feature Flag Setup](#statsig-feature-flag-setup)**
- **[Google reCAPTCHA Setup](#google-recaptcha-setup)**
- **[Decommissioning](#decommissioning)**
- **[More Info](#more-info)**

## Prerequisites
[Back to top](#compact-connect---backend-developer-documentation)

To deploy this app, you will need:
1) Access to an AWS account
2) Python>=3.14 installed on your machine, preferably through a virtual environment management tool like
   [pyenv](https://github.com/pyenv/pyenv), for clean management of virtual environments across multiple Python
   versions.
   > Note: The [purchases lambda](./lambdas/python/purchases) depends on the
   > [Authorize.Net python sdk](https://github.com/AuthorizeNet/sdk-python/issues/164), which is barely maintained at
   > present, and is not yet compatible with Python 3.13. Due to that restriction, we have to hold back the python
   > version of just this lambda package, so that the entire project is not impacted. For local development, this means
   > that, at least for lambdas that use this package, developers will have to have a dedicated python environment, held
   > back at Python 3.12. That environment and its dependencies will have to be maintained separately from those of the
   > rest of the project, which can all share a common virtual environment and common dependencies, without excessive risk of
   > version conflicts.
3) Otherwise, follow the [Prerequisites section](https://cdkworkshop.com/15-prerequisites.html) of the CDK workshop to
   prepare your system to work with AWS-CDK, including a NodeJS install.
4) Follow the steps in the [Installing Dependencies](#installing-dependencies) section.

## Environment Config
[Back to top](#compact-connect---backend-developer-documentation)

The `cdk.json` file tells the CDK Toolkit how to execute your app, including configuration specific to any given target
deployment. You can add local configuration that will be merged into the `cdk.json['context']` values with a
`cdk.context.json` file that you will not check in.

### `ui_domain_name_override`

**Important:** Because the PSYPACT backend is hosted on a different domain than the shared frontend UI application (e.g. the
backend hosted zone is `compact.psypactportal.org` but the UI lives at `app.psypactportal.org`), each
environment's context must include a `ui_domain_name_override` field that specifies the correct UI domain name. Without
this override, the UI domain would be incorrectly derived from the backend's hosted zone (e.g.
`app.compact.psypactportal.org` instead of `app.psypactportal.org`). This value is used for CORS allowed origins,
Cognito callback/logout URLs, and email template links.

Example:
```json
{
  "domain_name": "compact.psypactportal.org",
  "ui_domain_name_override": "app.psypactportal.org"
}
```

Test uses `test.compact.psypactportal.org` and `app.test.psypactportal.org`. Beta uses `beta.compact.psypactportal.org` and `app.beta.psypactportal.org`.

These values are stored in the pipeline deployment account parameters `test-psypact-context`, `beta-psypact-context`, and `prod-psypact-context`. After editing the example context for an environment, push it with `bin/put_ssm_context.sh <environment>` from the deploy account. That replaces `psypact.compactconnect.org` (and its test and beta names) with the `compact.psypactportal.org` zones.

This project is set up like a standard Python project. To use it, create and activate a python virtual environment
using the tools of your choice (`pyenv` and `venv` are common).

Once the virtualenv is activated, you can install the required dependencies.

## Installing Dependencies
[Back to top](#compact-connect---backend-developer-documentation)

Python requirements are pinned in [`requirements.txt`](requirements.txt), including `common-lambdas==0.1.0`. Build the local wheel, then install with `--find-links`:

```
$ bin/prepare_common_lambdas.sh
$ pip install --find-links ../common-python/dist -r requirements.txt
```

`bin/sync_deps.sh` builds that wheel and installs the pin with the other dependencies. When `common-lambdas` is published, stop the local wheel build and `--find-links`. The pin stays `common-lambdas==0.1.0`.

Node.js requirements (for some selected Lambda runtimes) are defined in [`package.json`](./lambdas/nodejs). Install them using `yarn`.

```shell
$ cd lambdas/nodejs
$ yarn install
```

At this point you can now synthesize the CloudFormation template(s) for this code.

```
$ cdk synth
```

For development work there are additional requirements in `requirements-dev.txt` to install with
`pip install -r requirements-dev.txt`.

To add additional dependencies, for example other CDK libraries, just add them to the `requirements.in` file and rerun
`pip-compile requirements.in`, then `pip install -r requirements.txt` command.

### Convenience scripts

To simplify dependency installation in this project, which includes many runtimes with similar dependencies, maintain
the dependency files with two convenience scripts, which manage the file contents for _most_ runtimes (See Note below),
[compile_requirements.sh](./bin/compile_requirements.sh), and installs the defined dependencies,
[sync_deps.sh](./bin/sync_deps.sh).

> Note: Due to its dependency on the Authorize.Net python sdk, the [purchases lambda](./lambdas/python/purchases)
> dependencies have to be maintained separately from the rest of the project. You can update the requirements files for
> that lambda directly with the `pip-compile` command, and install dependencies into your python enviornment dedicated
> to that lambda with the `pip-sync` command.

## Local Development
[Back to top](#compact-connect---backend-developer-documentation)

Local development can be done by editing the python code and `cdk.json`. For development purposes, this is simply a
Python project that can be exercised with local tests. Be sure to install the development requirements:

```
pip install -r requirements-dev.txt
```

Note that this project is a cloud-native app that has many small modular runtimes and integrations. Simulating that
distributed environment locally is not feasible, so the project relies heavily on test-driven development and solid
unit/functional tests to be incorporated in the development workflow. If you want to deploy this app to see how it runs
in the cloud, you can do so by configuring context for your own sandbox AWS account with context variables in
`cdk.context.json` and running the appropriate `cdk deploy` command.

Once the deployment completes, you may want to run a local frontend. To do so, you must [populate a `.env`
file](../../webroot/README.md#environment-variables) with data on certain AWS resources (for example, AWS Cognito auth
domains and client IDs). A quick way to do that is to run `bin/sandbox_fetch_aws_resources.py --as-env` from the
`backend/compact-connect` directory and copy/paste the output into `webroot/.env`. To see more data on your deployment
in human-readable format (for example, DynamoDB table names), run `bin/fetch_aws_resources.py` without any additional
flags.

## Tests
[Back to top](#compact-connect---backend-developer-documentation)

Being a cloud project whose infrastructure is written in Python, establishing tests, using the python `unittest`
library is critical to maintaining reliability and velocity. Be sure that any updates you add are covered
by tests, so we don't introduce bugs or cost time identifying testable bugs after deployment. Note that all
unit/functional tests bundled with this app should be designed to execute with zero requirements for environmental
setup (including environment variables) beyond simply installing the dependencies in `requirements*.txt` files. CDK
tests are defined under the [tests](./tests) directory. Runtime code tests should be similarly bundled within the
lambda folders. Code that is common across all lambdas should be abstracted to a common code asset and tested there, to
reduce duplication and ensure consistency across the app.

To execute the tests, simply run `bin/sync_deps.sh` then `bin/run_tests.sh` from the `backend` directory.

## Documentation
[Back to top](#compact-connect---backend-developer-documentation)

Keeping documentation current is an important part of feature development in this project. If the feature involves a
non-trivial amount of architecture or other technical design, be sure that the design and considerations are captured
in the [design documentation](./docs/design). If any updates are made to the API, be sure to follow these steps to keep
the documentation current:
1) Export a fresh api specification (OAS 3.0) from API Gateway and use it to update
   [the internal Open API Specification JSON file](./docs/internal/api-specification/latest-oas30.json)
   or [the search API specification](./docs/search-internal/api-specification/latest-oas30.json).
2) Run `bin/trim_oas30.py --internal` or `bin/trim_oas30.py --search` to organize and trim the API to include only
   supported API endpoints (and update the script itself, if needed).
3) If you exported the api specification from somewhere other than the CSG Test environment, be sure to set the
   `servers[0].url` entry back to the correct base URL for the CSG Test environment.
4) Use `bin/update_postman_collection.py --internal` or `bin/update_postman_collection.py --search` to update the
   matching Postman collection, based on your new api spec, as appropriate.

## Applications
[Back to top](#compact-connect---backend-developer-documentation)

Practitioner applications run as one Standard Step Functions execution per generation. The state machine is deployed
by `stacks/application_workflow_stack`. `EnterState` writes `status` and the task token together. Staff list
applications by status or by the current actor. The route list and the state diagram are in
[the application workflow design](./docs/design/application-workflow.md).

The execution lifetime is one year. A one-time EventBridge schedule fires shortly before that limit and asks the
running execution to deactivate. A sandbox may shorten that lifetime by setting `application_workflow_lifetime_seconds`
in `cdk.context.json` while `sandbox` is true. Test, beta, and production do not receive that variable, and the
runtime ignores it when `ENVIRONMENT_NAME` is `test`, `beta`, or `prod`.

Alarms on the workflow publish to the environment alarm topic. That topic notifies the compact notification list and
the operations support address configured for the environment. The alarms cover failed, timed-out, and aborted
executions, plus the expiry, callback-delivery, reconciler, and forced-reopen-stop metrics
(`ApplicationExpiryDeactivationFailed`, `ApplicationCallbackDeliveryExhausted`, `ApplicationExecutionBroken`, and
`ApplicationReopenForcedStop`). A caught workflow error stores `internal-error` and then fails the execution, so the
failed-execution alarm fires. Admin deactivation and the one-year expiry store `deactivated` and succeed, so they do
not alarm. Reopen accepts both statuses.

## Deployment
[Back to top](#compact-connect---backend-developer-documentation)

### AWS Service Quota Increases
Before deploying to any environment (sandbox, test, beta, or production), you'll need to request service quota
increases for the following AWS services:

#### 1. Resource Servers Per User Pool (Amazon Cognito)
The Staff Users pool in CompactConnect uses resource servers for every jurisdiction (50+ states/territories). It also
has resource servers for each compact to implement granular permission scopes. As detailed in
[User Architecture documentation](./docs/design/README.md#user-architecture), resource server scopes are defined at
both the jurisdiction level (ie for state administrators) and the compact level (ie for compact administrators),
allowing for fine-grained access control tailored to each entity's specific needs.

**Required Steps:**
1. Visit the [AWS Service Quotas console](https://console.aws.amazon.com/servicequotas/home) in each AWS account you'll be deploying to
2. Search for "Amazon Cognito User Pools"
3. Find "Resource servers per user pool" (default value is 25)
4. Request an increase to at least 100 resource servers per user pool
5. Wait for AWS to approve the increase before attempting deployment

This increase gives sufficient capacity for all jurisdictions (50+ states/territories) plus all compacts, with room for
future expansion.

#### 2. Concurrent Executions (AWS Lambda)
CompactConnect uses numerous Lambda functions to power its backend services. By default, new AWS accounts have a very
low concurrent execution limit.

**Required Steps:**
1. Visit the [AWS Service Quotas console](https://console.aws.amazon.com/servicequotas/home) in each AWS account you'll be deploying to
2. Search for "AWS Lambda"
3. Find "Concurrent executions" (default value is 10 for new accounts)
4. Request an increase to at least 1,000 concurrent executions
5. Wait for AWS to approve the increase before attempting deployment

This increase ensures that your Lambda functions can scale appropriately during periods of high traffic without throttling.

### First deploy to a Sandbox environment
The very first deploy to a new environment (like your personal sandbox account) requires a few steps to fully set up
its environment. Sandbox setup differs from pipeline and tag deploys:

- Sandbox uses local `cdk.context.json` and `cdk deploy 'Sandbox/*'`. It does not push `psypact-test-*` or
  `psypact-prod-*` tags and does not deploy pipeline stacks.
- Sandbox uses its own StatSig project. Test, beta, and prod share one StatSig project.
- Create the sandbox StatSig and reCAPTCHA secrets in the sandbox account before the first `cdk deploy`.
- Optional sandbox context such as `disable_opensearch_deploy` belongs in local `cdk.context.json`. Pipeline environments
  keep OpenSearch on.

1) *Optional:* Create a new Route53 HostedZone in your AWS sandbox account for the DNS domain name you want to use for
   your app. See [About Route53 Hosted Zones](#about-route53-hosted-zones) for more. Note: Without this step, you will
   not be able to log in to the UI hosted in CloudFront. The Oauth2 authentication process requires a predictable
   callback url to be pre-configured, which the domain name provides. You can still run a local UI against this app,
   so long as you leave the `allow_local_ui` context value set to `true` and remove the `domain_name` param in your
   environment's context.
2) *Optional if testing SES email notifications with custom domain:* By default, AWS does not allow sending emails to
   unverified email
   addresses. If you need to test SES email notifications and do not want to request AWS to remove your account from
   the SES sandbox, you will need to set up a verified SES email identity for each address you want to send emails to.
   See [Creating an email address identity](https://docs.aws.amazon.com/ses/latest/dg/creating-identities.html#verify-email-addresses-procedure). Alternatively, you can request AWS to remove your account
   from the SES sandbox, which will allow you to send emails to addresses that are not verified. See
   [SES Sandbox](https://docs.aws.amazon.com/ses/latest/dg/request-production-access.html).
   If you do not specify the `domain_name` field in your environment context, cognito will use its default email
   configuration.
   See [Default User Pool Email Settings](https://docs.aws.amazon.com/cognito/latest/developerguide/user-pool-email.html#user-pool-email-default)
3) Copy [cdk.context.sandbox-example.json](./cdk.context.sandbox-example.json) to `cdk.context.json`.
4) At the top level of the JSON structure update the `"environment_name"` field to your own name.
5) Update the environment entry under `ssm_context.environments` to your own name and your own AWS sandbox account id
   (which you can find by following
   [these instructions](https://docs.aws.amazon.com/accounts/latest/reference/manage-acct-identifiers.html#FindAccountId)),
   and domain name, if you set one up. **If you opted not to create a HostedZone, remove the `domain_name` field.**
   The key under `environments` must match the value you put under `environment_name`.
   To skip the OpenSearch domain, staff search API, and public provider query route, set `"disable_opensearch_deploy": true`
   at the top level of `cdk.context.json`. Omit the key, or set it to `false`, to deploy OpenSearch.
6) Configure your aws cli to authenticate against your own account. There are several ways to do this based on the
   type of authentication you use to login to your account. See the [AWS CLI Configuration Guide](https://docs.aws.amazon.com/cli/latest/userguide/getting-started-quickstart.html).
7) Complete the [sandbox StatSig Feature Flag Setup](#sandbox-statsig-setup) steps for your sandbox environment.
8) Complete the [Google reCAPTCHA Setup](#google-recaptcha-setup) steps for your sandbox environment.
9) Run `cdk bootstrap` to add some base CDK support infrastructure to your AWS account. See
   [Custom bootstrap stack](#custom-bootstrap-stack) below for optional custom stack deployment.
10) Run `cdk deploy 'Sandbox/*'` to get the initial backend stack resources deployed.
11) After the backend is deployed, configure compact fees and upload Authorize.net credentials.
    See [Uploading Authorize.net API Keys](./docs/onboarding/JURISDICTION_COMPACT_ONBOARDING.md#uploading-authorizenet-api-keys).
    That request creates
    `compact-connect/env/{environment_name}/compact/psypact/credentials/payment-processor`.
12)*Optional:* If you have a domain name configured for your sandbox environment, once the backend stacks have
    successfully deployed, you can deploy the frontend UI app as well. See the
    [UI app for details](../compact-connect-ui-app/README.md).

### Subsequent sandbox deploys:
For any future deploys, everything is set up so a simple `cdk deploy 'Sandbox/*'` should update all your infrastructure
to reflect the changes in your code. Full deployment steps are:
1) Make sure your python environment is active.
2) Run `bin/sync_deps.sh` from `backend/` to ensure you have the latest requirements installed.
3) Configure your aws cli to authenticate against your own account.
4) Run `cdk deploy 'Sandbox/*'` to deploy the app to your AWS account.

### Custom bootstrap stack

The pipelined environments leverage a custom bootstrap stack, which includes cross-account trusts to the deploy account
as well as a permissions boundary around the CloudFormation execution role. If new AWS services are added to the app
architecture, that permissions boundary will need to be updated to allow access to the new service. See the
[multi-account documentation](../multi-account/README.md#bootstrap-the-application-accounts) for details on how to
deploy the custom bootstrap stack. If you want to test the bootstrap stack customizations in your sandbox, for example,
to make sure the new resources you are creating in your sandbox won't be blocked by the CloudFormation execution role's
permission boundary, you can deploy the custom stack to a sandbox account for testing, using the same steps.

### Verifying SES configuration for Cognito User Notifications
If your account is in the SES sandbox, the simplest way to verify that SES is integrated with your cognito user pool is
to first go the AWS SES console and create an SES verified email identity for the email address you want to send a test
message to, See [Creating an email address identity](https://docs.aws.amazon.com/ses/latest/dg/creating-identities.html#verify-email-addresses-procedure).

Once you have verified your email address, go to the AWS Cognito console and find your user pool. From there, you have
the option to create a new user using your verified email address, and select the option to send an email invite. Once
you create the user, you should receive an email notification from Cognito, and you can verify that
the FROM address is using your custom domain. The DMARC authentication will reject any emails from your domain that are
not properly configured using SPF and DKIM, so if you get the email notification from Cognito, you've verified that the
authentication is working as expected.

### First deploy to the production environment
The production environment requires a few steps to fully set up before deploys can be automated. Refer to the
[README.md](../multi-account/README.md) for details on setting up a full multi-account architecture environment. Once
that is done, perform the following steps to deploy the CI/CD pipelines into the appropriate AWS account:
- Complete the [StatSig Feature Flag Setup](#statsig-feature-flag-setup) steps for each environment you will be deploying to (test, beta, prod).
- (PENDING - not sure if we need recaptcha for Psypact) -Complete the [Google reCAPTCHA Setup](#google-recaptcha-setup) steps for each environment you will be deploying to (test, beta, prod).
  Use the appropriate domain name for the environment (ie `app.test.compactconnect.org` for test environment,
  `app.beta.compactconnect.org` for beta environment, `app.compactconnect.org` for production). For the production
  environment, make sure to complete the billing setup steps as well.
- Have someone with suitable permissions in the GitHub organization that hosts this code navigate to the AWS Console
  for the Deploy account, go to the
  [AWS CodeStar Connections](https://us-east-1.console.aws.amazon.com/codesuite/settings/connections) page and create a
  connection that grants AWS permission to receive GitHub events. Note the ARN of the resulting connection for
  the next step.
- Create a new Route53 hosted zone for the domain name you plan to use for the app in each of the production, beta, and
  test AWS accounts. See [About Route53 hosted zones](#about-route53-hosted-zones) below for more detail.
- With the [aws-cli](https://docs.aws.amazon.com/cli/latest/userguide/getting-started-install.html), set up your local machine to authenticate against the Deploy account as an administrator.
- For every environment, copy the appropriate example context file (`cdk.context.deploy-example.json` for the `Deploy`
  account, `cdk.context.test-example.json` for the `Test` account, `cdk.context.beta-example.json` for the `Beta`
  account, or `cdk.context.prod-example.json` for the `Prod` account) to `cdk.context.json` and update the values to
  match your respective accounts and other identifiers, including the code star connection you just created to match
  the identifiers for your actual accounts and resources. You will then need to run the
  `bin/put_ssm_context.sh <environment>` script to push relevant content from your `cdk.context.json` script into an
  SSM Parameter in your Deploy account. Replace `<environment>` with the target environment. For example, to set up for
  the test environment: `bin/put_ssm_context.sh test`.
  For example, to set up for the test environment: `bin/put_ssm_context.sh test`.
  - Note - you'll need to add a prefix to the `app_name` value if you are deploying your environments across multiple AWS 
  organizations, to prevent domain name conflicts, which are built from `app_name`.
- Optional: If a Slack integration is desired for operational support, have someone with permission to install Slack
  apps in your workspace and Admin access to each of the Test, Beta, Prod, and Deploy accounts log into each AWS account
  and go to the Chatbot service. Select 'Slack' under the **Configure a chat client** box and click **Configure
  client**, then follow the Slack authorization prompts. This will authorize AWS to integrate with the channels you
  identify in your `cdk.context.json` file. For each Slack channel you want to integrate, be sure to invite your new
  AWS app to those channels. Update the `notifications.slack` sections of the `cdk.context.json` file with the details
  for your Slack workspace and channels.
  If you opt not to integrate with Slack, remove the `slack` fields from the file.
- Set cli-environment variables `CDK_DEFAULT_ACCOUNT` and `CDK_DEFAULT_REGION` to your deployment account id and
  `us-east-1`, respectively.
- For each environment (test, beta, prod):
  - bootstrap the environment account with the default template:
    ```
    cdk bootstrap --trust $deploy_account --cloudformation-execution-policies 'arn:aws:iam::aws:policy/AdministratorAccess'
    ```
  - deploy the backend pipeline stacks (note: you will need to approve the
  permission change requests for each stack deployment in the terminal):
    ```
    cdk deploy --context action=bootstrapDeploy TestBackendPsypact BetaBackendPsypact ProdBackendPsypact
    ```
    
### Manually deploy each environment from your local CLI

- Setup the pipeline stacks
  - Configure your terminal to use the credentials for the deploy account
  - Set cli-environment variables `CDK_DEFAULT_ACCOUNT` and `CDK_DEFAULT_REGION` to your deploy account id and `us-east-1`, respectively.

- To get the application stood up for the first time, manually use cdk to deploy the app into the environment account for each environment account (test, beta, and prod):
  - `cd lambdas/nodejs` and run `yarn install --ignore-engines`
  - `cd ../..`
  - While authenticated into the deploy account, synthesize the application:
    ```
    # For Test environment:
    cdk synth --context pipelineStack=TestBackendPsypact --context action=pipelineSynth

    # For Beta environment (after **deploying** the test app):
    cdk synth --context pipelineStack=BetaBackendPsypact --context action=pipelineSynth

    # For Prod environment (after **deploying** the beta app):
    cdk synth --context pipelineStack=ProdBackendPsypact --context action=pipelineSynth
    ```
  - Authenticate into the environment account and deploy the synthesized application:
    ```sh
    cd cdk.out

    # For Test environment:
    cdk deploy --app . --no-rollback --require-approval never 'TestBackendPsypact/Test/*'

    # For Beta environment (after deploying the test app):
    cdk deploy --app . --no-rollback --require-approval never 'BetaBackendPsypact/Beta/*'

    # For Prod environment (after deploying the beta app):
    cdk deploy --app . --no-rollback --require-approval never 'ProdBackendPsypact/Prod/*'
  - Restrict the environment account's bootstrap role access to the pipeline's cross-account role by deploying the
    [custom bootstrap stack](#custom-bootstrap-stack). Note that, if a new account needs to be setup/deployed to, you will 
    need to undo this bootstrap so you can deploy from your CLI

- Request AWS to remove your account from the SES sandbox and wait for them to complete this request.
  See [SES Sandbox](https://docs.aws.amazon.com/ses/latest/dg/request-production-access.html). Note that this must be
  done _after_ first deploy of the application to each application account, as they require SES to be configured
  before they will process the support request.

### Bootstrap the secondary accounts
See backend/multi-account/backups/README for instructions on setting up the secondary accounts and backup resources.

### Subsequent production deploys

Once the pipelines are established with the above steps, deployments will be automatically handled:

- Tags pushed with the pattern, `psypact-test-*` will trigger the backend `test` pipeline to deploy
- Tags pushed with the pattern, `psypact-prod-*` will trigger the backend `beta` and `prod` pipelines to deploy

> *Note:* The frontend app has dependencies on the backend, in the form of parameters like
> S3 bucket urls, cognito domains, etc. If those change, you will need to explicitly plan
> the deploys so that the backend completes before the frontend starts to resolve the dependency.
>
> Currently, we include a [GitHub Action](../../.github/workflows/auto-tag-test-deployments.yml) that automatically
> tags all pushed commits to `main` with a `psypact-test-*` and `ui-test-*` tag. Because there is no coordination between
> pipelines for these, now independent, services, they go out in parallel to the `test` environment. If these
> cross-app dependencies change, you will need to manually create an additional `ui-test-*` tag after the backend
> deploy completes, to resolve the cross-app dependencies.


## Frontend Configuration Synchronization
[Back to top](#compact-connect---backend-developer-documentation)

The psypact backend application creates SSM parameters containing frontend configuration values (Cognito domains, API endpoints, etc.) that the frontend application needs during deployment. Since the frontend deploys from a different AWS account (the pipeline/deployment account), these SSM parameters must be **manually copied** to the frontend account whenever they are created **or updated**.

Moving the backend onto `compact.psypactportal.org` changes the staff and licensee Cognito domains. After that backend deploy finishes, and before the frontend deploy, copy both parameters below into the matching frontend account. Copy the persistent-stack parameter when `ui_domain_name_override` changes, because that parameter also carries the UI host. The test pipelines do not wait on each other, so push a `ui-test-*` tag after the backend deploy completes.

There are **two** parameters to copy, and the frontend deployment fails unless both are present:

| Parameter | Created by | Contains |
| --- | --- | --- |
| `/app/psypact/deployment/persistent-stack/frontend_app_configuration` | Persistent stack | Staff Cognito domain and client id, UI/API/search API domain names, and the provider users bucket name |
| `/app/psypact/deployment/provider-users-stack/frontend_app_configuration` | Provider users stack | Provider (licensee) Cognito domain and client id |

Repeat the process below for each parameter.

> **Note:** If you do not have access to the frontend/pipeline account, coordinate with a JCC AWS administrator who has access to perform the copy operation. You can provide them with the parameter values from Step 1 below.

### Synchronization Process

**Step 1: Get the parameter values from the psypact account**

```bash
# Authenticate your cli credentials for the respective psypact account

# Get the persistent stack parameter value
PERSISTENT_VALUE=$(aws ssm get-parameter \
  --name /app/psypact/deployment/persistent-stack/frontend_app_configuration \
  --query 'Parameter.Value' \
  --output text \
  --profile <your psypact account profile>)

# Get the provider users stack parameter value
PROVIDER_USERS_VALUE=$(aws ssm get-parameter \
  --name /app/psypact/deployment/provider-users-stack/frontend_app_configuration \
  --query 'Parameter.Value' \
  --output text \
  --profile <your psypact account profile>)
```

**Step 2: Copy the parameters to the frontend/pipeline account**

```bash
# Set your cli credentials to the respective frontend account
# Create/update the parameters in the frontend account
aws ssm put-parameter \
  --name /app/psypact/deployment/persistent-stack/frontend_app_configuration \
  --value "$PERSISTENT_VALUE" \
  --type String \
  --overwrite \
  --profile <your JCC account profile>

aws ssm put-parameter \
  --name /app/psypact/deployment/provider-users-stack/frontend_app_configuration \
  --value "$PROVIDER_USERS_VALUE" \
  --type String \
  --overwrite \
  --profile <your JCC account profile>
```

If you do not have access to the frontend account, provide both values from Step 1 to a JCC AWS administrator who can perform this step on your behalf.

**Step 3: Verify the copies**

```bash
# Verify both parameters exist in the frontend account
aws ssm get-parameter \
  --name /app/psypact/deployment/persistent-stack/frontend_app_configuration \
  --profile <your JCC account profile>

aws ssm get-parameter \
  --name /app/psypact/deployment/provider-users-stack/frontend_app_configuration \
  --profile <your JCC account profile>
```


## StatSig Feature Flag Setup
[Back to top](#compact-connect---backend-developer-documentation)

The feature flag system uses StatSig to manage feature flags across environments. Test, beta, and prod share one
StatSig project. Each of those environments stores its own AWS secret. Sandbox uses a separate StatSig project.

The app maps environment names to StatSig tiers:

- `test` uses `development`
- `beta` uses `staging`
- `prod` uses `production`
- Any other environment name, including a sandbox name, uses `development`

The first deploy of an environment adds `{environment}-rule` to each shared gate. Later deploys leave those rules
unchanged.

### Test, beta, and prod StatSig setup

1. **Create a StatSig Account**
   - Visit [StatSig](https://console.statsig.com/) and create an account
   - Create one project for this compact
   - Use that project for test, beta, and prod

2. **Generate API Keys**
   - Navigate to the [API Keys section](https://console.statsig.com/) of the StatSig console
   - Create one Console API key for the project
   - Create a distinct Server Secret Key for each of test, beta, and prod
   - A Client API Key is optional for this backend setup

3. **Store Credentials in AWS Secrets Manager**
   - For each environment (test, beta, prod), create a secret in that environment account with the following naming
     pattern:
     ```
     compact-connect/env/{environment_name}/statsig/credentials
     ```
   - Put the same project `consoleKey` in each of those secrets
   - Put that environment's `serverKey` in the matching secret
   - The secret value should be a JSON object with the following structure:
     ```json
     {
       "serverKey": "<your_server_secret_key>",
       "consoleKey": "<your_console_api_key>"
     }
     ```
   - You can create the secret for each environment account by logging into the respective environment account and
     using the AWS CLI:
     ```bash
     aws secretsmanager create-secret \
       --name "compact-connect/env/{test | beta | prod}/statsig/credentials" \
       --secret-string '{"serverKey": "<your_server_secret_key>", "consoleKey": "<your_console_api_key>"}'
     ```

### Sandbox StatSig setup

Sandbox evaluates flags in the StatSig `development` tier, the same tier as test. A sandbox that reuses the test,
beta, and prod project can read the test `development` rules. Deploy also uses the project-wide Console API key, so a
shared project would update the shared gates.

1. Create a separate StatSig project for the sandbox.
2. Generate that project's Console API key and Server Secret Key.
3. Store them in the sandbox account:
   ```
   compact-connect/env/{sandbox_environment_name}/statsig/credentials
   ```
4. Use the same JSON shape as test, beta, and prod.
5. Do not copy test, beta, or prod StatSig keys into the sandbox secret.



## Google reCAPTCHA Setup
[Back to top](#compact-connect---backend-developer-documentation)

The practitioner registration endpoint uses Google reCAPTCHA to prevent abuse. Follow these steps to set up reCAPTCHA
for your environment:

1. Visit https://www.google.com/recaptcha/
2. Go to "v3 Admin Console"
   - If needed, enter your Google account credentials
3. Create a site
   - Recaptcha type is v3 (score based)
   - Domain will be the frontend browser domain for the environment ('localhost' for local development)
   - Google Cloud Platform may require a project name
   - Submit
4. Open the Settings for the new site
   - The Site Key (Public) will need to be set in the cdk.context.json for the appropriate environment under the field
     named `recaptcha_public_key` for deployments, or in your local `.env` file of the webroot folder (if running the
     app locally)
   - The Secret Key (Private) will need to be manually stored in the AWS account in secrets manager, using the
     following secret name:
     `compact-connect/env/{value of 'environment_name' in cdk.context.json}/recaptcha/token`
   The value of the secret key should be in the following format:
   ```
   {
     "token": "<value of private Secret Key from Google reCAPTCHA>"
   }
   ```
   You can run the following aws cli command to create the secret (make sure you are logged in to the same AWS account
   you want to store the secret in, under the us-east-1 region):
   ```
   aws secretsmanager create-secret --name compact-connect/env/{value of 'environment_name' in cdk.context.json}/recaptcha/token --secret-string '{"token": "<value of private Secret Key from Google reCAPTCHA>"}'
   ```

For Production environments, additional billing setup is required:
1. In the Settings for a reCAPTCHA site, click "View in Cloud Console"
2. From the main nav, go to Billing
3. If you have an existing billing account, you may link it. Otherwise, you can create a New Billing account, where you
   will add payment information
4. More info on Google Recaptcha billing: https://cloud.google.com/recaptcha/docs/billing-information

### Useful commands

* `cdk ls`          list all stacks in the app
* `cdk synth`       emits the synthesized CloudFormation template
* `cdk deploy`      deploy this stack to your default AWS account/region
* `cdk diff`        compare deployed stack with current state
* `cdk docs`        open CDK documentation

## Decommissioning
[Back to top](#compact-connect---backend-developer-documentation)

You can tear down resources associated with any of the CloudFormation stacks for this application with
`cdk destroy <stack-name>`. Most persistent resources with data remain in the Persistent stack, so you can freely
destroy the others without losing users or data. If you wish to destroy the Persistent stack as well, be aware that
some resources may be left behind as CloudFormation is designed to err on the side of orphaning resources over data
loss. You can identify any resources that weren't destroyed by watching the stack deletion from the AWS CloudFormation
Console, then looking at the resources after its delete is complete, to look for any with a `Delete Skipped` status.

## About Route53 hosted zones

A Hosted Zone in Route53 represents a collection of DNS records for a particular domain and its subdomains, managed
together. See the [Route53 FAQs for more](https://aws.amazon.com/route53/faqs/). When creating a hosted zone, you have
to also configure the domain name registrar (be it AWS or some other vendor) to point to the name servers associated
with your hosted zone, before the records in the zone will have any effect. When deploying this app, creating a hosted
zone in the AWS account for the UI and API domains is part of the environment setup. If you use the common approach
of having your test environments be a subdomain of your production environments (i.e. `compactconnect.org` for prod
and `test.compactconnect.org` for test), you need to delegate nameserver authority from your production hosted zone
(`compactconnect.org` in this example) to your test account's hosted zone (`test.compactconnect.org`). To do this, you
need to create your production hosted zone (`compactconnect.org`) in your production account first, then create your
test hosted zone (`test.compactconnect.org`) in your test account second, then delegate name server authority to your
test subdomain. To do this, find the NS record associated with your test hosted zone and copy its value, which should
look something like:
```text
ns-1.awsdns-19.co.uk.
ns-2.awsdns-18.com.
ns-5.awsdns-15.net.
ns-6.awsdns-16.org.
```

Copy those name server values and, back in your production hosted zone, create a new NS record that matches the test
one, with the same value (i.e. Record Name: `test.compactconnect.org`, Type: `NS`, Value: `<same as above>`). Once that
is done, your test hosted zone is ready for use by the app. You will need to perform this action for your beta
environment as well, should you choose to deploy one.

> [!WARNING]
> Additionally, If you are setting up a Route53 HostedZone, you need to add an A record at your environment's HostedZone's
> base domain (i.e. `compactconnect.org` for prod and `test.compactconnect.org` for test) if there is not one already
> there. The target of the A record is actually not important, we simply need an A record at the base domain to
> prove that we own it. This is necessary to create auth subdomains for the user pools. We have been pointing the A record
> at the ip of compactconnect.org, which can be obtained by running the command `dig compactconnect.org +short`

### Setting up psypactportal.org

PSYPACT uses `psypactportal.org` for the frontend and `compact.psypactportal.org` for the backend. The current test, beta, and production zones already exist. The steps below are what a person creates by hand for a new environment. CDK creates `api.`, `state-api.`, `search.`, `staff-auth.`, `licensee-auth.`, and the SES DKIM, SPF, and DMARC records. Do not create those by hand.

1. **Delegate `psypactportal.org` at the registrar.** The domain is registered outside Route 53. Create a public hosted zone named `psypactportal.org`, copy its four NS record values, and set those as the domain's name servers at the registrar. Confirm with `dig psypactportal.org NS +short`.
2. **Create the UI environment zones** `test.psypactportal.org` and `beta.psypactportal.org` in their accounts. Delegate each with an NS record on `psypactportal.org`, using the same NS copy described above for `test.compactconnect.org`. The UI hosts are `app.psypactportal.org`, `app.test.psypactportal.org`, and `app.beta.psypactportal.org`. Do not add an apex A record on `psypactportal.org` for the app hostname. That name is `app`, not the zone apex.
3. **Create the backend zones** in each PSYPACT backend account: `compact.psypactportal.org` in production, `test.compact.psypactportal.org` in test, and `beta.compact.psypactportal.org` in beta. Delegate `test` and `beta` with NS records on `compact.psypactportal.org`.
4. **Add an apex A record on each backend zone** if one is not already there, before the deploy that creates Cognito custom domains. Cognito checks the parent of `staff-auth.{zone}` and `licensee-auth.{zone}` when those domains are created. The address does not matter. Skip this when the record already exists.
5. **Certificate validation and the `app` alias.** When the zone that holds the app hostname is in the frontend account, the frontend stack writes the validation record and the `app` alias. Do not create those by hand.

## More Info
[Back to top](#compact-connect---backend-developer-documentation)

- [cdk-workshop](https://cdkworkshop.com/): If you are new to CDK, I highly recommend you go through the CDK Workshop for a quick
  introduction to the technology and its concepts before getting too deep into any particular project.
