//
//  Application.ts
//  CompactConnect
//
//  Created by InspiringApps on 10/29/2026.
//

/* eslint-disable max-classes-per-file */
import { deleteUndefinedProperties } from '@models/_helpers';
import { dateDisplay } from '@models/_formatters/date';
import { StatsigClient } from '@statsig/js-client';

export enum ApplicationType {
    APIT = 'apit',
    TAP = 'tap',
}

export enum ApplicationStatus {
    STARTED = 'started',
    SUBMITTED = 'submitted',
    STAFF_REVIEW = 'staff-review',
    FIRST_REVIEW = 'first-review',
    SECOND_REVIEW = 'second-review',
    FINAL_REVIEW = 'final-review',
    COMMITTEE_REVIEW = 'committee-review',
    AWAITING_APPLICANT = 'awaiting-applicant',
    APPROVED = 'approved',
    REJECTED = 'rejected',
    DEACTIVATED = 'deactivated',
    INTERNAL_ERROR = 'internal-error',
}

export enum ApplicantSectionStatus {
    INCOMPLETE = 'incomplete',
    COMPLETE = 'complete',
    NEEDS_ATTENTION = 'needs-attention',
    CONFIRM_DETAILS = 'confirm-details',
}

export enum ApplicationSection {
    PERSONAL_INFORMATION = 'personalInformation',
    LICENSE_HISTORY = 'licenseHistory',
    EDUCATION = 'education',
    CONDUCT_HISTORY = 'conductHistory',
    HOME_STATE = 'homeState',
    ACKNOWLEDGEMENTS = 'acknowledgements',
    PAYMENT = 'payment',
}

export interface ApplicationSectionSummary {
    key: ApplicationSection;
    applicantStatus?: ApplicantSectionStatus;
}

export enum ReviewSectionStatus {
    PENDING = 'pending',
    AWAITING_APPLICANT = 'awaiting-applicant',
    APPROVED = 'approved',
    REJECTED = 'rejected',
}

export enum ReviewerType {
    FIRST_REVIEWER = 'first-reviewer',
    SECOND_REVIEWER = 'second-reviewer',
    FINAL_REVIEWER = 'final-reviewer',
}

export interface ApplicationReview {
    assignedDate?: string | null;
    reviewer?: {
        id?: string | null,
        firstName?: string | null;
        lastName?: string | null;
    };
    reviewerType?: ReviewerType;
    reviewerStatus?: ApplicationStatus | ReviewSectionStatus;
    reviewDate?: string | null;
    notesForApplicant?: string | null;
    notesForReviewers?: string | null;
}

export interface ApplicationAttestation {
    attestationId?: string | null;
    text?: string | null;
    version?: string | number | null;
    value?: boolean | null;
}

export enum ApplicationLicenseStatus {
    ACTIVE = 'active',
    INACTIVE = 'inactive',
}

export interface ApplicationLicense {
    state?: string | null;
    issueDate?: string | null;
    licenseNumber?: string | null;
    status?: ApplicationLicenseStatus;
}

export interface ApplicationFile {
    documentId?: string | null;
    filename?: string | null;
    sizeBytes?: number | null;
    s3Key?: string | null;
    downloadUri?: string | null;
}

export interface ApplicationAccreditingContact {
    name?: string | null,
    email?: string | null,
    city?: string | null,
    state?: string | null,
    zip?: string | null,
    phone?: string | null,
}

export interface ApplicationAuthorizationPayment {
    transactionId?: string | null;
    paidAt?: string | null;
    amount?: string | null;
    paidTypes?: Array<ApplicationType>;
    compensatedTypes?: Array<ApplicationType>;
}

export interface ApplicationConductConviction {
    charge?: string | null;
    location?: string | null;
    date?: string | null;
    type?: string | null;
}

export interface ApplicationHomeState {
    applicationType?: ApplicationType;
    state?: string | null;
    startDate?: string | null;
    isActiveMilitary?: boolean;
    militaryDocuments?: Array<ApplicationFile>;
}

