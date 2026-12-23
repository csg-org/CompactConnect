# PSYPACT application UI

Instructions for the practitioner and compact-admin application screens, plus practitioner registration. Field-level schemas are in [`api-specification/latest-oas30.json`](api-specification/latest-oas30.json) (spec version `2026-12-16T23:16:01Z`). Open that file from [`api-specification/swagger.html`](api-specification/swagger.html).

[Application API for frontend integration](application-api.md) walks through every application call and the routes that differ from Compact Connect and Cosmetology.

## Base URL and auth

Call the internal test API at `https://api.test.psypact.jcc.iaapi.io`. The OpenAPI `servers` entry is the official CSG test host (`https://api.test.compact.psypactportal.org`). Use the internal host above for this environment.

`compact` is `psypact` on every application route.

Send `Authorization: Bearer <access token>`.

- Practitioner application routes use the provider-user token.
- Staff application routes use the staff-user token and require the `psypact/admin` scope. A jurisdiction admin token (`{state}/psypact.admin`) is rejected on these routes.
- `POST /v1/provider-users/registration` is public.

A version or state conflict returns HTTP 409 with `{ "message": "..." }`.

## Registration

`POST /v1/provider-users/registration`

```json
{
  "givenName": "Ada",
  "familyName": "Lovelace",
  "email": "practitioner@example.com",
  "token": "<reCAPTCHA v3 token>"
}
```

`givenName` and `familyName` are required, 1–100 characters. `email` is required, 5–100 characters. `token` is the reCAPTCHA v3 token.

A failed reCAPTCHA check returns HTTP 403 with `{ "message": "Access denied" }`.

The response is HTTP 200 with `{ "message": "request processed" }` when the address is new, when Cognito resends the temporary password, and when an account already exists. Cognito emails a temporary password and the user must change it on first login. The provider id is derived from the email, so privileges and applications already stored under that id belong to the account after login. Names are stored on the provider record and are not used to find the provider. A new address stores them on the provider shell. An existing provider, including a migrated one, has its stored `givenName` and `familyName` replaced. A resend or an already-registered address does not change stored names.

A burst of calls from one IP can return HTTP 429.

## Async workflow calls

Create, payment, resubmit, reviewer assignment (when it advances the application), transition, admin status, and reopen can return HTTP 202 before the new status is stored:

```json
{
  "id": "<applicationId>",
  "pending": true,
  "expectedStatus": "staff-review",
  "requestId": "<uuid>"
}
```

Poll `GET` on that application until `status` equals `expectedStatus`. Send the same `requestId` if you retry the original call. A settled call returns HTTP 200 and the application body (practitioner or staff shape, matching the route).

## What to display

`status` is the value to show the user:

`started`, `staff-review`, `first-review`, `second-review`, `final-review`, `committee-review`, `awaiting-applicant`, `approved`, `rejected`, `deactivated`, `internal-error`

`stateName` chooses which buttons to offer. Several nodes share one status. `CommitteeFromFirst`, `CommitteeFromSecond`, and `CommitteeFromFinal` all project `committee-review`. `AwaitingApplicantFromFirst`, `AwaitingApplicantFromSecond`, and `AwaitingApplicantFromFinal` all project `awaiting-applicant`.

| stateName | status | Who acts |
| --- | --- | --- |
| Started | started | Practitioner |
| StaffReview | staff-review | Compact admin assigns reviewers |
| FirstReview | first-review | First reviewer |
| CommitteeFromFirst | committee-review | First reviewer |
| AwaitingApplicantFromFirst | awaiting-applicant | Practitioner |
| SecondReview | second-review | Second reviewer |
| CommitteeFromSecond | committee-review | Second reviewer |
| AwaitingApplicantFromSecond | awaiting-applicant | Practitioner |
| FinalReview | final-review | Final reviewer |
| CommitteeFromFinal | committee-review | Final reviewer |
| AwaitingApplicantFromFinal | awaiting-applicant | Practitioner |
| Approved, Rejected, Deactivated, InternalError | approved, rejected, deactivated, internal-error | Terminal |

## Practitioner applications

All routes are under `/v1/compacts/psypact/provider-users/applications`. A practitioner only receives their own applications.

| Method | Path | Body | Success |
| --- | --- | --- | --- |
| GET | `/v1/compacts/psypact/provider-users/applications/configuration` | — | 200 fees and Accept.js fields |
| GET | `/v1/compacts/psypact/provider-users/applications` | — | 200 list |
| POST | `/v1/compacts/psypact/provider-users/applications` | create | 200 application, or 202 |
| GET | `.../applications/{applicationId}` | — | 200 application |
| PATCH | `.../applications/{applicationId}` | sections | 200 application |
| POST | `.../applications/{applicationId}/documents` | `{ "section", "fileNames", "applicationType"? }` | 200 upload targets |
| DELETE | `.../applications/{applicationId}/documents/{documentId}` | — | 200 application |
| POST | `.../applications/{applicationId}/payment` | payment | 200 or 202 |
| POST | `.../applications/{applicationId}/submit` | `{ "requestId"?: string }` | 400 |
| POST | `.../applications/{applicationId}/resubmit` | `{ "requestId"?: string }` | 200 or 202 |

