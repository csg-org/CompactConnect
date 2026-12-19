//
//  data.api.ts
//  CompactConnect
//
//  Created by InspiringApps on 11/3/2026.
//

import axios, { AxiosInstance } from 'axios';
import {
    requestError,
    requestSuccess,
    responseSuccess,
    responseError
} from '@network/applicationsApi/interceptors';
import { config as envConfig } from '@plugins/EnvConfig/envConfig.plugin';
import { CompactType } from '@models/Compact/Compact.model';
import {
    Application,
    ApplicationSection,
    ApplicationSerializer,
    ApplicationSubmitRequest,
    ApplicationSubmitSerializer,
    ApplicationType
} from '@models/Application/Application.model';
import { ApplicationConfigSerializer } from '@models/ApplicationConfig/ApplicationConfig.model';

export interface DataApiInterface {
    api: AxiosInstance;
}

export interface ApplicationDocumentUploadIntentRequest {
    section: ApplicationSection;
    fileNames: Array<string>;
    applicationType?: ApplicationType;
}

export const pendingPollConfig = {
    intervalMs: 2000,
    maxAttempts: 15,
    deadlineMs: 60000,
};

export class ApplicationPendingTimeoutError extends Error {
    public isPendingTimeout = true;
    public applicationId: string;
    public expectedStatus: string;

    constructor(applicationId: string, expectedStatus: string) {
        super(`Application ${applicationId} is still processing`);
        this.name = 'ApplicationPendingTimeoutError';
        this.applicationId = applicationId;
        this.expectedStatus = expectedStatus;
    }
}

const licenseeApplicationsPath = `/v1/compacts/${CompactType.PSYPACT}/provider-users/applications`;

export const documentUploadTimeoutMs = 60000;

export class ApplicationsDataApi implements DataApiInterface {
    api: AxiosInstance;

    public constructor() {
        // Initial Axios config
        this.api = axios.create({
            baseURL: envConfig.apiUrlUserPsypact,
            timeout: 30000,
            headers: {
                'Cache-Control': 'no-cache',
                Accept: 'application/json',
                get: {
                    Accept: 'application/json',
                },
                post: {
                    'Content-Type': 'application/json',
                },
                put: {
                    'Content-Type': 'application/json',
                },
                patch: {
                    'Content-Type': 'application/json',
                },
            },
        });
    }

    /**
     * Attach Axios interceptors with injected contexts.
     * https://github.com/axios/axios#interceptors
     * @param {Router} router
     * @param {Store}  store
     */
    public initInterceptors(router, store) {
        const requestSuccessInterceptor = requestSuccess(store);
        const requestErrorInterceptor = requestError();
        const responseSuccessInterceptor = responseSuccess();
        const responseErrorInterceptor = responseError(router);

        // Request Interceptors
        this.api.interceptors.request.use(
            requestSuccessInterceptor,
            requestErrorInterceptor
        );
        // Response Interceptors
        this.api.interceptors.response.use(
            responseSuccessInterceptor,
            responseErrorInterceptor
        );
    }

    /**
     * Resolve an application server response, polling when the server has accepted the request asynchronously (HTTP 202).
     * @param  {object}               serverResponse The application or pending server response.
     * @return {Promise<Application>}                An Application model instance.
     */
    public async resolveApplicationResponse(serverResponse: any): Promise<Application> {
        const { pending, id: applicationId, expectedStatus } = serverResponse || {};

        return (pending)
            ? this.pollApplicationStatus(applicationId, expectedStatus)
            : ApplicationSerializer.fromServer(serverResponse);
    }

    /**
     * Poll an application until it reaches the expected status.
     * A failed status GET is retried. No new poll attempt is started after maxAttempts or deadlineMs
     * (measured from when polling began; an already in-flight GET may still complete up to the Axios timeout),
     * after which ApplicationPendingTimeoutError is thrown.
     * @param  {string}               applicationId  The application ID.
     * @param  {string}               expectedStatus The status the server expects the application to reach.
     * @param  {number}               [attempt=1]    The current poll attempt.
     * @param  {number}               [startedAt]    The timestamp when polling began.
     * @return {Promise<Application>}                An Application model instance.
     */
    public async pollApplicationStatus(
        applicationId: string,
        expectedStatus: string,
        attempt = 1,
        startedAt = Date.now()
    ): Promise<Application> {
        const isPastDeadline = () => (Date.now() - startedAt) >= pendingPollConfig.deadlineMs;
        const pendingTimeout = () => new ApplicationPendingTimeoutError(applicationId, expectedStatus);

        if (isPastDeadline()) {
            throw pendingTimeout();
        }

        await new Promise((resolve) => { setTimeout(resolve, pendingPollConfig.intervalMs); });

        if (isPastDeadline()) {
            throw pendingTimeout();
        }

        try {
            const application = await this.getAuthenticatedLicenseeApplication(applicationId);

            if (application.status === expectedStatus) {
                return application;
            }
        } catch {
            if (attempt >= pendingPollConfig.maxAttempts || isPastDeadline()) {
                throw pendingTimeout();
            }

            return this.pollApplicationStatus(applicationId, expectedStatus, attempt + 1, startedAt);
        }

        if (attempt >= pendingPollConfig.maxAttempts || isPastDeadline()) {
            throw pendingTimeout();
        }

        return this.pollApplicationStatus(applicationId, expectedStatus, attempt + 1, startedAt);
    }