// ========================================================
// =                       Interface                      =
// ========================================================
export interface InterfaceApplicationCreate {
    id?: string | null;
    created?: string | null;
    submitted?: string | null;
    completed?: string | null;
    types?: Array<ApplicationType>;
    isRenewal?: boolean;
    status?: ApplicationStatus;
    reviews?: Array<ApplicationReview>;
    paymentCompensated?: Array<ApplicationType>;
    authorizationPayment?: ApplicationAuthorizationPayment | null;
    personalInformation?: {
        applicantStatus: ApplicantSectionStatus,
        reviewStatus?: ReviewSectionStatus;
        reviews?: Array<ApplicationReview>;
        firstName?: string | null;
        middleName?: string | null;
        lastName?: string | null;
        suffix?: string | null;
        phone?: string | null;
        altPhone?: string | null;
        dob?: string | null;
        ssnLastFour?: string | null;
        npi?: string | null;
        gender?: string | null;
        professionalName?: string | null;
        citizenship?: string | null;
        placeOfBirth?: string | null;
        languages?: Array<string>;
        mailingAddress1?: string | null;
        mailingAddress2?: string | null;
        mailingCity?: string | null;
        mailingState?: string | null;
        mailingZip?: string | null;
    };
    licenseHistory?: {
        applicantStatus: ApplicantSectionStatus,
        reviewStatus?: ReviewSectionStatus;
        reviews?: Array<ApplicationReview>;
        ePassport?: {
            mobilityNumber?: string | null,
            issueDate?: string | null,
        };
        ipc?: {
            mobilityNumber?: string | null,
            issueDate?: string | null,
        };
        licenses?: Array<ApplicationLicense>;
    };
    education?: {
        applicantStatus: ApplicantSectionStatus,
        reviewStatus?: ReviewSectionStatus;
        reviews?: Array<ApplicationReview>;
        nameAtTime?: string | null;
        institution?: string | null;
        city?: string | null;
        state?: string | null;
        degreeType?: string | null;
        program?: string | null;
        department?: string | null;
        conferredDate?: string | null;
        isCompleted?: boolean | null;
        accreditingBody?: string | null;
        accreditingYear?: string | null;
        isAccreditedByAuthority?: boolean | null;
        isProgramEquivalent?: boolean | null;
        accreditingContact?: ApplicationAccreditingContact | null;
        hasResidence?: boolean | null;
        transcripts?: Array<ApplicationFile>;
        attestations?: Array<ApplicationAttestation>;
    };
    conductHistory?: {
        applicantStatus: ApplicantSectionStatus,
        reviewStatus?: ReviewSectionStatus;
        reviews?: Array<ApplicationReview>;
        attestations?: Array<ApplicationAttestation>;
        convictions?: Array<ApplicationConductConviction>;
        notes?: string | null;
        documents?: Array<ApplicationFile>;
    };
    homeState?: {
        applicantStatus: ApplicantSectionStatus,
        reviewStatus?: ReviewSectionStatus;
        reviews?: Array<ApplicationReview>;
        applicationTypes?: Array<ApplicationHomeState>;
        attestations?: Array<ApplicationAttestation>;
    };
    acknowledgements?: {
        applicantStatus: ApplicantSectionStatus,
        reviewStatus?: ReviewSectionStatus;
        reviews?: Array<ApplicationReview>;
        attestations?: Array<ApplicationAttestation>;
        signatureName?: string | null;
    };
    payment?: {
        applicantStatus?: ApplicantSectionStatus,
        reviewStatus?: ReviewSectionStatus;
        reviews?: Array<ApplicationReview>;
        attestations?: Array<ApplicationAttestation>;
    };
}

// ========================================================
// =                        Model                         =
// ========================================================
const APPLICATION_SECTION_KEYS = [
    'personalInformation',
    'licenseHistory',
    'education',
    'conductHistory',
    'homeState',
    'acknowledgements',
    'payment',
];

