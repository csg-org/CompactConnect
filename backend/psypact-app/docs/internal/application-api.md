# Application API for frontend integration

Use this guide to call the practitioner and staff application routes on the deployed PsyPACT API. Field-level schemas are in [`api-specification/latest-oas30.json`](api-specification/latest-oas30.json), spec version `2026-12-16T23:16:01Z`. Screen-level notes are in [`application-ui.md`](application-ui.md). Which shared features were copied, and from where, is in [`preserved-features.md`](../preserved-features.md).

Call the internal test API at `https://api.test.psypact.jcc.iaapi.io`. The OpenAPI `servers` entry is `https://api.test.compact.psypactportal.org`. `compact` is `psypact` on every application route.

Send `Authorization: Bearer <access token>`.

- Practitioner application routes use the provider-user token.
- Staff application routes use a staff token with the `psypact/admin` scope. A jurisdiction admin token (`{state}/psypact.admin`) is rejected.
- `POST /v1/provider-users/registration` is public.

A version or state conflict returns HTTP 409 with `{ "message": "..." }`. A validation or card failure returns HTTP 400 with `{ "message": "..." }`. A missing application returns HTTP 404. A burst of public registration calls from one IP can return HTTP 429.

## Register, then sign in

`POST /v1/provider-users/registration`

```json
{
  "givenName": "Ada",
  "familyName": "Lovelace",
  "email": "practitioner@example.com",
  "token": "<reCAPTCHA v3 token>"
}
```

`givenName` and `familyName` are required, 1–100 characters. `email` is required. `token` is the reCAPTCHA v3 token. A failed reCAPTCHA check returns HTTP 403 with `{ "message": "Access denied" }`.

The response is HTTP 200 with `{ "message": "request processed" }` when the address is new, when Cognito resends the temporary password, and when an account already exists. Cognito emails a temporary password. The user changes it on first login, then calls the application routes with the provider-user access token.

This is not the Compact Connect registration body. Compact Connect `POST /v1/provider-users/registration` matches an existing license. That body also requires `compact`, `jurisdiction`, `licenseType`, `dob`, and `partialSocial`. PsyPACT does not accept those fields. The provider id is derived from the email, which is the same id migration writes, so licenses and authorizations already stored under that id belong to the account after login. Names are stored on `givenName` and `familyName`. They are not used to find the provider. A new address stores a provider shell. An existing provider, including a migrated one, has its stored names replaced. A resend or an already-registered address does not change stored names.

## Practitioner flow

All practitioner application routes are under `/v1/compacts/psypact/provider-users/applications`. A practitioner only sees their own applications.

| Method | Path | When to call it | Success |
| --- | --- | --- | --- |
| GET | `/v1/compacts/psypact/provider-users/applications/configuration` | Load fees and Accept.js fields | 200 configuration |
| GET | `/v1/compacts/psypact/provider-users/applications` | Load the caller's applications | 200 list |
| POST | `/v1/compacts/psypact/provider-users/applications` | Start an application | 200 or 202 |
| GET | `.../applications/{applicationId}` | Read one application, and poll after a 202 | 200 application |
| PATCH | `.../applications/{applicationId}` | Save changed sections | 200 application |
| POST | `.../applications/{applicationId}/documents` | Store keys and request presigned uploads for one section | 200 upload targets |
| DELETE | `.../applications/{applicationId}/documents/{documentId}` | Remove one stored file | 200 application |
| POST | `.../applications/{applicationId}/payment` | Charge the fee and leave `started` | 200 or 202 |
| POST | `.../applications/{applicationId}/submit` | Do not call this | 400 |
| POST | `.../applications/{applicationId}/resubmit` | Send the application back after staff requested changes | 200 or 202 |

### Create

```json
{ "types": ["apit"], "isRenewal": false }
```

`types` is a non-empty list of `apit`, `tap`, or both. `isRenewal` is required. The fee is not in this body. The server prices the types when the practitioner pays.