Create:

```json
{ "types": ["apit"], "isRenewal": false }
```

`types` is a non-empty list of `apit` and/or `tap`. `isRenewal` is required.

List query parameters are `pageSize` (1–100, default 100) and `lastKey`. The response is `{ "items": [ <application>, ... ], "pagination": { "pageSize", "prevLastKey", "lastKey" } }`. Each item is the full practitioner application, including sections. Pass `pagination.lastKey` back as the `lastKey` query parameter to read the next page. `lastKey` is an opaque string. Results are ordered by application id.

The practitioner can save while `stateName` is `Started` or one of the three `AwaitingApplicantFrom*` nodes. Payment is the `Started` action. It charges the fee, stores `authorizationPayment`, and moves the application to `staff-review`. `POST .../submit` stays on the API and returns HTTP 400 with `Use the payment endpoint to submit an application`. Resubmit is the action from an awaiting-applicant node, and it returns to that tier's review node. Resubmit does not charge again.

### Saving the form

`PATCH` takes one body whose keys are section names. Send only the sections that changed.

Section names: `personalInformation`, `licenseHistory`, `education`, `conductHistory`, `homeState`, `acknowledgements`, `payment`.

An omitted section is left unchanged. An included empty object replaces that section. Fields inside a section follow the same rule: omit a field to leave it, send it to replace it. A property inside a section that the section schema does not define returns a validation error. The save is rejected, and the stored section stays as it was.

Education, conduct history, home state, acknowledgements, and payment include an `attestations` array. Each object is `{ "attestationId", "text", "version", "value" }`. `version` is an integer. `value` is `null` until the practitioner answers, then `true` or `false`. Send `attestationId` and `value` to save an answer. The stored text and version stay the ones copied when the application was created. Omitting the array leaves the answers unchanged. Sending only that array does not clear the other fields in the section.

