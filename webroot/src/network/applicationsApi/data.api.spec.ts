//
//  data.api.spec.ts
//  CompactConnect
//
//  Created by InspiringApps on 12/17/2026.
//

import { expect } from 'chai';
import sinon from 'sinon';
import { Application, ApplicationStatus, ApplicationType } from '@models/Application/Application.model';
import { CompactType } from '@models/Compact/Compact.model';
import {
    applicationsDataApi,
    ApplicationPendingTimeoutError,
    pendingPollConfig
} from '@network/applicationsApi/data.api';

const applicationsPath = `/v1/compacts/${CompactType.PSYPACT}/provider-users/applications`;

const originalPollConfig = { ...pendingPollConfig };

const applicationWithStatus = (status: ApplicationStatus): Application => ({ status } as Application);

describe('Applications API pending poll', () => {
    afterEach(() => {
        pendingPollConfig.intervalMs = originalPollConfig.intervalMs;
        pendingPollConfig.maxAttempts = originalPollConfig.maxAttempts;
        pendingPollConfig.deadlineMs = originalPollConfig.deadlineMs;
        sinon.restore();
    });

    it('should retry a failed status GET and return the application once it reaches the expected status', async () => {
        pendingPollConfig.intervalMs = 0;
        pendingPollConfig.maxAttempts = 5;
        pendingPollConfig.deadlineMs = 60000;
        const getStub = sinon.stub(applicationsDataApi, 'getAuthenticatedLicenseeApplication');

        getStub.onFirstCall().rejects(new Error('network'));
        getStub.onSecondCall().resolves(applicationWithStatus(ApplicationStatus.STAFF_REVIEW));

        const application = await applicationsDataApi.pollApplicationStatus('app-1', ApplicationStatus.STAFF_REVIEW);

        expect(getStub.callCount).to.equal(2);
        expect(application.status).to.equal(ApplicationStatus.STAFF_REVIEW);
    });

    it('should throw a pending timeout when status GETs keep failing', async () => {
        pendingPollConfig.intervalMs = 0;
        pendingPollConfig.maxAttempts = 3;
        pendingPollConfig.deadlineMs = 60000;
        const getStub = sinon.stub(applicationsDataApi, 'getAuthenticatedLicenseeApplication');
        let thrownError: ApplicationPendingTimeoutError | null = null;

        getStub.rejects(new Error('network'));

        try {
            await applicationsDataApi.pollApplicationStatus('app-1', ApplicationStatus.STAFF_REVIEW);
        } catch (error) {
            thrownError = error as ApplicationPendingTimeoutError;
        }

        expect(getStub.callCount).to.equal(3);
        expect(thrownError).to.be.an.instanceof(ApplicationPendingTimeoutError);
        expect(thrownError?.isPendingTimeout).to.equal(true);
        expect(thrownError?.applicationId).to.equal('app-1');
        expect(thrownError?.expectedStatus).to.equal(ApplicationStatus.STAFF_REVIEW);
        expect(thrownError?.message).to.equal('Application app-1 is still processing');
    });

    it('should throw a pending timeout when the overall deadline is reached before the attempt limit', async () => {
        pendingPollConfig.intervalMs = 25;
        pendingPollConfig.maxAttempts = 15;
        pendingPollConfig.deadlineMs = 10;
        const getStub = sinon.stub(applicationsDataApi, 'getAuthenticatedLicenseeApplication');
        let thrownError: ApplicationPendingTimeoutError | null = null;

        getStub.resolves(applicationWithStatus(ApplicationStatus.STARTED));

        try {
            await applicationsDataApi.pollApplicationStatus('app-1', ApplicationStatus.STAFF_REVIEW);
        } catch (error) {
            thrownError = error as ApplicationPendingTimeoutError;
        }

        expect(getStub.called).to.equal(false);
        expect(thrownError).to.be.an.instanceof(ApplicationPendingTimeoutError);
        expect(thrownError?.applicationId).to.equal('app-1');
        expect(thrownError?.expectedStatus).to.equal(ApplicationStatus.STAFF_REVIEW);
    });
    it('should throw a pending timeout when polling starts after the deadline', async () => {
        const getStub = sinon.stub(applicationsDataApi, 'getAuthenticatedLicenseeApplication');
        let thrownError: ApplicationPendingTimeoutError | null = null;

        try {
            await applicationsDataApi.pollApplicationStatus(
                'app-1',
                ApplicationStatus.STAFF_REVIEW,
                1,
                Date.now() - pendingPollConfig.deadlineMs
            );
        } catch (error) {
            thrownError = error as ApplicationPendingTimeoutError;
        }

        expect(getStub.called).to.equal(false);
        expect(thrownError).to.be.an.instanceof(ApplicationPendingTimeoutError);
        expect(thrownError?.applicationId).to.equal('app-1');
    });
    it('should throw a pending timeout when the status stays unchanged through the attempt limit', async () => {
        pendingPollConfig.intervalMs = 0;
        pendingPollConfig.maxAttempts = 2;
        pendingPollConfig.deadlineMs = 60000;
        const getStub = sinon.stub(applicationsDataApi, 'getAuthenticatedLicenseeApplication');
        let thrownError: ApplicationPendingTimeoutError | null = null;

        getStub.resolves(applicationWithStatus(ApplicationStatus.STARTED));

        try {
            await applicationsDataApi.pollApplicationStatus('app-1', ApplicationStatus.STAFF_REVIEW);
        } catch (error) {
            thrownError = error as ApplicationPendingTimeoutError;
        }

        expect(getStub.callCount).to.equal(2);
        expect(thrownError).to.be.an.instanceof(ApplicationPendingTimeoutError);
        expect(thrownError?.expectedStatus).to.equal(ApplicationStatus.STAFF_REVIEW);
    });
    it('should throw a pending timeout when a failed status GET finishes after the deadline', async () => {
        pendingPollConfig.intervalMs = 10;
        pendingPollConfig.maxAttempts = 5;
        pendingPollConfig.deadlineMs = 50;
        const clock = sinon.useFakeTimers();
        const getStub = sinon.stub(applicationsDataApi, 'getAuthenticatedLicenseeApplication');
        let thrownError: ApplicationPendingTimeoutError | null = null;

        getStub.callsFake(() => new Promise((_resolve, reject) => {
            setTimeout(() => reject(new Error('network')), 40);
        }));

        const pending = applicationsDataApi.pollApplicationStatus('app-1', ApplicationStatus.STAFF_REVIEW);
        const result = pending.then(
            () => null,
            (error) => error as ApplicationPendingTimeoutError
        );

        await clock.tickAsync(10);
        await clock.tickAsync(40);
        thrownError = await result;

        expect(getStub.calledOnce).to.equal(true);
        expect(thrownError).to.be.an.instanceof(ApplicationPendingTimeoutError);
        expect(thrownError?.applicationId).to.equal('app-1');
    });
});
describe('Applications API requests', () => {
    afterEach(() => {
        pendingPollConfig.intervalMs = originalPollConfig.intervalMs;
        pendingPollConfig.maxAttempts = originalPollConfig.maxAttempts;
        pendingPollConfig.deadlineMs = originalPollConfig.deadlineMs;
        sinon.restore();
    });

    it('should register the request and response interceptors', () => {
        const requestUse = sinon.stub(applicationsDataApi.api.interceptors.request, 'use');
        const responseUse = sinon.stub(applicationsDataApi.api.interceptors.response, 'use');

        applicationsDataApi.initInterceptors({}, {});

        expect(requestUse.calledOnce).to.equal(true);
        expect(responseUse.calledOnce).to.equal(true);
        expect(requestUse.firstCall.args[0]).to.be.a('function');
        expect(requestUse.firstCall.args[1]).to.be.a('function');
        expect(responseUse.firstCall.args[0]).to.be.a('function');
        expect(responseUse.firstCall.args[1]).to.be.a('function');
    });
    it('should get licensee applications from a populated response and an empty response', async () => {
        const getStub = sinon.stub(applicationsDataApi.api, 'get');

        getStub.onFirstCall().resolves({
            items: [{ id: 'app-1', status: ApplicationStatus.STARTED }],
            pagination: { prevLastKey: 'prev', lastKey: 'next' },
        });
        getStub.onSecondCall().resolves(null);

        const populated = await applicationsDataApi.getAuthenticatedLicenseeApplications();
        const empty = await applicationsDataApi.getAuthenticatedLicenseeApplications();

        expect(getStub.firstCall.args[0]).to.equal(applicationsPath);
        expect(getStub.firstCall.args[1]).to.deep.equal({ params: { pageSize: 100 }});
        expect(populated.prevLastKey).to.equal('prev');
        expect(populated.lastKey).to.equal('next');
        expect(populated.applications).to.have.length(1);
        expect(populated.applications[0]).to.be.an.instanceof(Application);
        expect(populated.applications[0].id).to.equal('app-1');
        expect(empty).to.deep.equal({
            prevLastKey: undefined,
            lastKey: undefined,
            applications: [],
        });
    });
    it('should get one licensee application', async () => {
        const getStub = sinon.stub(applicationsDataApi.api, 'get').resolves({
            id: 'app-1',
            status: ApplicationStatus.STARTED,
        });

        const application = await applicationsDataApi.getAuthenticatedLicenseeApplication('app-1');

        expect(getStub.calledOnceWith(`${applicationsPath}/app-1`)).to.equal(true);
        expect(application).to.be.an.instanceof(Application);
        expect(application.id).to.equal('app-1');
        expect(application.status).to.equal(ApplicationStatus.STARTED);
    });
    it('should create an application from a completed response and poll a pending response', async () => {
        pendingPollConfig.intervalMs = 0;
        const postStub = sinon.stub(applicationsDataApi.api, 'post');
        const getStub = sinon.stub(applicationsDataApi.api, 'get');

        postStub.onFirstCall().resolves({ id: 'app-2', status: ApplicationStatus.STARTED });
        postStub.onSecondCall().resolves({
            pending: true,
            id: 'app-1',
            expectedStatus: ApplicationStatus.STARTED,
        });
        getStub.resolves({ id: 'app-1', status: ApplicationStatus.STARTED });

        const created = await applicationsDataApi.createAuthenticatedLicenseeApplication({
            types: ['apit'],
            isRenewal: false,
        });
        const pending = await applicationsDataApi.createAuthenticatedLicenseeApplication({
            types: ['tap'],
            isRenewal: false,
        });

        expect(postStub.firstCall.args[0]).to.equal(applicationsPath);
        expect(postStub.firstCall.args[1]).to.deep.equal({ types: ['apit'], isRenewal: false });
        expect(created.id).to.equal('app-2');
        expect(pending.id).to.equal('app-1');
        expect(pending.status).to.equal(ApplicationStatus.STARTED);
        expect(getStub.calledOnceWith(`${applicationsPath}/app-1`)).to.equal(true);
    });
    it('should treat a missing create response as an empty application', async () => {
        sinon.stub(applicationsDataApi.api, 'post').resolves(null);
        let thrownError: Error | null = null;

        try {
            await applicationsDataApi.createAuthenticatedLicenseeApplication({});
        } catch (error) {
            thrownError = error as Error;
        }

        expect(thrownError).to.be.an('error');
    });
    it('should update an application and allow an empty update body', async () => {
        const patchStub = sinon.stub(applicationsDataApi.api, 'patch');

        patchStub.onFirstCall().resolves({
            id: 'app-1',
            status: ApplicationStatus.STARTED,
            personalInformation: { firstName: 'Ada' },
        });
        patchStub.onSecondCall().resolves({});

        const updated = await applicationsDataApi.updateAuthenticatedLicenseeApplication({
            id: 'app-1',
            personalInformation: { firstName: 'Ada' },
        });
        const empty = await applicationsDataApi.updateAuthenticatedLicenseeApplication();

        expect(patchStub.firstCall.args[0]).to.equal(`${applicationsPath}/app-1`);
        expect(patchStub.firstCall.args[1]).to.deep.equal({ personalInformation: { firstName: 'Ada' }});
        expect(updated.personalInformation.firstName).to.equal('Ada');
        expect(patchStub.secondCall.args[0]).to.equal(`${applicationsPath}/undefined`);
        expect(patchStub.secondCall.args[1]).to.deep.equal({});
        expect(empty).to.be.an.instanceof(Application);
    });
    it('should submit an application with payment data and with the default empty body', async () => {
        const postStub = sinon.stub(applicationsDataApi.api, 'post').resolves({
            id: 'app-1',
            status: ApplicationStatus.STAFF_REVIEW,
        });

        const paid = await applicationsDataApi.submitAuthenticatedLicenseeApplication('app-1', {
            requestId: 'request-1',
            opaqueData: { dataDescriptor: 'descriptor', dataValue: 'value' },
        });
        const compensated = await applicationsDataApi.submitAuthenticatedLicenseeApplication('app-1');

        expect(postStub.firstCall.args[0]).to.equal(`${applicationsPath}/app-1/payment`);
        expect(postStub.firstCall.args[1]).to.deep.equal({
            requestId: 'request-1',
            orderInformation: {
                opaqueData: { dataDescriptor: 'descriptor', dataValue: 'value' },
            },
        });
        expect(paid.status).to.equal(ApplicationStatus.STAFF_REVIEW);
        expect(postStub.secondCall.args[1]).to.deep.equal({});
        expect(compensated.id).to.equal('app-1');
    });
    it('should resubmit an application', async () => {
        const postStub = sinon.stub(applicationsDataApi.api, 'post').resolves({
            id: 'app-1',
            status: ApplicationStatus.FIRST_REVIEW,
        });

        const application = await applicationsDataApi.resubmitAuthenticatedLicenseeApplication('app-1', 'request-2');

        expect(postStub.calledOnceWith(`${applicationsPath}/app-1/resubmit`, { requestId: 'request-2' })).to.equal(true);
        expect(application.status).to.equal(ApplicationStatus.FIRST_REVIEW);
    });
    it('should post an application document upload intent', async () => {
        const uploadIntent = { documentUploadFields: [{ key: 'file-key' }] };
        const postStub = sinon.stub(applicationsDataApi.api, 'post').resolves(uploadIntent);
        const request = { applicationId: 'app-1', fileNames: ['transcript.pdf'] };

        const response = await applicationsDataApi.postUploadApplicationDocumentIntent(request);

        expect(postStub.calledOnceWith('/v1/provider-users/me/applications/documents', request)).to.equal(true);
        expect(response).to.equal(uploadIntent);
    });
    it('should get application configuration from the server and from an empty response', async () => {
        const getStub = sinon.stub(applicationsDataApi.api, 'get');

        getStub.onFirstCall().resolves({
            compact: 'server-compact',
            applicationFees: [{ applicationType: 'apit', amount: 100 }],
            isSandbox: true,
            paymentProcessorPublicFields: {
                apiLoginId: 'login-id',
                publicClientKey: 'client-key',
            },
        });
        getStub.onSecondCall().resolves(null);

        const configured = await applicationsDataApi.getApplicationConfig(CompactType.PSYPACT);
        const empty = await applicationsDataApi.getApplicationConfig(CompactType.PSYPACT);

        expect(getStub.alwaysCalledWith(`${applicationsPath}/configuration`)).to.equal(true);
        expect(configured.compactType).to.equal('server-compact');
        expect(configured.feeForType(ApplicationType.APIT)).to.equal(100);
        expect(configured.paymentSdkConfig).to.deep.equal({
            loginId: 'login-id',
            clientKey: 'client-key',
            isSandboxMode: true,
        });
        expect(empty.compactType).to.equal(CompactType.PSYPACT);
        expect(empty.fees).to.deep.equal({});
        expect(empty.paymentSdkConfig).to.deep.equal({
            loginId: '',
            clientKey: '',
            isSandboxMode: false,
        });
    });
});