export class Application implements InterfaceApplicationCreate {
    public $tm?: any = () => [];
    public $features?: StatsigClient | null = null;
    public id? = null;
    public created? = null;
    public submitted? = null;
    public completed? = null;
    public types? = [];
    public isRenewal? = false;
    public status? = ApplicationStatus.STARTED;
    public reviews? = [];
    public paymentCompensated? = [];
    public authorizationPayment?: ApplicationAuthorizationPayment | null = null;
    public personalInformation? = {
        applicantStatus: ApplicantSectionStatus.INCOMPLETE,
        reviewStatus: ReviewSectionStatus.AWAITING_APPLICANT,
        reviews: [],
        firstName: null,
        middleName: null,
        lastName: null,
        suffix: null,
        phone: null,
        altPhone: null,
        dob: null,
        ssnLastFour: null,
        npi: null,
        gender: null,
        professionalName: null,
        citizenship: null,
        placeOfBirth: null,
        languages: [],
        mailingAddress1: null,
        mailingAddress2: null,
        mailingCity: null,
        mailingState: null,
        mailingZip: null,
    };
    public licenseHistory? = { // eslint-disable-line lines-between-class-members
        applicantStatus: ApplicantSectionStatus.INCOMPLETE,
        reviewStatus: ReviewSectionStatus.AWAITING_APPLICANT,
        reviews: [],
        ePassport: {
            mobilityNumber: null,
            issueDate: null,
        },
        ipc: {
            mobilityNumber: null,
            issueDate: null,
        },
        licenses: [],
    };
    public education? = { // eslint-disable-line lines-between-class-members
        applicantStatus: ApplicantSectionStatus.INCOMPLETE,
        reviewStatus: ReviewSectionStatus.AWAITING_APPLICANT,
        reviews: [],
        nameAtTime: null,
        institution: null,
        city: null,
        state: null,
        degreeType: null,
        program: null,
        department: null,
        conferredDate: null,
        isCompleted: null,
        accreditingBody: null,
        accreditingYear: null,
        isAccreditedByAuthority: null,
        isProgramEquivalent: null,
        accreditingContact: null,
        hasResidence: null,
        transcripts: [],
        attestations: [],
    };
    public conductHistory? = { // eslint-disable-line lines-between-class-members
        applicantStatus: ApplicantSectionStatus.INCOMPLETE,
        reviewStatus: ReviewSectionStatus.AWAITING_APPLICANT,
        reviews: [],
        attestations: [],
        convictions: [],
        notes: null,
        documents: [],
    };
    public homeState? = { // eslint-disable-line lines-between-class-members
        applicantStatus: ApplicantSectionStatus.INCOMPLETE,
        reviewStatus: ReviewSectionStatus.AWAITING_APPLICANT,
        reviews: [],
        applicationTypes: [],
        attestations: [],
    };
    public acknowledgements? = { // eslint-disable-line lines-between-class-members
        applicantStatus: ApplicantSectionStatus.INCOMPLETE,
        reviewStatus: ReviewSectionStatus.AWAITING_APPLICANT,
        reviews: [],
        attestations: [],
        signatureName: null,
    };
    public payment? = { // eslint-disable-line lines-between-class-members
        applicantStatus: ApplicantSectionStatus.INCOMPLETE,
        reviewStatus: ReviewSectionStatus.AWAITING_APPLICANT,
        reviews: [],
        attestations: [],
    };

    constructor(data?: InterfaceApplicationCreate) {
        const cleanDataObject: any = deleteUndefinedProperties(data);
        const global = window as any;
        const { $tm, $features } = global.Vue?.config?.globalProperties || {};

        this.$tm = $tm;
        this.$features = $features;

        // Partial sections are merged over the section defaults rather than replacing them
        APPLICATION_SECTION_KEYS.forEach((sectionKey) => {
            if (cleanDataObject[sectionKey]) {
                cleanDataObject[sectionKey] = {
                    ...(this as any)[sectionKey],
                    ...deleteUndefinedProperties(cleanDataObject[sectionKey]),
                };
            }
        });

        Object.assign(this, cleanDataObject);
    }

    // Helper methods
    public createdDateDisplay(): string {
        return dateDisplay(this.created);
    }

    public submittedDateDisplay(): string {
        return dateDisplay(this.submitted);
    }

    public completedDateDisplay(): string {
        return dateDisplay(this.completed);
    }

    public typeDisplay(): string {
        const applicationTypes = this.$tm('application.applicationTypes') || [];
        const unknownType = applicationTypes.find((translate) => translate.key === 'unknown')?.abbrev || '';
        const displayTypes = this.types?.map((type) =>
            applicationTypes.find((translate) => translate.key === type)?.abbrev || unknownType) || [];
        const display = displayTypes.join(' + ');

        return display;
    }