Upload while `stateName` is `Started` or an `AwaitingApplicantFrom*` node. `POST .../documents` stores the S3 key and returns `{ "documents": [ { "documentId", "filename", "s3Key", "upload" } ] }`. `section` is `conductHistory`, `education`, or `homeState`. Home state also sends `applicationType` of `apit` or `tap`. Create writes an entry for each type on the application, so those types can be used immediately. A type that was not created with the application has to be saved first. Send 1–10 names of at most 150 characters, with no `/` or `\`, ending in `pdf`, `jpg`, `jpeg`, `png`, or `docx`.

`POST` the file to `upload.url` as `multipart/form-data` within 10 minutes. Copy `upload.fields` onto the form, then append the file as the last part, named `file`. Success is HTTP 204. The file must be 1 byte through 10 MB. `GET` of `downloadUri` succeeds after that post.

`conductHistory` uses `documents`, next to `notes`. `education` uses `transcripts`. `homeState` uses `applicationTypes[].militaryDocuments`. Each section holds at most 10 files, including one whose bytes have not arrived. Home state counts military documents across application types. A form save leaves these lists in place. Removing a home-state application type that still has military documents returns an error. `DELETE .../documents/{documentId}` removes one file.

A read returns `{ "documentId", "filename", "downloadUri" }`. `downloadUri` is new on each practitioner or staff GET of the application and expires after 2 hours. The practitioner list includes it. The staff list does not.

### Practitioner response

Top-level fields include `id`, `created`, `submitted`, `completed`, `types`, `isRenewal`, `status`, `reviews`, `paymentCompensated`, `authorizationPayment`, and the seven sections. Attestations are on the section that asks them, not on the application itself.

`authorizationPayment` is the receipt. It is absent until payment succeeds. The client does not send it. `payment` is the acknowledgement section, not the charge.

Each section may include:

- `calculatedSectionStatusForApplicant`: `incomplete`, `complete`, `needs-attention`, `confirm-details`
- `calculatedSectionStatusForReviewComparison`: `both-approve` or `reviewers-differ`
- `reviews`: completed reviews only

A review on this response has `notesForApplicant` and `reviewCompletionDate`. Reviewer identity, reviewer notes, and reviews that are still in progress are omitted. `stateName`, `providerId`, and the assigned-reviewer maps are omitted.

## Staff applications

All routes are under `/v1/compacts/psypact/staff-users/applications`. These are compact-admin operations.

| Method | Path | Body | Success |
| --- | --- | --- | --- |
| GET | `/v1/compacts/psypact/staff-users/applications` | — | 200 summaries |
| GET | `.../applications/{applicationId}` | — | 200 application |
| PATCH | `.../applications/{applicationId}` | section reviews | 200 application |
| PUT | `.../applications/{applicationId}/reviewers` | reviewer subs | 200 application, or 202 |
| POST | `.../applications/{applicationId}/transition` | action | 200 or 202 |
| POST | `.../applications/{applicationId}/admin/status` | target state | 200 or 202 |
| POST | `.../applications/{applicationId}/reopen` | optional reason | 200 or 202 |

### List

Query parameters:

- `status` — one `status` value. Required unless `mine=true`.
- `mine=true` — applications where the caller is the current actor. This is the reviewer's queue. `StaffReview` has no actor, so those rows appear on a `status=staff-review` query.
- `pageSize` and `lastKey` — same paging rules as the practitioner list.

Each item is a summary, not the full application:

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

`actorSub` is the provider id while the practitioner is the actor, and the assigned reviewer's Cognito sub during that reviewer's nodes.

### Staff response

The staff GET is the practitioner application, including `authorizationPayment` and section files with `downloadUri`, plus:

- `stateName`, `providerId`
- `assignedFirstReviewerMetadata`, `assignedSecondReviewerMetadata`, `assignedFinalReviewerMetadata`
- every review, including in-progress assignments

Each assigned-reviewer map is `{ "cognitoSub", "firstName", "lastName", "assignmentId" }`.

A staff review includes `assignmentId`, `reviewerType` (`first-reviewer`, `second-reviewer`, `final-reviewer`), `reviewer` (`{ "id", "firstName", "lastName" }`), `assignedDate`, `reviewCompletionDate`, `notesForApplicant`, `notesForReviewers`, and the reviewer's selected status (`reviewerSelectedApplicationStatus` on the application, `reviewerSelectedApplicationSectionStatus` on a section).

Notes are at most 1000 characters.

### Saving section reviews

`PATCH` the application with the sections being reviewed. An omitted section is not reviewed. Each included section requires `sectionStatus`.

```json
{
  "personalInformation": {
    "sectionStatus": "approved",
    "notesForApplicant": "Looks complete.",
    "notesForReviewers": "Checked the license date."
  },
  "education": {
    "sectionStatus": "rejected",
    "notesForApplicant": "Transcript is missing."
  }
}
```

`sectionStatus` is `pending`, `approved`, or `rejected`.

The caller must be the assigned reviewer for the current `stateName`. That includes the committee node for the same tier: the reviewer who sent it to committee can still edit that role's reviews. `ADVANCE`, `APPROVE`, and `REJECT` require every current section review for that role to be `approved` or `rejected`.

### Assigning reviewers

Load compact admins from `GET /v1/compacts/psypact/staff-users`. A compact admin has `permissions.psypact.actions.admin === true`. Use `userId` as the reviewer sub. Display `attributes.givenName` and `attributes.familyName`. `status` is `active` or `inactive`. The caller is included in the list. Page with `pageSize` and `lastKey`; the next cursor is `pagination.lastKey`.

`PUT .../reviewers`:

```json
{
  "firstReviewerSub": "<userId>",
  "secondReviewerSub": "<userId>",
  "finalReviewerSub": "<userId>"
}
```

Send only the roles you are setting. Each sub must be a compact admin. The first and second reviewers must be different people. The final reviewer may be the same person as the first, the second, or both.

When the application is in `StaffReview` and this call leaves all three reviewers set, the response is HTTP 202 with `expectedStatus` `first-review`. Poll the staff GET until `status` is `first-review`.

### Transition

`POST .../transition`:

```json
{
  "action": "ADVANCE",
  "requestId": "<uuid>",
  "notesForApplicant": "optional",
  "notesForReviewers": "optional"
}
```

`action` and `requestId` are required. Use this route for the actions in the table below. Submit, resubmit, reviewer assignment, and admin status override have their own routes.

| stateName | Actions |
| --- | --- |
| FirstReview | ADVANCE, SEND_TO_COMMITTEE, REQUEST_CHANGES |
| CommitteeFromFirst | RETURN_TO_REVIEW, ADVANCE, REQUEST_CHANGES |
| SecondReview | ADVANCE, SEND_TO_COMMITTEE, REQUEST_CHANGES |
| CommitteeFromSecond | RETURN_TO_REVIEW, ADVANCE, REQUEST_CHANGES |
| FinalReview | APPROVE, REJECT, SEND_TO_COMMITTEE, REQUEST_CHANGES |
| CommitteeFromFinal | RETURN_TO_REVIEW, APPROVE, REJECT, REQUEST_CHANGES |

`ADMIN_DEACTIVATE` on this route deactivates a non-terminal application. Expected status is `deactivated`.

Where each action lands:

- `ADVANCE` from first review or its committee node goes to second review. From second review or its committee node it goes to final review.
- `SEND_TO_COMMITTEE` goes to that tier's committee node.
- `RETURN_TO_REVIEW` leaves committee and returns to that tier's review node.
- `REQUEST_CHANGES` goes to that tier's awaiting-applicant node.
- `APPROVE` and `REJECT` end at `approved` and `rejected`.

### Admin status and reopen

`POST .../admin/status`:

```json
{
  "targetState": "StaffReview",
  "requestId": "<uuid>",
  "reason": "optional, max 1000"
}
```

`targetState` is any `stateName` except `InternalError`. A reviewer node can be the target only when that role is already assigned. `expectedStatus` is the status that node projects.

`POST .../reopen`:

```json
{ "requestId": "<uuid>", "reason": "optional" }
```

Both fields are optional. Reopen starts a new generation at `StaffReview` (`expectedStatus` `staff-review`). Existing reviewer assignment and section reviews stay on the application.