List query parameters are `pageSize` (1–100, default 100) and `lastKey`. The response is `{ "items": [ <application>, ... ], "pagination": { "pageSize", "prevLastKey", "lastKey" } }`. Each item is the full practitioner application. Pass `pagination.lastKey` back as `lastKey`. Results are ordered by application id.

### Save the form

`PATCH` while `stateName` is `Started` or one of the three `AwaitingApplicantFrom*` nodes. Send only the sections that changed. Section names are `personalInformation`, `licenseHistory`, `education`, `conductHistory`, `homeState`, `acknowledgements`, and `payment`.

An omitted section is left unchanged. An included empty object replaces that section. Omit a field inside a section to leave it, and send the field to replace it. A property the section schema does not define returns a validation error, and the stored section stays as it was.

`payment` on this request is the fee acknowledgement, not the card charge. It holds an `attestations` array. Education, conduct history, home state, acknowledgements, and payment use the same array shape: `{ "attestationId", "text", "version", "value" }`. `version` is an integer. `value` is `null` until the practitioner answers, then `true` or `false`. Send `attestationId` and `value` to save an answer. The stored text and version stay the ones copied when the application was created.

### Upload a file

Call this while `stateName` is `Started` or an `AwaitingApplicantFrom*` node. The call stores the S3 key on the section and returns the upload form. The browser then posts the bytes to S3. `GET` of `downloadUri` succeeds after that post.