    public getStatusDisplay(status: string): string {
        const applicationStatusTypes = this.$tm('application.applicationStatusTypes') || [];
        const unknownStatusDisplay = applicationStatusTypes.find((translate) => translate.key === 'unknown')?.name || '';
        const statusDisplay = applicationStatusTypes.find((translate) =>
            translate.key === status)?.name || unknownStatusDisplay;

        return statusDisplay;
    }

    public applicationStatusDisplay(): string {
        return this.getStatusDisplay(this.status || '');
    }

    public getSections(): Array<ApplicationSectionSummary> {
        return [
            {
                key: ApplicationSection.PERSONAL_INFORMATION,
                applicantStatus: this.personalInformation?.applicantStatus,
            },
            {
                key: ApplicationSection.LICENSE_HISTORY,
                applicantStatus: this.licenseHistory?.applicantStatus,
            },
            {
                key: ApplicationSection.EDUCATION,
                applicantStatus: this.education?.applicantStatus,
            },
            {
                key: ApplicationSection.CONDUCT_HISTORY,
                applicantStatus: this.conductHistory?.applicantStatus,
            },
            {
                key: ApplicationSection.HOME_STATE,
                applicantStatus: this.homeState?.applicantStatus,
            },
            {
                key: ApplicationSection.ACKNOWLEDGEMENTS,
                applicantStatus: this.acknowledgements?.applicantStatus,
            },
        ];
    }

    public sectionApplicantStatuses(): Array<ApplicantSectionStatus | undefined> {
        return this.getSections().map((section) => section.applicantStatus);
    }

    public areAllSectionsCompleteForApplicant(): boolean {
        return this.sectionApplicantStatuses().every((status) => status === ApplicantSectionStatus.COMPLETE);
    }

    public sectionCount(): number {
        return this.sectionApplicantStatuses().length;
    }

    public completedSectionCount(): number {
        return this.sectionApplicantStatuses().filter((status) => status === ApplicantSectionStatus.COMPLETE).length;
    }

    public isStarted(): boolean {
        return this.status === ApplicationStatus.STARTED;
    }

    public isInReview(): boolean {
        const inReviewStatuses = [
            ApplicationStatus.SUBMITTED,
            ApplicationStatus.STAFF_REVIEW,
            ApplicationStatus.FIRST_REVIEW,
            ApplicationStatus.SECOND_REVIEW,
            ApplicationStatus.FINAL_REVIEW,
            ApplicationStatus.COMMITTEE_REVIEW,
        ];

        return inReviewStatuses.some((status) => status === this.status);
    }

    public isNeedsAttention(): boolean {
        return this.status === ApplicationStatus.AWAITING_APPLICANT;
    }

    public isApproved(): boolean {
        return this.status === ApplicationStatus.APPROVED;
    }

    public isRejected(): boolean {
        return this.status === ApplicationStatus.REJECTED;
    }

    public isDeactivated(): boolean {
        return this.status === ApplicationStatus.DEACTIVATED;
    }

    public isInternalError(): boolean {
        return this.status === ApplicationStatus.INTERNAL_ERROR;
    }

    public isEditableByApplicant(): boolean {
        return this.isStarted() || this.isNeedsAttention();
    }

    public isFeeWaived(): boolean {
        const types: Array<ApplicationType> = this.types || [];
        const paymentCompensated: Array<ApplicationType> = this.paymentCompensated || [];

        return types.length > 0 && types.every((type) => paymentCompensated.includes(type));
    }

    public isPaymentRequired(): boolean {
        return !this.isFeeWaived() && !this.isNeedsAttention();
    }