    /**
     * GET Authenticated Licensee User applications.
     * @return {Promise<object>} Response pagination metadata + an array of Application model instances.
     */
    public async getAuthenticatedLicenseeApplications() {
        const serverResponse: any = await this.api.get(licenseeApplicationsPath, {
            params: { pageSize: 100 },
        });
        const { items = [], pagination = {}} = serverResponse || {};
        const { prevLastKey, lastKey } = pagination;
        const response = {
            prevLastKey,
            lastKey,
            applications: items.map((serverItem) => ApplicationSerializer.fromServer(serverItem)),
        };

        return response;
    }

    /**
     * GET Authenticated Licensee User application by ID.
     * @param  {string}               applicationId The application ID.
     * @return {Promise<Application>}               An Application model instance.
     */
    public async getAuthenticatedLicenseeApplication(applicationId: string) {
        const serverResponse: any = await this.api.get(`${licenseeApplicationsPath}/${applicationId}`);
        const response = ApplicationSerializer.fromServer(serverResponse);

        return response;
    }

    /**
     * POST Create Authenticated Licensee User application.
     * @param  {object}               data The application request data.
     * @return {Promise<Application>}      An Application model instance.
     */
    public async createAuthenticatedLicenseeApplication(data: object) {
        const serverResponse: any = await this.api.post(licenseeApplicationsPath, data);

        return this.resolveApplicationResponse(serverResponse);
    }

    /**
     * PATCH Update Authenticated Licensee User application.
     * @param  {object}               data The application request data (application ID + updated section data).
     * @return {Promise<Application>}      An Application model instance.
     */
    public async updateAuthenticatedLicenseeApplication(data: any = {}) {
        const { id: applicationId, ...sectionData } = data;
        const serverResponse: any = await this.api.patch(`${licenseeApplicationsPath}/${applicationId}`, sectionData);
        const response = ApplicationSerializer.fromServer(serverResponse);

        return response;
    }

    /**
     * POST Submit Authenticated Licensee User application (charges the application fee when one is due).
     * @param  {string}                   applicationId The application ID.
     * @param  {ApplicationSubmitRequest} data          The idempotency request ID + payment data.
     * @return {Promise<Application>}                   An Application model instance.
     */
    public async submitAuthenticatedLicenseeApplication(applicationId: string, data: ApplicationSubmitRequest = {}) {
        const serverResponse: any = await this.api.post(
            `${licenseeApplicationsPath}/${applicationId}/payment`,
            ApplicationSubmitSerializer.toServer(data)
        );

        return this.resolveApplicationResponse(serverResponse);
    }

    /**
     * POST Resubmit Authenticated Licensee User application (after staff requested changes).
     * @param  {string}               applicationId The application ID.
     * @param  {string}               requestId     The idempotency request ID.
     * @return {Promise<Application>}               An Application model instance.
     */
    public async resubmitAuthenticatedLicenseeApplication(applicationId: string, requestId: string) {
        const serverResponse: any = await this.api.post(
            `${licenseeApplicationsPath}/${applicationId}/resubmit`,
            ApplicationSubmitSerializer.toServer({ requestId })
        );

        return this.resolveApplicationResponse(serverResponse);
    }

    /**
     * POST Authenticated Licensee User application document upload intent.
     * Stores the S3 key on the section and returns presigned S3 upload details per file.
     * @param  {string}                                   applicationId The application ID.
     * @param  {ApplicationDocumentUploadIntentRequest}   data          Section, fileNames, and optional applicationType.
     * @return {Promise<object>}                                        The upload intent response with documents[].
     */
    public async postUploadApplicationDocumentIntent(
        applicationId: string,
        data: ApplicationDocumentUploadIntentRequest
    ) {
        const serverResponse: any = await this.api.post(`${licenseeApplicationsPath}/${applicationId}/documents`, data);

        return serverResponse;
    }

    /**
     * POST Upload Authenticated Licensee User application document bytes directly to S3.
     * Copies all returned upload.fields onto multipart FormData and appends the file last.
     * @param  {string}                 postUrl      The presigned S3 upload URL.
     * @param  {Record<string, string>} uploadFields Presigned S3 policy fields returned by POST .../documents.
     * @param  {File}                   file         The file to upload.
     * @return {Promise<object>}                     The raw Axios response (HTTP 204 on success).
     */
    public async postUploadApplicationDocument(
        postUrl: string,
        uploadFields: Record<string, string>,
        file: File
    ) {
        const formData = new FormData();

        Object.entries(uploadFields || {}).forEach(([field, value]) => {
            if (value !== undefined && value !== null) {
                formData.append(field, value);
            }
        });
        formData.append('file', file);

        return axios.post(postUrl, formData, {
            timeout: documentUploadTimeoutMs,
            headers: {
                Accept: '*/*',
            },
        });
    }

    /**
     * DELETE Authenticated Licensee User application document.
     * @param  {string}               applicationId The application ID.
     * @param  {string}               documentId    The document ID.
     * @return {Promise<Application>}               The updated Application model instance.
     */
    public async deleteApplicationDocument(applicationId: string, documentId: string) {
        const serverResponse: any = await this.api.delete(
            `${licenseeApplicationsPath}/${applicationId}/documents/${documentId}`
        );
        const response = ApplicationSerializer.fromServer(serverResponse);

        return response;
    }

    /**
     * GET Application configuration for a compact.
     * @param  {string}                     compact A compact type.
     * @return {Promise<ApplicationConfig>}         An ApplicationConfig model instance.
     */
    public async getApplicationConfig(compact: string) {
        const serverResponse: any = await this.api.get(`${licenseeApplicationsPath}/configuration`);
        const response = ApplicationConfigSerializer.fromServer({
            compact,
            ...(serverResponse || {}),
        });

        return response;
    }
}

export const applicationsDataApi = new ApplicationsDataApi();
