//
//  HomeState.spec.ts
//  CompactConnect
//
//  Created by InspiringApps on 11/24/2026.
//

import chaiMatchPattern from 'chai-match-pattern';
import { use, expect } from 'chai';
import sinon from 'sinon';
import { mountFull, mountShallow } from '@tests/helpers/setup';
import HomeState from '@pages/Applications/HomeState/HomeState.vue';
import { CompactSerializer, CompactType } from '@models/Compact/Compact.model';
import { ApplicationSection } from '@models/Application/Application.model';
import { dataApi as mockDataApi } from '@network/mocks/mock.data.api';
import store from '@store/index';
import { nextTick } from 'vue';
import _ from 'lodash';

use(chaiMatchPattern);

const homeStateAttestationKey = 'attestation-comply-with-state-requirements';

const mountPage = async (applicationId: string, mountFn = mountFull) => {
    const wrapper = await mountFn(HomeState);
    const component = wrapper.vm;

    await component.$router.push({
        name: 'ApplicationHomeState',
        params: { compact: CompactType.PSYPACT, applicationId },
    });
    await component.fetchApplication();
    await nextTick();

    return wrapper;
};

describe('HomeState page', async () => {
    beforeEach(async () => {
        await store.dispatch('user/setCurrentCompact', CompactSerializer.fromServer({ type: CompactType.PSYPACT }));
    });
    afterEach(() => {
        mockDataApi.resetCreatedApplications();
    });
    it('should mount the page component', async () => {
        const wrapper = await mountShallow(HomeState);

        expect(wrapper.exists()).to.equal(true);
        expect(wrapper.findComponent(HomeState).exists()).to.equal(true);
    });
    it('should mock populate a valid form, then scroll to the save button, then clear the form', async () => {
        const wrapper = await mountPage('1');
        const component = wrapper.vm;
        const scrollStub = sinon.stub(component, 'scrollToElement');

        await component.handleMockPopulate();
        await nextTick();

        expect(component.isFormValid).to.equal(true);
        expect(scrollStub.calledOnceWith(component.formData.submit.id)).to.equal(true);
        expect(component.formData.apitIsActiveMilitary.value).to.equal(true);
        expect((component.formData.apitMilitaryDocuments.value as any).length).to.equal(1);
        expect((component.formData.apitMilitaryDocuments.value as any)[0].name)
            .to.equal('mock-apit-military-orders.pdf');
        expect((component.formData.apitMilitaryDocuments.value as any)[0].type).to.equal('application/pdf');
        expect(wrapper.find('.military-documents .selected-file .file-name').text())
            .to.equal('mock-apit-military-orders.pdf');

        await component.handleClearForm();

        component.homeStateSections.forEach(({ type }) => {
            expect(component.formInputFor(type, 'State').value).to.equal('');
            expect(component.formInputFor(type, 'IsActiveMilitary').value).to.equal(false);
        });
        expect(component.isFormValid).to.equal(false);
    });
    it('should only display the home state sections for the application types', async () => {
        const wrapper = await mountPage('1');
        const component = wrapper.vm;

        expect(component.sectionKey).to.equal(ApplicationSection.HOME_STATE);
        expect(wrapper.find('.section-title').text()).to.equal('Home state declaration');
        expect(wrapper.findAll('.home-state-section').length).to.equal(1);
        expect(wrapper.find('.home-state-apit .card-title').text()).to.equal('APIT home state');
        expect(wrapper.find('.home-state-tap').exists()).to.equal(false);
        expect(component.formData.apitState.value).to.equal('');
        expect(component.formData[homeStateAttestationKey].value).to.equal(false);
        expect(wrapper.find('.policy-link').exists()).to.equal(true);
    });
    it('should display a section per application type with one shared acknowledgement', async () => {
        const wrapper = await mountPage('2');
        const component = wrapper.vm;

        expect(wrapper.findAll('.home-state-section').length).to.equal(2);
        expect(wrapper.find('.home-state-tap .card-title').text()).to.equal('TAP home state');
        expect(component.formData.apitState.value).to.equal('co');
        expect(component.formData.tapState.value).to.equal('ky');
        expect(component.formData[homeStateAttestationKey].value).to.equal(true);
        expect(wrapper.findAll('.home-state-attestation').length).to.equal(1);
    });
    it('should hide home state entries that are not one of the application types', async () => {
        const wrapper = await mountPage('2', mountShallow);
        const component = wrapper.vm;

        component.fetchedApplication.types = ['tap'];

        expect(component.homeStateSections.map((section) => section.type)).to.matchPattern(['tap']);
    });
    it('should fall back to blank sections from application types when applicationTypes is missing', async () => {
        const wrapper = await mountPage('2', mountShallow);
        const component = wrapper.vm;

        component.fetchedApplication.homeState.applicationTypes = [];
        component.initFormInputs();
        await nextTick();

        expect(component.homeStateSections.map((section) => section.type)).to.matchPattern(['apit', 'tap']);
        expect(component.formData.apitState.value).to.equal('');
        expect(component.formData.tapState.value).to.equal('');
        expect(component.formData.apitIsActiveMilitary.value).to.equal(false);

        const requestData: any = component.prepSectionRequestData();

        expect(requestData.applicationTypes).to.matchPattern([
            {
                applicationType: 'apit',
                state: '',
                startDate: '',
                isActiveMilitary: false,
            },
            {
                applicationType: 'tap',
                state: '',
                startDate: '',
                isActiveMilitary: false,
            },
        ]);
    });
    it('should require military documents when declaring under active-duty orders', async () => {
        const wrapper = await mountPage('2');
        const component = wrapper.vm;

        expect(wrapper.find('.military-documents').exists()).to.equal(false);

        await wrapper.find('#apit-is-active-military').setValue(true);
        await nextTick();

        expect(component.isActiveMilitary('apit')).to.equal(true);
        expect(wrapper.find('.home-state-apit .military-documents').exists()).to.equal(true);

        component.validateAll({ asTouched: true, skipErrorScroll: true });

        expect(component.isFormValid).to.equal(false);
        expect(component.formData.apitMilitaryDocuments.errorMessage).to.equal('Required field');

        await wrapper.find('#apit-is-active-military').setValue(false);
        await nextTick();

        expect(component.formData.apitMilitaryDocuments.isValid).to.equal(true);
    });
    it('should not require new military documents when some were already uploaded', async () => {
        const wrapper = await mountPage('2', mountShallow);
        const component = wrapper.vm;

        component.existingDocuments.apit = [{ documentId: 'doc-1', filename: 'orders.pdf', sizeBytes: 100 }];
        component.formData.apitIsActiveMilitary.value = true;
        component.onActiveMilitaryChange('apit');

        expect(component.formData.apitMilitaryDocuments.isValid).to.equal(true);

        component.removeExistingDocument('apit', component.existingDocuments.apit[0]);
        component.formData.apitMilitaryDocuments.isTouched = true;
        component.formData.apitMilitaryDocuments.validate();

        expect(component.removedDocumentIds).to.matchPattern(['doc-1']);
        expect(component.formData.apitMilitaryDocuments.isValid).to.equal(false);
    });
    it('should require the home state acknowledgement', async () => {
        const wrapper = await mountPage('1', mountShallow);
        const component = wrapper.vm;

        component.validateAll({ asTouched: true, skipErrorScroll: true });

        expect(component.formData[homeStateAttestationKey].errorMessage).to.equal('Required');
        expect(component.formData.apitState.errorMessage).to.equal('Required field');
    });
    it('should save applicationTypes first, then upload military documents per active type', async () => {
        const wrapper = await mountPage('2');
        const component = wrapper.vm;
        const { formData } = component;
        const newFile = new File(['orders'], 'orders.pdf', { type: 'application/pdf' });
        const dispatchSpy = sinon.spy(store, 'dispatch');

        formData.apitIsActiveMilitary.value = true;
        component.onActiveMilitaryChange('apit');
        formData.apitMilitaryDocuments.value = [newFile];
        formData.apitMilitaryDocuments.isValid = true;
        formData.tapState.value = 'ne';
        formData.tapMilitaryDocuments.value = [newFile];

        const requestData: any = component.prepSectionRequestData();

        expect(requestData).to.matchPattern({
            applicationTypes: [
                {
                    applicationType: 'apit',
                    state: 'co',
                    startDate: component.sectionData.applicationTypes[0].startDate,
                    isActiveMilitary: true,
                },
                {
                    applicationType: 'tap',
                    state: 'ne',
                    startDate: component.sectionData.applicationTypes[1].startDate,
                    isActiveMilitary: false,
                },
            ],
            attestations: [{
                attestationId: 'comply-with-state-requirements',
                value: true,
            }],
        });

        await component.handleSubmit();
        dispatchSpy.restore();

        const actionsCalled = dispatchSpy.getCalls().map((call) => call.args[0]);

        expect(actionsCalled.indexOf('user/updateApplicationRequestLicensee')).to.equal(0);
        expect(actionsCalled.indexOf('user/uploadApplicationDocumentsRequest')).to.be.greaterThan(0);
        expect(actionsCalled.indexOf('user/getApplicationRequestLicensee'))
            .to.be.greaterThan(actionsCalled.indexOf('user/uploadApplicationDocumentsRequest'));
        expect(dispatchSpy.calledWith('user/uploadApplicationDocumentsRequest', {
            applicationId: '2',
            section: ApplicationSection.HOME_STATE,
            applicationType: 'apit',
            files: [newFile],
        })).to.equal(true);
        expect(component.application.homeState.applicationTypes[0].militaryDocuments).to.matchPattern([{
            documentId: _.isString,
            filename: 'orders.pdf',
            sizeBytes: undefined,
            s3Key: undefined,
            downloadUri: '/examples/military-document.pdf',
        }]);
        expect(component.application.homeState.applicationTypes[1].militaryDocuments).to.matchPattern([]);
    });
    it('should delete stored military documents on save when active military is unchecked', async () => {
        const wrapper = await mountPage('2');
        const component = wrapper.vm;
        const newFile = new File(['orders'], 'orders.pdf', { type: 'application/pdf' });

        // First save a military document on apit
        component.formData.apitIsActiveMilitary.value = true;
        component.onActiveMilitaryChange('apit');
        component.formData.apitMilitaryDocuments.value = [newFile];
        component.formData.apitMilitaryDocuments.isValid = true;
        await component.handleSubmit();

        const savedDocId = component.application.homeState.applicationTypes[0].militaryDocuments[0].documentId;

        expect(savedDocId).to.be.a('string');

        // Uncheck active military and save again
        const dispatchSpy = sinon.spy(store, 'dispatch');

        component.formData.apitIsActiveMilitary.value = false;
        component.onActiveMilitaryChange('apit');
        component.updateFormSubmitSuccess('');
        await component.handleSubmit();
        dispatchSpy.restore();

        expect(dispatchSpy.calledWith('user/deleteApplicationDocumentRequest', {
            applicationId: '2',
            documentId: savedDocId,
        })).to.equal(true);
        expect(component.application.homeState.applicationTypes[0].militaryDocuments).to.matchPattern([]);
    });
    it('should save the section and route to acknowledgements next', async () => {
        const wrapper = await mountPage('2');
        const component = wrapper.vm;
        const dispatchSpy = sinon.spy(store, 'dispatch');

        component.formData.tapState.value = 'ne';
        await component.handleSubmit();
        dispatchSpy.restore();

        expect(dispatchSpy.calledWith('user/updateApplicationRequestLicensee')).to.equal(true);
        expect(component.isFormSuccessful).to.equal(true);
        expect(component.application.homeState.applicationTypes[1].state).to.equal('ne');
        expect(component.nextRoute).to.matchPattern({
            name: 'ApplicationAcknowledgements',
            params: { compact: CompactType.PSYPACT, applicationId: '2' },
        });
    });
    it('should disable the start date calendar trigger while a save is pending', async () => {
        const wrapper = await mountPage('2');
        const component = wrapper.vm;
        let resolveSave: ((value: any) => void) | null = null;
        const pendingSave = new Promise((resolve) => {
            resolveSave = resolve;
        });
        const dispatchStub = sinon.stub(store, 'dispatch').returns(pendingSave);

        const submitPromise = component.handleSubmit();

        await nextTick();

        const calendarTrigger = wrapper.find('#dp-input-icon-open-apit-start-date');

        expect(component.isFormLoading).to.equal(true);
        expect(calendarTrigger.attributes('aria-disabled')).to.equal('true');
        expect(calendarTrigger.attributes('tabindex')).to.equal('-1');

        await calendarTrigger.trigger('click');
        await nextTick();

        expect(wrapper.find('#dp-menu-apit-start-date').exists()).to.equal(false);

        resolveSave?.(component.application);
        await submitPromise;
        dispatchStub.restore();

        expect(component.isFormLoading).to.equal(false);
    });
    it('should report an incomplete save and clear uploaded military files when post-upload refresh fails', async () => {
        const wrapper = await mountPage('1');
        const component = wrapper.vm;

        await component.handleMockPopulate();
        await nextTick();
        expect(wrapper.find('.military-documents .selected-file .file-name').text())
            .to.equal('mock-apit-military-orders.pdf');

        const refreshStub = sinon.stub(mockDataApi, 'getAuthenticatedLicenseeApplication')
            .rejects(new Error('Refresh failed'));
        const uploadSpy = sinon.spy(mockDataApi, 'postUploadApplicationDocumentIntent');

        await component.handleSubmit();
        await nextTick();
        refreshStub.restore();

        expect(uploadSpy.callCount).to.equal(1);
        expect(component.isFormSuccessful).to.equal(false);
        expect(component.isFormError).to.equal(true);
        expect(component.formData.submit.errorMessage).to.equal(
            component.$t('application.sectionRefreshError')
        );
        expect(component.formData.apitMilitaryDocuments.value).to.matchPattern([]);
        expect(component.formData.apitMilitaryDocuments.isValid).to.equal(true);
        expect(wrapper.find('.military-documents .selected-file').exists()).to.equal(false);
        expect(component.existingDocuments.apit.map((file) => file.filename))
            .to.matchPattern(['mock-apit-military-orders.pdf']);

        // Retrying Save should not re-upload the already-uploaded military document
        await component.handleSubmit();
        uploadSpy.restore();

        expect(uploadSpy.callCount).to.equal(1);
        expect(component.isFormSuccessful).to.equal(true);
    });
    it('should not mutate local document state if the application changes while an upload is in flight', async () => {
        const wrapper = await mountPage('1');
        const component = wrapper.vm;
        const originalDispatch = store.dispatch.bind(store);
        const replacementFile = new File(['replacement'], 'replacement-orders.pdf', { type: 'application/pdf' });
        let resolveUpload: ((value: any) => void) | null = null;
        let markUploadStarted: (() => void) | null = null;
        const uploadStarted = new Promise<void>((resolve) => {
            markUploadStarted = resolve;
        });
        const pendingUpload = new Promise((resolve) => {
            resolveUpload = resolve;
        });
        const dispatchStub = sinon.stub(store, 'dispatch').callsFake((type: any, payload?: any) => {
            if (type === 'user/uploadApplicationDocumentsRequest') {
                markUploadStarted?.();

                return pendingUpload;
            }

            return originalDispatch(type, payload);
        });

        await component.handleMockPopulate();

        const submitPromise = component.handleSubmit();

        await uploadStarted;

        // Switch to application '2' while the upload for application '1' is still pending
        await component.$router.push({
            name: 'ApplicationHomeState',
            params: { compact: CompactType.PSYPACT, applicationId: '2' },
        });
        await component.fetchApplication();
        await component.remountFormInputs();
        component.formData.apitIsActiveMilitary.value = true;
        component.onActiveMilitaryChange('apit');
        await nextTick();
        component.populateMockFileInput(component.formData.apitMilitaryDocuments, replacementFile);

        const refreshCallsBeforeResolve = dispatchStub.getCalls()
            .filter((call) => call.args[0] === 'user/getApplicationRequestLicensee').length;

        resolveUpload?.({
            uploadedFiles: [{ documentId: 'doc-old', filename: 'mock-apit-military-orders.pdf' }],
            failedFiles: [],
            outcomes: [],
            error: null,
        });
        await submitPromise;

        const refreshCallsAfterResolve = dispatchStub.getCalls()
            .filter((call) => call.args[0] === 'user/getApplicationRequestLicensee').length;

        dispatchStub.restore();

        expect(component.existingDocuments.apit.map((file) => file.filename))
            .to.not.include('mock-apit-military-orders.pdf');
        expect((component.formData.apitMilitaryDocuments.value as any).map((file: File) => file.name))
            .to.matchPattern(['replacement-orders.pdf']);
        expect(refreshCallsAfterResolve).to.equal(refreshCallsBeforeResolve);
    });
    it('should retain succeeded military files and keep only failed files selected across multiple files and types', async () => {
        const wrapper = await mountPage('2');
        const component = wrapper.vm;
        const apitGood = new File(['apit1'], 'apit-good.pdf', { type: 'application/pdf' });
        const apitBad = new File(['apit2'], 'apit-bad.pdf', { type: 'application/pdf' });
        const tapGood = new File(['tap1'], 'tap-good.pdf', { type: 'application/pdf' });

        await component.handleMockPopulate();
        await nextTick();
        component.setFileInputFiles(component.formData.apitMilitaryDocuments, [apitGood, apitBad]);
        component.setFileInputFiles(component.formData.tapMilitaryDocuments, [tapGood]);
        await nextTick();

        const uploadStub = sinon.stub(mockDataApi, 'postUploadApplicationDocument');
        const intentSpy = sinon.spy(mockDataApi, 'postUploadApplicationDocumentIntent');
        const refreshSpy = sinon.spy(mockDataApi, 'getAuthenticatedLicenseeApplication');

        // apitGood -> 204, apitBad -> 500, tapGood -> 204, retry apitBad -> 204
        uploadStub.onCall(0).resolves({ status: 204 });
        uploadStub.onCall(1).resolves({ status: 500 });
        uploadStub.onCall(2).resolves({ status: 204 });
        uploadStub.onCall(3).resolves({ status: 204 });

        await component.handleSubmit();
        await nextTick();

        expect(component.isFormSuccessful).to.equal(false);
        expect(component.isFormError).to.equal(true);
        expect(component.formData.submit.errorMessage).to.equal('Document Upload Failed');
        expect(refreshSpy.callCount).to.equal(0);
        expect(component.existingDocuments.apit.map((file) => file.filename)).to.matchPattern(['apit-good.pdf']);
        expect(component.existingDocuments.tap.map((file) => file.filename)).to.matchPattern(['tap-good.pdf']);
        expect((component.formData.apitMilitaryDocuments.value as any).map((file: File) => file.name))
            .to.matchPattern(['apit-bad.pdf']);
        expect(component.formData.tapMilitaryDocuments.value).to.matchPattern([]);

        // Retry Save: only apit-bad.pdf should be uploaded
        await component.handleSubmit();
        uploadStub.restore();
        intentSpy.restore();
        refreshSpy.restore();

        expect(intentSpy.callCount).to.equal(3);
        expect(intentSpy.thirdCall.args[1]).to.matchPattern({
            section: ApplicationSection.HOME_STATE,
            applicationType: 'apit',
            fileNames: ['apit-bad.pdf'],
        });
        expect(refreshSpy.callCount).to.equal(1);
        expect(component.isFormSuccessful).to.equal(true);
        expect(component.application.homeState.applicationTypes[0].militaryDocuments.map((file) => file.filename))
            .to.matchPattern(['apit-good.pdf', 'apit-bad.pdf']);
        expect(component.application.homeState.applicationTypes[1].militaryDocuments.map((file) => file.filename))
            .to.matchPattern(['tap-good.pdf']);
    });
});