    public applicantNotes(): Array<string> {
        const sectionReviews: Array<Array<ApplicationReview> | undefined> = [
            this.personalInformation?.reviews,
            this.licenseHistory?.reviews,
            this.education?.reviews,
            this.conductHistory?.reviews,
            this.homeState?.reviews,
            this.acknowledgements?.reviews,
            this.payment?.reviews,
        ];
        const applicationNotes: Array<string> = [];
        const sectionNotes: Array<string> = [];

        this.reviews?.forEach((review: ApplicationReview) => {
            if (review.notesForApplicant) {
                applicationNotes.push(review.notesForApplicant);
            }
        });

        sectionReviews.forEach((reviews) => {
            reviews?.forEach((review) => {
                if (review.notesForApplicant) {
                    sectionNotes.push(review.notesForApplicant);
                }
            });
        });

        return (applicationNotes.length) ? applicationNotes : sectionNotes;
    }
}

// ========================================================
// =                      Serializer                      =
// ========================================================
export class ApplicationAttestationsSerializer {
    static fromServer(serverAttestations: any): Array<ApplicationAttestation> {
        const attestations: Array<ApplicationAttestation> = [];

        if (Array.isArray(serverAttestations)) {
            serverAttestations.forEach((json) => {
                const attestation: ApplicationAttestation = {
                    attestationId: json.attestationId,
                    text: json.text ?? null,
                    version: json.version,
                    value: json.value ?? null,
                };

                attestations.push(attestation);
            });
        }

        return attestations;
    }

    static toServer(attestations?: Array<ApplicationAttestation>): Array<any> {
        // The server keeps the attestation text & version that were copied when the application was created
        return (attestations || []).map((attestation) => ({
            attestationId: attestation.attestationId,
            value: attestation.value ?? null,
        }));
    }
}

export class ApplicationReviewsSerializer {
    static fromServer(serverReviews: any): Array<ApplicationReview> {
        const reviews: Array<ApplicationReview> = [];

        if (Array.isArray(serverReviews)) {
            serverReviews.forEach((json) => {
                const review: ApplicationReview = {
                    assignedDate: json.assignedDate,
                    reviewer: (json.reviewer) ? {
                        id: json.reviewer?.id,
                        firstName: json.reviewer?.firstName,
                        lastName: json.reviewer?.lastName,
                    } : undefined,
                    reviewerType: json.reviewerType,
                    reviewerStatus: json.reviewerStatus,
                    reviewDate: json.reviewCompletionDate,
                    notesForApplicant: json.notesForApplicant,
                    notesForReviewers: json.notesForReviewers,
                };

                reviews.push(review);
            });
        }

        return reviews;
    }
}

export class ApplicationLicensesSerializer {
    static fromServer(serverLicenses: any): Array<ApplicationLicense> {
        const licenses: Array<ApplicationLicense> = [];

        if (Array.isArray(serverLicenses)) {
            serverLicenses.forEach((json) => {
                const license: ApplicationLicense = {
                    state: json.state,
                    issueDate: json.issueDate,
                    licenseNumber: json.licenseNumber,
                    status: json.status,
                };

                licenses.push(license);
            });
        }

        return licenses;
    }
}

export class ApplicationFilesSerializer {
    static fromServer(serverFiles: any): Array<ApplicationFile> {
        const files: Array<ApplicationFile> = [];

        if (Array.isArray(serverFiles)) {
            serverFiles.forEach((json) => {
                const file: ApplicationFile = {
                    documentId: json.documentId,
                    filename: json.filename,
                    sizeBytes: json.sizeBytes,
                    s3Key: json.s3Key,
                    downloadUri: json.downloadUri,
                };

                files.push(file);
            });
        }

        return files;
    }

    static toServer(files?: Array<ApplicationFile>): Array<any> {
        return (files || []).map((file) => deleteUndefinedProperties({
            documentId: file.documentId || undefined,
            filename: file.filename,
            s3Key: file.s3Key || undefined,
            sizeBytes: file.sizeBytes,
        }));
    }
}

export class ApplicationAccreditingContactSerializer {
    static fromServer(json: any): ApplicationAccreditingContact | null {
        let accreditingContact: ApplicationAccreditingContact | null = null;

        if (json) {
            accreditingContact = {
                name: json.name,
                email: json.email,
                city: json.city,
                state: json.state,
                zip: json.zip,
                phone: json.phone,
            };
        }

        return accreditingContact;
    }
}