`POST .../applications/{applicationId}/documents` with `{ "section", "fileNames" }`. `section` is `conductHistory`, `education`, or `homeState`. Home state also requires `applicationType` of `apit` or `tap`. Create writes an entry for each type on the application, so those types can be used immediately. A type that was not created with the application has to be saved first. Send 1–10 names. Each name is at most 150 characters, contains no `/` or `\`, and ends in `pdf`, `jpg`, `jpeg`, `png`, or `docx`.

```json
{ "section": "conductHistory", "fileNames": ["explanation.pdf"] }
```

The response is `{ "documents": [ { "documentId", "filename", "s3Key", "upload": { "url", "fields" } } ] }`, in `fileNames` order. Use `upload.url` within 10 minutes. `POST` the file to `upload.url` as `multipart/form-data`. Copy every `upload.fields` entry onto the form, then append the file as the last part, named `file`. Success is HTTP 204. The file must be 1 byte through 10 MB.

The stored fields are `conductHistory.documents` (next to `notes`), `education.transcripts`, and `homeState.applicationTypes[].militaryDocuments`. Each section holds at most 10 files, including a request whose bytes have not arrived yet. Home state counts military documents across application types. A form `PATCH` does not change these lists. `DELETE .../documents/{documentId}` removes one file and its object. Removing a home-state application type that still has military documents, including by replacing that section with an empty object, returns HTTP 400.

A read returns `{ "documentId", "filename", "downloadUri" }`. `downloadUri` is a new link on each practitioner or staff GET of the application and expires after 2 hours. The practitioner list includes it. The staff list does not.

HTTP 400 means a bad name, a missing home-state type, an application that cannot be edited, or more than 10 files. HTTP 403 means another provider's application. HTTP 404 means the application or document is missing. HTTP 409 means the section changed during the save.

Do not send `authorizationPayment`, `status`, or `stateName` on `PATCH`.

### Load fees and Accept.js fields

`GET /v1/compacts/{compact}/provider-users/applications/configuration` is how the payment form learns the fee and the Accept.js fields. The provider token must belong to that compact. The response is:

```json
{
  "applicationFees": [
    { "applicationType": "apit", "amount": 200 },
    { "applicationType": "tap", "amount": 125 }
  ],
  "isSandbox": true,
  "paymentProcessorPublicFields": {
    "apiLoginId": "<API login ID>",
    "publicClientKey": "<public client key>"
  }
}
```

`amount` is a number, and it is the fee `POST .../payment` charges for that type. `isRenewal` does not change the price, so there are no renewal rows. `isSandbox` is true outside production. Pass `apiLoginId` and `publicClientKey` to Accept.js. The transaction key is not in this response.

A compact administrator stores those public fields by uploading credentials. That upload is described in [Uploading Authorize.net API Keys](../onboarding/JURISDICTION_COMPACT_ONBOARDING.md#uploading-authorizenet-api-keys). Until that upload has run, this route returns an error: `Sandbox payment credentials have to be uploaded first.`

### Pay and leave started

`POST .../applications/{applicationId}/payment` is the first move into staff review. Call it only while `status` is `started`.

```json
{
  "requestId": "<uuid>",
  "orderInformation": {
    "opaqueData": {
      "dataDescriptor": "COMMON.ACCEPT.INAPP.PAYMENT",
      "dataValue": "<Accept.js nonce>"
    }
  }
}
```

`requestId` is optional. Generate a UUID and send that same id if you retry this call. The card number never comes to this API. `opaqueData` is the Accept.js nonce (`dataDescriptor` and `dataValue`).

The server prices the application:

| `types` | Fee |
| --- | --- |
| `apit` | $200.00 |
| `tap` | $125.00 |
| both | $325.00 |

A type listed in `paymentCompensated` is omitted. The client does not send `paymentCompensated`. Read it from the application. When every selected type is compensated, omit `orderInformation`. The server still submits the application. The receipt then has no `transactionId`, and `amount` is `0.00`.

When a fee is due and `orderInformation` is missing, the response is HTTP 400: `Card information is required when an application fee is due`. A declined card is also HTTP 400. The application stays `started`, and nothing is voided because no charge was stored. Calling payment while the application is not `started` returns HTTP 400: `Application payment is only accepted while the application is started`.

A successful call stores `authorizationPayment` and submits. The settled response is HTTP 200 and the practitioner application. `status` is `staff-review`.

```json
{
  "transactionId": "<Authorize.net id>",
  "paidAt": "<timestamp>",
  "amount": "200.00",
  "paidTypes": ["apit"],
  "compensatedTypes": []
}
```

`transactionId` is absent when the fee was fully compensated. Show `amount`, `paidTypes`, and `paidAt` from this object. Do not calculate a second total after the call returns.

The call can return HTTP 202 before staff review is stored:

```json
{
  "id": "<applicationId>",
  "pending": true,
  "expectedStatus": "staff-review",
  "requestId": "<uuid>"
}
```

Poll `GET .../applications/{applicationId}` until `status` equals `expectedStatus`. If you retry after a receipt is already stored, send the same `requestId`. The server ignores a new card and does not charge again. It submits with the stored receipt. Two first payments that race return HTTP 409 for the loser, and that extra charge is voided. Reload the application and retry without a new card.

`POST .../submit` is still routed. It always returns HTTP 400: `Use the payment endpoint to submit an application`. It does not start staff review.

### Resubmit

`POST .../resubmit` after staff has sent the application to an awaiting-applicant node. The body is `{ "requestId": "<uuid>" }`. `requestId` is optional. This route does not charge. It returns to that tier's review node, not to committee. A 202 uses `expectedStatus` `first-review`, `second-review`, or `final-review`, matching the tier that requested changes.

### What to show

`status` is the value to show the applicant (you may need to map some of these to the same value):

`started`, `staff-review`, `first-review`, `second-review`, `final-review`, `committee-review`, `awaiting-applicant`, `approved`, `rejected`, `deactivated`, `internal-error`

`stateName` chooses the buttons. Several nodes share one status. `CommitteeFromFirst`, `CommitteeFromSecond`, and `CommitteeFromFinal` all project `committee-review`. `AwaitingApplicantFromFirst`, `AwaitingApplicantFromSecond`, and `AwaitingApplicantFromFinal` all project `awaiting-applicant`.

The practitioner response includes the seven sections, `reviews` of completed reviews only, and `authorizationPayment` after payment. Reviewer identity, reviewer notes, and in-progress reviews are omitted. `stateName`, `providerId`, and the assigned-reviewer maps are omitted. Each section may include `calculatedSectionStatusForApplicant` (`incomplete`, `complete`, `needs-attention`, `confirm-details`) and `calculatedSectionStatusForReviewComparison` (`both-approve` or `reviewers-differ`).

## Staff flow

All staff routes are under `/v1/compacts/psypact/staff-users/applications`. These are compact-admin operations. They do not charge a fee.

| Method | Path | Body | Success |
| --- | --- | --- | --- |
| GET | `/v1/compacts/psypact/staff-users/applications` | — | 200 summaries |
| GET | `.../applications/{applicationId}` | — | 200 application |
| PATCH | `.../applications/{applicationId}` | section reviews | 200 application |
| PUT | `.../applications/{applicationId}/reviewers` | reviewer subs | 200 or 202 |
| POST | `.../applications/{applicationId}/transition` | action | 200 or 202 |
| POST | `.../applications/{applicationId}/admin/status` | target state | 200 or 202 |
| POST | `.../applications/{applicationId}/reopen` | `requestId` and optional reason | 200 or 202 |

The list requires `status` unless `mine=true`. `mine=true` is the reviewer's queue. `StaffReview` has no actor, so those rows appear on `status=staff-review`. `pageSize` and `lastKey` follow the practitioner list. Each item is a summary:

```json
{
  "id": "<applicationId>",
  "status": "first-review",
  "stateName": "FirstReview",
  "providerId": "<provider uuid>",
  "types": ["apit"],
  "submitted": "<timestamp>",
  "actorSub": "<cognito sub or provider id>"
}
```

The staff GET adds `stateName`, `providerId`, the three `assigned*ReviewerMetadata` maps, `authorizationPayment`, section files with `downloadUri`, and every review, including in-progress assignments. The list has no files. Each assigned-reviewer map is `{ "cognitoSub", "firstName", "lastName", "assignmentId" }`. A review includes `assignmentId`, `reviewerType`, `reviewer`, `assignedDate`, `reviewCompletionDate`, `notesForApplicant`, `notesForReviewers`, and the selected status. Notes are at most 1000 characters.

`PATCH` reviews sections. An omitted section is not reviewed. Each included section requires `sectionStatus` of `pending`, `approved`, or `rejected`. The caller must be the assigned reviewer for the current `stateName`, including that tier's committee node. `ADVANCE`, `APPROVE`, and `REJECT` require every current section review for that role to be `approved` or `rejected`.

Load compact admins from `GET /v1/compacts/psypact/staff-users`. A compact admin has `permissions.psypact.actions.admin === true`. Use `userId` as the reviewer sub. `PUT .../reviewers` sends any of `firstReviewerSub`, `secondReviewerSub`, and `finalReviewerSub`. The first and second reviewers must be different people. The final reviewer may match either of them. When the application is in `StaffReview` and this call leaves all three set, the response is HTTP 202 with `expectedStatus` `first-review`.

`POST .../transition` requires `action` and `requestId`.

| stateName | Actions |
| --- | --- |
| FirstReview | ADVANCE, SEND_TO_COMMITTEE, REQUEST_CHANGES |
| CommitteeFromFirst | RETURN_TO_REVIEW, ADVANCE, REQUEST_CHANGES |
| SecondReview | ADVANCE, SEND_TO_COMMITTEE, REQUEST_CHANGES |
| CommitteeFromSecond | RETURN_TO_REVIEW, ADVANCE, REQUEST_CHANGES |
| FinalReview | APPROVE, REJECT, SEND_TO_COMMITTEE, REQUEST_CHANGES |
| CommitteeFromFinal | RETURN_TO_REVIEW, APPROVE, REJECT, REQUEST_CHANGES |

`ADMIN_DEACTIVATE` on this route deactivates a non-terminal application. `ADVANCE` moves first review to second review, and second review to final review. `SEND_TO_COMMITTEE` and `RETURN_TO_REVIEW` stay inside the same tier. `REQUEST_CHANGES` goes to that tier's awaiting-applicant node. `APPROVE` and `REJECT` end the application.

`POST .../admin/status` sets `targetState` to any `stateName` except `InternalError`. A reviewer node can be the target only when that role is already assigned. `requestId` is required.

`POST .../reopen` requires `requestId`. `reason` is optional. Reopen starts a new generation at `StaffReview`. Existing reviewer assignment and section reviews stay. Send the same `requestId` on retry.

Create, payment, resubmit, reviewer assignment that advances the application, transition, admin status, and reopen can all return the 202 body shown above. Poll the GET for that audience until `status` equals `expectedStatus`.

## Routes that exist in other projects and behave differently

### Registration

Covered above. Compact Connect matches a license with compact, jurisdiction, license type, date of birth, and the last four of the SSN. PsyPACT registers from the email and stores the submitted name.

### Home jurisdiction

`PUT /v1/provider-users/me/home-jurisdiction` still takes `{ "jurisdiction": "<postal abbreviation>" }`. Compact Connect writes that selection. PsyPACT rejects the call unless the provider has an unexpired, compact-eligible license in the selected jurisdiction. `other` and `unknown` are rejected. The error is HTTP 400: `A valid compact-eligible license is required in the selected home jurisdiction.`

### Provider reads

`GET /v1/provider-users/me`, staff `GET /v1/compacts/{compact}/providers/{providerId}`, and the public provider GET still return the provider, licenses, and privileges. PsyPACT generates privileges from the home license plus privilege encumbrances and investigations. Privilege records are not purchased and are not stored. A privilege can include `privilegeAuthorizationType` (`apit` or `tap`). There is no privilege id from a purchase.

The provider object omits `jurisdictionUploadedLicenseStatus` and `jurisdictionUploadedCompactEligibility`. A registered provider may have no license yet, so `licenseStatus`, `compactEligibility`, `licenseJurisdiction`, and `dateOfExpiration` can also be absent. License objects still include the jurisdiction-uploaded status fields. The deployed OpenAPI model still lists the two uploaded-status fields on the provider schema. Code against the response the API returns: those two fields are not on the provider object.

The public provider GET returns licenses only from jurisdictions that are data-live. Staff reads and `GET /v1/provider-users/me` are not filtered that way.

These Compact Connect and Cosmetology routes are not on this API:

- `GET /v1/purchases/privileges/options` and `POST /v1/purchases/privileges`
- Privilege history
- Privilege deactivate
- Military audit
- A jurisdiction license-upload API
- A provider SSN read

Encumbrance and investigation routes for licenses and privileges are the Cosmetology routes. Creating and ending a military affiliation (`POST` and `PATCH /v1/provider-users/me/military-affiliation`) stays. Account recovery (`POST /v1/provider-users/initiateRecovery` and `POST /v1/provider-users/verifyRecovery`) and email change (`PATCH /v1/provider-users/me/email` and `POST /v1/provider-users/me/email/verify`) stay on the Compact Connect request shapes.

### Payment fields the options route used to return

Compact Connect reads `paymentProcessorPublicFields` (`apiLoginId` and `publicClientKey`) from `GET /v1/purchases/privileges/options`, then uses Accept.js to build `opaqueData`. PsyPACT does not serve that route. `GET /v1/compacts/psypact` does not include those fields.

Load them from `GET /v1/compacts/psypact/provider-users/applications/configuration`. `POST /v1/compacts/psypact/credentials/payment-processor` is the compact-admin upload of `processor`, `apiLoginId`, and `transactionKey`. That upload does not return the public client key. How the upload stores the public fields is in [Uploading Authorize.net API Keys](../onboarding/JURISDICTION_COMPACT_ONBOARDING.md#uploading-authorizenet-api-keys).

The application payment body still requires an Accept.js nonce when a fee is due. The test environment charges the Authorize.net sandbox. The transaction key is not on any response.

### Attestations

`GET /v1/compacts/{compact}/attestations/{attestationId}` is the Compact Connect read of the current attestation text. An application copies that text onto the section when the application is created. Save answers on the section `attestations` array. Do not expect a later edit of the compact attestation to change an application that already exists.
