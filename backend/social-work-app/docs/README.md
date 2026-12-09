# CompactConnect - technical user guide

This documentation is intended for technical IT staff that plan to integrate with this data system. It will likely grow
as the features of this system grow. For technical documentation of the internal design of the CompactConnect backend,
look [here](./design/README.md).

## Introduction

The Social Work compact commission is building a system to share professional licensure data between state licensing boards to facilitate participation in the occupational licensure compact.

## Table of Contents
- **[How to use the API bulk-upload feature](#how-to-use-the-api-bulk-upload-feature)**
- **[Frequently Asked Questions](#frequently-asked-questions)**
- **[Open API Specification](#open-api-specification)**

## How to use the API bulk-upload feature
[Back to top](#compact-connect---technical-user-guide)

### Generating a CSV export of your license data

Export your license data to a CSV file, formatted as follows:
   - The file must be a utf-8 encoded text format
   - The first line must be a header with column names exactly matching the field names listed in
     [the table below](#field-descriptions).
   - All subsequent lines must be individual licenses.
   - At least all required fields must be present as a column and required fields cannot be empty in any row.
   - Any optional fields may also be included. Optional fields can be left empty in some rows.
   - Order of columns does not matter.
   - String lengths are enforced - exceeding them will cause validation errors
   - Some fields have a set list of allowed values. For those fields, make sure to enter the value exactly, including
     spacing and capitalization
   - SSNs must be unique within a single CSV upload file. Do not include multiple rows with the same `ssn` in one file. If duplicate SSNs are sent within the same file, the first row will be processed, but all other duplicate rows will be rejected.
   - If a practitioner holds a multi-state license, you must upload their single-state license **first**. See
     [Upload order: single-state licenses before multi-state licenses](#upload-order-single-state-licenses-before-multi-state-licenses).

#### Field Descriptions

The following table describes all available fields for the license CSV file. Required fields are marked with an asterisk
(*). Note that our API does not accept `NULL` values - if some of your licenses have no value for an optional field,
leave the field entirely empty. If some of your licenses are missing a required field, those licenses will be rejected.

| Field Name | Description | Format | Example |
|------------|-------------|---------|---------|
| dateOfBirth* | Provider's date of birth | YYYY-MM-DD | 1980-01-31 |
| dateOfExpiration* | License expiration date | YYYY-MM-DD | 2025-12-31 |
| dateOfIssuance* | Date when license was originally issued | YYYY-MM-DD | 2020-01-01 |
| dateOfRenewal | Most recent license renewal date | YYYY-MM-DD | 2023-01-01 |
| familyName* | Provider's family/last name | String (max 100 chars) | Smith |
| altFamilyName | Provider's alternate family/last name (optional) | String (max 100 chars) | García |
| givenName* | Provider's given/first name | String (max 100 chars) | John |
| homeAddressCity* | City of provider's home address | String (max 100 chars) | Springfield |
| homeAddressPostalCode* | Postal/ZIP code of provider's home address | String (5-7 chars) | 12345 |
| country | Country of the provider's home address (optional) | String (max 100 chars) | United States |
| homeAddressState* | State/province of provider's home address | String (max 100 chars) | IL |
| homeAddressStreet1* | First line of provider's street address | String (max 100 chars) | 123 Main St |
| licenseNumber* | License number | String (max 100 chars) | OT12345 |
| licenseType* | Type of professional license. Types you provide must be associated with the compact you are uploading for. | One of: `licensed clinical social worker`, `licensed master social worker`, `licensed bachelors social worker` | licensed clinical social worker |
| licenseScope* | Whether the license is a single-state or multi-state license under the compact. Multi-state licenses in a provider's home jurisdiction can generate privileges to practice in other compact member states. *Note: a practitioner's single-state license must be uploaded before their multi-state license of the same license type. See [Upload order](#upload-order-single-state-licenses-before-multi-state-licenses).* | One of: `single-state`, `multi-state` | single-state |
| ssn* | Social Security Number | Format: XXX-XX-XXXX | 123-45-6789 |
| licenseStatus* | Current status of the license. "active" means they are allowed to practice their profession. *Note: licenses will automatically be displayed as `inactive` after their date of expiration, even if the last upload still showed them as `active`.* | One of: `active`, `inactive` | active |
| licenseStatusName | An optional more descriptive name of the license status. | String (max 100 chars) | SUSPENDED |
| militaryStatus | Whether the provider has military status (optional). In a CSV, use `true` or `false`. | Boolean | true |
| compactEligibility* | Whether this license makes the licensee eligible to participate in the compact based on the compact's requirements. Cannot be `eligible` if licenseStatus is `inactive`. *Note: licenses will automatically be displayed as `ineligible` after their date of expiration, even if the last upload still showed them as `eligible`.* | One of: `eligible`, `ineligible` | eligible |
| emailAddress | Provider's email address (optional) | Email (max 100 chars) | john.smith@example.com |
| homeAddressStreet2 | Second line of provider's street address (optional) | String (max 100 chars) | Suite 100 |
| middleName | Provider's middle name (optional) | String (max 100 chars) | Robert |
| phoneNumber | Provider's phone number (optional) | [ITU-T E.164 format](https://www.itu.int/rec/T-REC-E.164-201011-I/en) (must include country code, no spaces or dashes) | +12025550123 |
| suffix | Provider's name suffix (optional) | String (max 100 chars) | Jr. |
| previousSSN | The incorrect Social Security Number previously uploaded for this license (optional). **This field is a last resort. Contact technical support to ensure you properly use it.** <br/><br/> It's used for cases where a state has already uploaded incorrect SSN information, and should be avoided whenever possible &mdash; see [Can we upload the same licenses multiple times? What if their information changes?](#can-we-upload-the-same-licenses-multiple-times-what-if-their-information-changes) before using it. Provide it alongside the corrected `ssn` to fix a license record uploaded under the wrong SSN: the system moves that license record, and its adverse actions, investigations, and history, over to the practitioner associated with the corrected SSN. May only be provided together with `ssn`.<br/><br/>Provide previousSSN only on the upload that performs the correction. After that correction has been applied, remove `previousSsn` (leave the CSV cell empty, or drop the JSON key). Leaving it populated will prevent Compact Unique Identifier (CUID) assignment and trigger a no-migration alert for your state. | Format: XXX-XX-XXXX | 123-45-6789 |
#### Example CSV
```csv
dateOfIssuance,licenseNumber,dateOfBirth,licenseType,licenseScope,familyName,homeAddressCity,middleName,licenseStatus,licenseStatusName,compactEligibility,ssn,homeAddressStreet1,homeAddressStreet2,dateOfExpiration,homeAddressState,homeAddressPostalCode,givenName,dateOfRenewal
2024-06-30,A0608337260,2024-06-30,licensed clinical social worker,single-state,Guðmundsdóttir,Birmingham,Gunnar,active,ACTIVE,eligible,529-31-5408,123 A St.,Apt 321,2024-06-30,oh,35004,Björk,2024-06-30
2024-06-30,B0608337260,2024-06-30,licensed master social worker,single-state,Scott,Huntsville,Patricia,active,ACTIVE,eligible,529-31-5409,321 B St.,,2024-06-30,oh,35005,Elizabeth,2024-06-30
2024-06-30,C0608337260,2024-06-30,licensed clinical social worker,single-state,毛,Hoover,泽,active,ACTIVE,eligible,529-31-5410,10101 Binary Ave.,,2024-06-30,oh,35006,覃,2024-06-30
2024-06-30,D0608337260,2024-06-30,licensed clinical social worker,single-state,Adams,Tuscaloosa,Michael,inactive,EXPIRED,ineligible,529-31-5411,1AB3 Hex Blvd.,,2024-06-30,oh,35007,John,2024-06-30
2024-06-30,E0608337260,2024-06-30,licensed clinical social worker,single-state,Carreño Quiñones,Montgomery,José,active,ACTIVE_IN_RENEWAL,eligible,529-31-5412,10 Main St.,,2024-06-30,oh,35008,María,2024-06-30
```

### Upload order: single-state licenses before multi-state licenses

**A practitioner's single-state license must be fully ingested before you upload their multi-state license.**

In CompactConnect, a single-state license and a multi-state license are two separate records, even for the same
practitioner. A multi-state license is *associated* with a single-state license when all three of the following match:

- the same practitioner (matched on `ssn`),
- the same jurisdiction (your state), and
- the same `licenseType` (for example, both are `licensed clinical social worker`).

A multi-state license is only meaningful to the compact alongside the single-state license it is built on. Until both
records are present, CompactConnect cannot treat the practitioner as compact-eligible through that multi-state license:
the practitioner will not be issued a public compact identifier, and the multi-state license will not be used to determine
their home jurisdiction or to generate privileges to practice in other member states.

#### What happens if you upload the multi-state license first

The multi-state license is **not rejected**. However, the upload is flagged as an
error, and that error is included in a data ingest error report emailed to your state's operations contact.

This notification is sent again on every subsequent upload of that multi-state license until the associated
single-state license is uploaded. Uploading the missing single-state license resolves it.

### Manual Uploads

1) Request a staff user with permissions you need.
2) Log into CompactConnect with your new user.
3) Navigate to the bulk-upload page to upload your exported CSV. It may take about five minutes for uploaded licenses to
   be fully ingested and appear in the system.

Note that CSV uploads are an asynchronous process, meaning that **the data you upload may still have errors and will not show up in CompactConnect even if the file is uploaded successfully.** CompactConnect will process all the valid records in the CSV file, and will report on any licenses in the file that could not be processed due to validation error. In order to receive data validation error notifications from CompactConnect, your state administrator must configure your email address as a point of contact for operation support. See [System Configuration section of the Staff User Documentation](../../../staff-user-documentation/README.md#system-configuration)

### Machine-to-machine automated uploads

The data system API supports uploading of a large CSV file for asynchronous data ingest, as well as JSON license records
for synchronous data ingest. See the [CompactConnect Automated License Data Upload Instructions](./it_staff_onboarding_instructions.md) for more information.

## Frequently Asked Questions
[Back to top](#compact-connect---technical-user-guide)

### What if we don't have data for an optional field?

If data is not available for an optional field, it must be left empty in the case of CSV data (or omit the CSV column entirely if none of the license records contain that field). In the case of JSON uploads, the key must be excluded from the object. Please do not include NULL or similar N/A type values for missing data.

**CSV Example with missing optional fields:**
```csv
dateOfIssuance,licenseNumber,dateOfBirth,licenseType,licenseScope,familyName,homeAddressCity,middleName,licenseStatus,licenseStatusName,compactEligibility,ssn,homeAddressStreet1,homeAddressStreet2,dateOfExpiration,homeAddressState,homeAddressPostalCode,givenName,dateOfRenewal
2024-06-30,COS12345,2024-06-30,licensed clinical social worker,single-state,Guðmundsdóttir,Birmingham,,active,,eligible,529-31-5408,123 A St.,,2024-06-30,oh,35004,Björk,
```

### What if we don't have data for a required field?

If data is not available for a required field, that particular license record cannot be uploaded into CompactConnect. Required fields must be included or the record will not be accepted. Please do not include NULL or empty values for required fields.

### Can we upload the same licenses multiple times? What if their information changes?

Yes. CompactConnect is designed to automatically detect and track changes to license records over time. The Social Security Number (SSN) is the unique identifier CompactConnect uses to create and match individual practitioner accounts. When you upload a license record, CompactConnect uses the provided SSN to determine whether that practitioner already has an account in the system, creating one if not found. If the practitioner's account already exists, CompactConnect will check the differences between the existing license record and the changes uploaded by the state, and apply the changes accordingly.

Because accounts are matched on SSN, simply changing the SSN in your state's system and then uploading the corrected license will **not** update the practitioner's existing CompactConnect account. It will create a brand new, separate account under the new SSN and leave the original account (and any privileges tied to it) unchanged.

> **⚠️ Verify SSNs before you upload.** The SSN is the sole identifier CompactConnect uses to match a license to a practitioner's account, and every downstream consequence of an upload (account creation, privilege eligibility, public lookup, etc.) follows from it. Uploading an incorrect SSN is not a low-risk mistake to leave unaddressed, as it silently creates or attaches records to the wrong account, fragmenting the practitioner's licensure history and leaving privileges tied to whichever account was in place at the time they were purchased.

**If your state has uploaded a license with an incorrect SSN, contact CSG support before using the `previousSSN` field.** Depending on how far the error has propagated (e.g. whether actions have been taken against the license under the incorrect SSN, such as encumbrances or investigations), there may be alternative options for CSG support to help revert or correct the erroneous upload without migrating any records. The `previousSSN` field (see the field table above) should be treated as a **last resort**, used only when no alternative remediation is possible.

#### Correcting an SSN with `previousSSN`

A correction moves **one license record at a time**, identified by the jurisdiction, license type, and license scope of the row you upload with the `previousSSN` field. A practitioner's single-state and multi-state licenses are separate records in CompactConnect, so correcting both means submitting a corrected row/request for each.

> **⚠️ Complete every correction for a practitioner before submitting an ordinary upload (without `previousSSN`) for them.** An ordinary upload submitted partway through a multi-row SSN correction can cause the practitioner to be assigned a **new** Compact Unique Identifier (CUID), permanently retiring the one they had. Nothing is corrupted, but any previously published CUID for that practitioner stops resolving. <br/><br/> SSN corrections themselves never assign a CUID, so a practitioner mid-correction may briefly have none &mdash; and while they have none they will not appear in public search. Once every correction row is in, the existing CUID typically moves with the licenses, so the same identifier is preserved and they reappear in public search. An ordinary upload after that is only needed if they still have no CUID: it assigns a **new** one so they appear in search again. It will not restore a CUID that was already retired.

| Operation | What it can do with a CUID |
|---|---|
| Ordinary upload (no `previousSSN`) | Assign a new CUID if the person now has a pair and does not already have one |
| Correction upload (`previousSSN` present) | Move an existing CUID, leave it on the old record, or (rarely) retire it. It never generates a new one |



### Do we need to upload a single-state license for every practitioner who has a multi-state license?

Yes. A multi-state license does not replace the single-state license it is built on, and CompactConnect stores them as
two separate records. A practitioner with a multi-state license should always have both records in the system.

**Note: A practitioner's SSN only needs to be transmitted once per license record.** After the upload that first creates their record, subsequent
uploads for that license can omit it - see
[Omitting the SSN on Subsequent Uploads](./it_staff_onboarding_instructions.md#omitting-the-ssn-on-subsequent-uploads).

### Which of these license values will be publicly visible?

The following license fields are publicly visible through CompactConnect's public lookup endpoints:

- Licensee name (given, middle, family, alternate family name, suffix).
- The jurisdiction and compact their license is associated with.
- License status and compact eligibility.
- Country.
- Military status.

**Fields that are NOT publicly visible include:**
- Social Security Numbers
- Full addresses (street, city, state, postal code)
- Email addresses
- Phone numbers
- Date of birth

## Open API Specification
[Back to top](#compact-connect---technical-user-guide)

We will maintain the latest api specification here, in [latest-oas30.json](api-specification/latest-oas30.json). You can
use [Swagger.io](https://editor.swagger.io/) to render the json directly or, if you happen to use an IDE that supports
the feature, you can open a Swagger UI view of it by opening up the accompanying
[swagger.html](api-specification/swagger.html) in your browser.

Note that HTTP request headers such as `Content-Type` and `User-Agent` are important to the API and should be
transmitted with HTTP requests. Most of the API only accepts a `Content-Type` of `application/json`.