export class ApplicationConductConvictionsSerializer {
    static fromServer(serverConductConvictions: any): Array<ApplicationConductConviction> {
        const conductConvictions: Array<ApplicationConductConviction> = [];

        if (Array.isArray(serverConductConvictions)) {
            serverConductConvictions.forEach((json) => {
                const conductConviction: ApplicationConductConviction = {
                    charge: json.charge,
                    location: json.location,
                    date: json.date,
                    type: json.type,
                };

                conductConvictions.push(conductConviction);
            });
        }

        return conductConvictions;
    }
}

export class ApplicationHomeStatesSerializer {
    static fromServer(serverHomeStates: any): Array<ApplicationHomeState> {
        const homeStates: Array<ApplicationHomeState> = [];

        if (Array.isArray(serverHomeStates)) {
            serverHomeStates.forEach((json) => {
                const homeState: ApplicationHomeState = {
                    applicationType: json.applicationType,
                    state: json.state,
                    startDate: json.startDate,
                    isActiveMilitary: json.isActiveMilitary || false,
                    militaryDocuments: ApplicationFilesSerializer.fromServer(json.militaryDocuments),
                };

                homeStates.push(homeState);
            });
        }

        return homeStates;
    }
}

export interface ApplicationSubmitRequest {
    requestId?: string | null;
    opaqueData?: {
        dataDescriptor?: string;
        dataValue?: string;
    } | null;
}

export class ApplicationSubmitSerializer {
    static toServer({ requestId, opaqueData }: ApplicationSubmitRequest = {}): any {
        const { dataDescriptor, dataValue } = opaqueData || {};

        // Order information is omitted when every selected type is payment compensated
        return deleteUndefinedProperties({
            requestId: requestId || undefined,
            orderInformation: (dataDescriptor && dataValue) ? {
                opaqueData: { dataDescriptor, dataValue },
            } : undefined,
        });
    }
}

export class ApplicationSerializer {
    static fromServer(json: any): Application {
        const applicationData = {
            id: json.id,
            created: json.created,
            submitted: json.submitted,
            completed: json.completed,
            types: json.types || [],
            isRenewal: json.isRenewal || false,
            status: json.status,
            reviews: ApplicationReviewsSerializer.fromServer(json.reviews),
            paymentCompensated: json.paymentCompensated || [],
            authorizationPayment: (json.authorizationPayment) ? {
                transactionId: json.authorizationPayment.transactionId || null,
                paidAt: json.authorizationPayment.paidAt || null,
                amount: json.authorizationPayment.amount || null,
                paidTypes: json.authorizationPayment.paidTypes || [],
                compensatedTypes: json.authorizationPayment.compensatedTypes || [],
            } : null,
            personalInformation: {
                applicantStatus: json.personalInformation?.calculatedSectionStatusForApplicant,
                reviewStatus: json.personalInformation?.reviewStatus,
                reviews: ApplicationReviewsSerializer.fromServer(json.personalInformation?.reviews),
                firstName: json.personalInformation?.firstName,
                middleName: json.personalInformation?.middleName,
                lastName: json.personalInformation?.lastName,
                suffix: json.personalInformation?.suffix,
                phone: json.personalInformation?.phone,
                altPhone: json.personalInformation?.altPhone,
                dob: json.personalInformation?.dob,
                ssnLastFour: json.personalInformation?.ssnLastFour,
                npi: json.personalInformation?.npi,
                gender: json.personalInformation?.gender,
                professionalName: json.personalInformation?.professionalName,
                citizenship: json.personalInformation?.citizenship,
                placeOfBirth: json.personalInformation?.placeOfBirth,
                languages: json.personalInformation?.languages || [],
                mailingAddress1: json.personalInformation?.mailingAddress1,
                mailingAddress2: json.personalInformation?.mailingAddress2,
                mailingCity: json.personalInformation?.mailingCity,
                mailingState: json.personalInformation?.mailingState,
                mailingZip: json.personalInformation?.mailingZip,
            },
            licenseHistory: {
                applicantStatus: json.licenseHistory?.calculatedSectionStatusForApplicant,
                reviewStatus: json.licenseHistory?.reviewStatus,
                reviews: ApplicationReviewsSerializer.fromServer(json.licenseHistory?.reviews),
                ePassport: {
                    mobilityNumber: json.licenseHistory?.ePassport?.mobilityNumber || null,
                    issueDate: json.licenseHistory?.ePassport?.issueDate || null,
                },
                ipc: {
                    mobilityNumber: json.licenseHistory?.ipc?.mobilityNumber || null,
                    issueDate: json.licenseHistory?.ipc?.issueDate || null,
                },
                licenses: ApplicationLicensesSerializer.fromServer(json.licenseHistory?.licenses),
            },
            education: {
                applicantStatus: json.education?.calculatedSectionStatusForApplicant,
                reviewStatus: json.education?.reviewStatus,
                reviews: ApplicationReviewsSerializer.fromServer(json.education?.reviews),
                nameAtTime: json.education?.nameAtTime,
                institution: json.education?.institution,
                city: json.education?.city,
                state: json.education?.state,
                degreeType: json.education?.degreeType,
                program: json.education?.program,
                department: json.education?.department,
                conferredDate: json.education?.conferredDate,
                isCompleted: json.education?.isCompleted ?? null,
                accreditingBody: json.education?.accreditingBody,
                accreditingYear: json.education?.accreditingYear,
                isAccreditedByAuthority: json.education?.isAccreditedByAuthority ?? null,
                isProgramEquivalent: json.education?.isProgramEquivalent ?? null,
                accreditingContact: ApplicationAccreditingContactSerializer
                    .fromServer(json.education?.accreditingContact),
                hasResidence: json.education?.hasResidence ?? null,
                transcripts: ApplicationFilesSerializer.fromServer(json.education?.transcripts),
                attestations: ApplicationAttestationsSerializer.fromServer(json.education?.attestations),
            },
            conductHistory: {
                applicantStatus: json.conductHistory?.calculatedSectionStatusForApplicant,
                reviewStatus: json.conductHistory?.reviewStatus,
                reviews: ApplicationReviewsSerializer.fromServer(json.conductHistory?.reviews),
                attestations: ApplicationAttestationsSerializer.fromServer(json.conductHistory?.attestations),
                convictions: ApplicationConductConvictionsSerializer.fromServer(json.conductHistory?.convictions),
                notes: json.conductHistory?.notes,
                documents: ApplicationFilesSerializer.fromServer(json.conductHistory?.documents),
            },
            homeState: {
                applicantStatus: json.homeState?.calculatedSectionStatusForApplicant,
                reviewStatus: json.homeState?.reviewStatus,
                reviews: ApplicationReviewsSerializer.fromServer(json.homeState?.reviews),
                applicationTypes: ApplicationHomeStatesSerializer.fromServer(json.homeState?.applicationTypes),
                attestations: ApplicationAttestationsSerializer.fromServer(json.homeState?.attestations),
            },
            acknowledgements: {
                applicantStatus: json.acknowledgements?.calculatedSectionStatusForApplicant,
                reviewStatus: json.acknowledgements?.reviewStatus,
                reviews: ApplicationReviewsSerializer.fromServer(json.acknowledgements?.reviews),
                attestations: ApplicationAttestationsSerializer.fromServer(json.acknowledgements?.attestations),
                signatureName: json.acknowledgements?.signatureName,
            },
            payment: {
                applicantStatus: json.payment?.calculatedSectionStatusForApplicant,
                reviewStatus: json.payment?.reviewStatus,
                reviews: ApplicationReviewsSerializer.fromServer(json.payment?.reviews),
                attestations: ApplicationAttestationsSerializer.fromServer(json.payment?.attestations),
            },
        };

        return new Application(applicationData);
    }

    // The server PATCH treats an omitted field as unchanged, so unanswered booleans are omitted & strings clear with ""
    static toServer(applicationModel: Application): any {
        const {
            personalInformation,
            licenseHistory,
            education,
            conductHistory,
            homeState,
            acknowledgements,
            payment,
        }: InterfaceApplicationCreate = applicationModel;
        const toString = (value?: string | null): string => value ?? '';
        const toBoolean = (value?: boolean | null): boolean | undefined => (
            (typeof value === 'boolean') ? value : undefined
        );

        return {
            personalInformation: {
                firstName: toString(personalInformation?.firstName),
                middleName: toString(personalInformation?.middleName),
                lastName: toString(personalInformation?.lastName),
                suffix: toString(personalInformation?.suffix),
                phone: toString(personalInformation?.phone),
                altPhone: toString(personalInformation?.altPhone),
                dob: toString(personalInformation?.dob),
                ssnLastFour: toString(personalInformation?.ssnLastFour),
                npi: toString(personalInformation?.npi),
                gender: toString(personalInformation?.gender),
                professionalName: toString(personalInformation?.professionalName),
                citizenship: toString(personalInformation?.citizenship),
                placeOfBirth: toString(personalInformation?.placeOfBirth),
                languages: personalInformation?.languages || [],
                mailingAddress1: toString(personalInformation?.mailingAddress1),
                mailingAddress2: toString(personalInformation?.mailingAddress2),
                mailingCity: toString(personalInformation?.mailingCity),
                mailingState: toString(personalInformation?.mailingState),
                mailingZip: toString(personalInformation?.mailingZip),
            },
            licenseHistory: {
                ePassport: {
                    mobilityNumber: toString(licenseHistory?.ePassport?.mobilityNumber),
                    issueDate: toString(licenseHistory?.ePassport?.issueDate),
                },
                ipc: {
                    mobilityNumber: toString(licenseHistory?.ipc?.mobilityNumber),
                    issueDate: toString(licenseHistory?.ipc?.issueDate),
                },
                licenses: (licenseHistory?.licenses || []).map((license) => deleteUndefinedProperties({
                    state: toString(license.state),
                    issueDate: toString(license.issueDate),
                    licenseNumber: toString(license.licenseNumber),
                    status: license.status || undefined,
                })),
            },
            education: deleteUndefinedProperties({
                nameAtTime: toString(education?.nameAtTime),
                institution: toString(education?.institution),
                city: toString(education?.city),
                state: toString(education?.state),
                degreeType: toString(education?.degreeType),
                program: toString(education?.program),
                department: toString(education?.department),
                conferredDate: toString(education?.conferredDate),
                isCompleted: toBoolean(education?.isCompleted),
                accreditingBody: toString(education?.accreditingBody),
                accreditingYear: toString(education?.accreditingYear),
                isAccreditedByAuthority: toBoolean(education?.isAccreditedByAuthority),
                isProgramEquivalent: toBoolean(education?.isProgramEquivalent),
                accreditingContact: {
                    name: toString(education?.accreditingContact?.name),
                    email: toString(education?.accreditingContact?.email),
                    city: toString(education?.accreditingContact?.city),
                    state: toString(education?.accreditingContact?.state),
                    zip: toString(education?.accreditingContact?.zip),
                    phone: toString(education?.accreditingContact?.phone),
                },
                hasResidence: toBoolean(education?.hasResidence),
                transcripts: ApplicationFilesSerializer.toServer(education?.transcripts),
                attestations: ApplicationAttestationsSerializer.toServer(education?.attestations),
            }),
            conductHistory: {
                attestations: ApplicationAttestationsSerializer.toServer(conductHistory?.attestations),
                convictions: (conductHistory?.convictions || []).map((conviction) => ({
                    charge: toString(conviction.charge),
                    location: toString(conviction.location),
                    date: toString(conviction.date),
                    type: toString(conviction.type),
                })),
                notes: toString(conductHistory?.notes),
                documents: ApplicationFilesSerializer.toServer(conductHistory?.documents),
            },
            homeState: {
                applicationTypes: (homeState?.applicationTypes || []).map((homeStateType) => deleteUndefinedProperties({
                    applicationType: homeStateType.applicationType,
                    state: toString(homeStateType.state),
                    startDate: toString(homeStateType.startDate),
                    isActiveMilitary: toBoolean(homeStateType.isActiveMilitary),
                    militaryDocuments: ApplicationFilesSerializer.toServer(homeStateType.militaryDocuments),
                })),
                attestations: ApplicationAttestationsSerializer.toServer(homeState?.attestations),
            },
            acknowledgements: {
                attestations: ApplicationAttestationsSerializer.toServer(acknowledgements?.attestations),
                signatureName: toString(acknowledgements?.signatureName),
            },
            payment: {
                attestations: ApplicationAttestationsSerializer.toServer(payment?.attestations),
            },
        };
    }
}
