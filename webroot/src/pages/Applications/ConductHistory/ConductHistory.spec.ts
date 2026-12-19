//
//  ConductHistory.spec.ts
//  CompactConnect
//
//  Created by InspiringApps on 11/24/2026.
//

import chaiMatchPattern from 'chai-match-pattern';
import { use, expect } from 'chai';
import sinon from 'sinon';
import { mountFull, mountShallow } from '@tests/helpers/setup';
import ConductHistory from '@pages/Applications/ConductHistory/ConductHistory.vue';
import { CompactSerializer, CompactType } from '@models/Compact/Compact.model';
import { ApplicationSection } from '@models/Application/Application.model';
import { dataApi as mockDataApi } from '@network/mocks/mock.data.api';
import store from '@store/index';
import { nextTick } from 'vue';
import _ from 'lodash';

use(chaiMatchPattern);

const convictionKey = 'attestation-convicted-of-a-criminal-offense';

const mountPage = async (applicationId: string, mountFn = mountFull) => {
    const wrapper = await mountFn(ConductHistory);
    const component = wrapper.vm;

    await component.$router.push({
        name: 'ApplicationConductHistory',
        params: { compact: CompactType.PSYPACT, applicationId },
    });
    await component.fetchApplication();
    await nextTick();

    return wrapper;
};

describe('ConductHistory page', async () => {
    beforeEach(async () => {
        await store.dispatch('user/setCurrentCompact', CompactSerializer.fromServer({ type: CompactType.PSYPACT }));
    });
    afterEach(() => {
        mockDataApi.resetCreatedApplications();
    });
    it('should mount the page component', async () => {
        const wrapper = await mountShallow(ConductHistory);

        expect(wrapper.exists()).to.equal(true);
        expect(wrapper.findComponent(ConductHistory).exists()).to.equal(true);
    });
    it('should mock populate a valid form, then scroll to the save button, then clear the form', async () => {
        const wrapper = await mountPage('1', mountShallow);
        const component = wrapper.vm;
        const scrollStub = sinon.stub(component, 'scrollToElement');

        await component.handleMockPopulate();

        expect(component.isFormValid).to.equal(true);
        expect(scrollStub.calledOnceWith(component.formData.submit.id)).to.equal(true);

        expect(component.formData[convictionKey].value).to.equal(false);
        expect((component.formData.documents.value as any).length).to.equal(1);
        expect((component.formData.documents.value as any)[0].name).to.equal('mock-conduct-document.pdf');
        expect((component.formData.documents.value as any)[0].type).to.equal('application/pdf');
        expect((component.formData.documents.value as any)[0].size).to.be.greaterThan(0);

        const pdfText = await new Promise<string>((resolve, reject) => {
            const reader = new window.FileReader();

            reader.onload = () => resolve(String(reader.result || ''));
            reader.onerror = reject;
            reader.readAsText((component.formData.documents.value as any)[0]);
        });

        expect(pdfText.startsWith('%PDF-1.4\n')).to.equal(true);
        expect(pdfText).to.include('(Test file)');
        expect(pdfText.trim().endsWith('%%EOF')).to.equal(true);

        component.formData[convictionKey].value = true;
        await nextTick();
        await nextTick();
        expect(component.convictionEntries.length).to.equal(1);

        await component.handleClearForm();
        await nextTick();

        expect(component.formData[convictionKey].value).to.equal(null);
        expect(component.convictionEntries.length).to.equal(0);
        expect(component.formData.convictionCharge0).to.equal(undefined);
        expect(component.isFormValid).to.equal(false);
    });
    it('should group the attestation questions and show the confirmation checkbox', async () => {
        const wrapper = await mountPage('1');
        const component = wrapper.vm;

        expect(component.sectionKey).to.equal(ApplicationSection.CONDUCT_HISTORY);
        expect(wrapper.find('.section-title').text()).to.equal('Conduct history');
        expect(wrapper.findAll('.attestation-group .card-title').map((title) => title.text())).to.matchPattern([
            'Licensure actions',
            'Legal history',
            'Current proceedings',
            'Professional conduct',
        ]);
        expect(wrapper.findAll('.group-licensureActions .question-row').length).to.equal(8);
        expect(wrapper.findAll('.group-legalHistory .question-row').length).to.equal(2);
        expect(wrapper.findAll('.group-currentProceedings .question-row').length).to.equal(3);
        expect(wrapper.findAll('.group-professionalConduct .question-row').length).to.equal(8);
        expect(wrapper.find('.confirmation-checkbox').exists()).to.equal(true);
        expect(component.formData[convictionKey].value).to.equal(null);
        expect(wrapper.find('.conviction-panel').exists()).to.equal(false);
    });
    it('should append ungrouped attestations to the professional conduct group', async () => {
        const wrapper = await mountPage('2', mountShallow);
        const component = wrapper.vm;

        component.fetchedApplication.conductHistory.attestations.push({
            attestationId: 'new-conduct-question',
            text: 'New question',
            version: '1',
            value: null,
        });

        const lastGroup = component.attestationGroups[component.attestationGroups.length - 1];

        expect(lastGroup.attestations[lastGroup.attestations.length - 1].attestationId)
            .to.equal('new-conduct-question');
    });
    it('should show conviction details when answering yes to the conviction question', async () => {
        const wrapper = await mountPage('2');
        const component = wrapper.vm;

        component.formData[convictionKey].value = true;
        await nextTick();
        await nextTick();

        expect(wrapper.find('.conviction-panel').exists()).to.equal(true);
        expect(component.convictionEntries.length).to.equal(1);
        expect(component.formData.convictionCharge0).to.not.equal(undefined);
        expect(wrapper.find('.remove-conviction').exists()).to.equal(false);

        await wrapper.find('.add-conviction').trigger('click');

        expect(component.convictionEntries.length).to.equal(2);
        expect(component.formData.convictionCharge1).to.not.equal(undefined);
        expect(wrapper.findAll('.conviction-entry').length).to.equal(2);

        await wrapper.findAll('.remove-conviction')[0].trigger('click');

        expect(component.convictionEntries.length).to.equal(1);
        expect(component.formData.convictionCharge0).to.equal(undefined);
        expect(component.formData.convictionCharge1).to.not.equal(undefined);

        component.formData[convictionKey].value = false;
        await nextTick();
        await nextTick();

        expect(wrapper.find('.conviction-panel').exists()).to.equal(false);
        expect(component.formData.convictionCharge1).to.equal(undefined);
    });
    it('should require an explanation only when any question is answered yes', async () => {
        const wrapper = await mountPage('2', mountShallow);
        const component = wrapper.vm;
        const { formData } = component;

        formData.notes.value = '';
        formData.notes.isTouched = true;
        formData.notes.validate();

        expect(formData.notes.isValid).to.equal(true);

        formData['attestation-registered-sex-offender'].value = true;
        await nextTick();

        expect(component.isAnyYes).to.equal(true);
        expect(formData.notes.isValid).to.equal(false);
        expect(formData.notes.errorMessage).to.equal('Required field');

        formData['attestation-registered-sex-offender'].value = false;
        await nextTick();

        expect(formData.notes.isValid).to.equal(true);
    });
    it('should display existing convictions and documents for a submitted application', async () => {
        const wrapper = await mountPage('3');
        const component = wrapper.vm;

        expect(component.isEditable).to.equal(false);
        expect(wrapper.find('.not-editable-message').exists()).to.equal(true);
        expect(wrapper.find('.save-button input').attributes('disabled')).to.not.equal(undefined);
        expect(component.formData.convictionCharge0.value).to.equal('Looting');
        expect(component.formData.convictionLocation0.value).to.equal('Los Angeles');
        expect(wrapper.findAll('.existing-files .file-name').map((file) => file.text()))
            .to.matchPattern(['document_1.pdf']);
    });
    it('should prep the section request data without file lists', async () => {
        const wrapper = await mountPage('2', mountShallow);
        const component = wrapper.vm;
        const { formData } = component;

        formData[convictionKey].value = true;
        await nextTick();

        formData.convictionCharge0.value = 'Charge';
        formData.convictionLocation0.value = 'Denver';
        formData.convictionDate0.value = '2001-02-03';
        formData.convictionType0.value = 'Misdemeanor';
        formData.notes.value = 'Explanation';

        const requestData: any = component.prepSectionRequestData();

        expect(requestData.attestations.length).to.equal(22);
        expect(requestData.attestations.find((attestation) =>
            attestation.attestationId === 'convicted-of-a-criminal-offense')).to.matchPattern({
            attestationId: 'convicted-of-a-criminal-offense',
            value: true,
        });
        expect(requestData.convictions).to.matchPattern([{
            charge: 'Charge',
            location: 'Denver',
            date: '2001-02-03',
            type: 'Misdemeanor',
        }]);
        expect(requestData.notes).to.equal('Explanation');
        expect(requestData.documents).to.equal(undefined);
    });
    it('should stage document removals and sync deletes and uploads after PATCH on save', async () => {
        const wrapper = await mountPage('2');
        const component = wrapper.vm;
        const newFile = new File(['file contents'], 'new.pdf', { type: 'application/pdf' });
        const dispatchSpy = sinon.spy(store, 'dispatch');

        component.removeExistingDocument(component.existingDocuments[0]);
        expect(component.existingDocuments).to.matchPattern([]);
        expect(component.removedDocumentIds).to.matchPattern(['doc-conduct-1']);

        component.formData.documents.value = [newFile];
        await component.handleSubmit();
        dispatchSpy.restore();

        const actionsCalled = dispatchSpy.getCalls().map((call) => call.args[0]);

        expect(actionsCalled.indexOf('user/updateApplicationRequestLicensee')).to.equal(0);
        expect(actionsCalled.indexOf('user/deleteApplicationDocumentRequest')).to.be.greaterThan(0);
        expect(actionsCalled.indexOf('user/uploadApplicationDocumentsRequest'))
            .to.be.greaterThan(actionsCalled.indexOf('user/deleteApplicationDocumentRequest'));
        expect(actionsCalled.indexOf('user/getApplicationRequestLicensee'))
            .to.be.greaterThan(actionsCalled.indexOf('user/uploadApplicationDocumentsRequest'));
        expect(dispatchSpy.calledWith('user/deleteApplicationDocumentRequest', {
            applicationId: '2',
            documentId: 'doc-conduct-1',
        })).to.equal(true);
        expect(dispatchSpy.calledWith('user/uploadApplicationDocumentsRequest', {
            applicationId: '2',
            section: ApplicationSection.CONDUCT_HISTORY,
            applicationType: undefined,
            files: [newFile],
        })).to.equal(true);
        expect(component.application.conductHistory.documents).to.matchPattern([{
            documentId: _.isString,
            filename: 'new.pdf',
            sizeBytes: undefined,
            s3Key: undefined,
            downloadUri: '/examples/military-document.pdf',
        }]);
        expect(component.removedDocumentIds).to.matchPattern([]);
    });
    it('should save the section and route to the home state declaration next', async () => {
        const wrapper = await mountPage('2');
        const component = wrapper.vm;
        const dispatchSpy = sinon.spy(store, 'dispatch');

        component.formData.notes.value = 'Updated notes';
        await component.handleSubmit();
        dispatchSpy.restore();

        expect(dispatchSpy.calledWith('user/updateApplicationRequestLicensee')).to.equal(true);
        expect(dispatchSpy.calledWith('user/uploadApplicationDocumentsRequest')).to.equal(false);
        expect(dispatchSpy.calledWith('user/deleteApplicationDocumentRequest')).to.equal(false);
        expect(component.isFormSuccessful).to.equal(true);
        expect(component.application.conductHistory.notes).to.equal('Updated notes');
        expect(component.application.conductHistory.documents.length).to.equal(1);
        expect(component.nextRoute).to.matchPattern({
            name: 'ApplicationHomeState',
            params: { compact: CompactType.PSYPACT, applicationId: '2' },
        });
    });
    it('should report an incomplete save and clear uploaded files when post-upload refresh fails', async () => {
        const wrapper = await mountPage('2');
        const component = wrapper.vm;
        const newFile = new File(['file contents'], 'refresh-fail.pdf', { type: 'application/pdf' });

        await component.remountFormInputs();
        component.populateMockFileInput(component.formData.documents, newFile);
        await nextTick();
        expect(wrapper.find('.documents-card .selected-file .file-name').text()).to.equal('refresh-fail.pdf');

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
        expect(component.formData.documents.value).to.matchPattern([]);
        expect(wrapper.find('.documents-card .selected-file').exists()).to.equal(false);
        expect(component.existingDocuments.map((file) => file.filename)).to.include('refresh-fail.pdf');

        // Retrying Save should not re-upload the already-uploaded file
        await component.handleSubmit();
        uploadSpy.restore();

        expect(uploadSpy.callCount).to.equal(1);
        expect(component.isFormSuccessful).to.equal(true);
    });
    it('should skip document sync if the route switches to another application during PATCH', async () => {
        const wrapper = await mountPage('2');
        const component = wrapper.vm;
        const originalDispatch = store.dispatch.bind(store);
        let resolvePatch: ((value: any) => void) | null = null;
        const pendingPatch = new Promise((resolve) => {
            resolvePatch = resolve;
        });
        const dispatchStub = sinon.stub(store, 'dispatch').callsFake((type: any, payload?: any) => {
            if (type === 'user/updateApplicationRequestLicensee') {
                return pendingPatch;
            }

            return originalDispatch(type, payload);
        });

        component.removeExistingDocument(component.existingDocuments[0]);

        const submitPromise = component.handleSubmit();

        await nextTick();

        // Navigate to a different application while PATCH is in flight
        await component.$router.push({
            name: 'ApplicationConductHistory',
            params: { compact: CompactType.PSYPACT, applicationId: '1' },
        });
        await nextTick();

        resolvePatch?.(component.application);
        await submitPromise;
        dispatchStub.restore();

        expect(dispatchStub.calledWith('user/deleteApplicationDocumentRequest')).to.equal(false);
        expect(dispatchStub.calledWith('user/uploadApplicationDocumentsRequest')).to.equal(false);
    });
    it('should not mutate local document state if the application changes while an upload is in flight', async () => {
        const wrapper = await mountPage('2');
        const component = wrapper.vm;
        const originalDispatch = store.dispatch.bind(store);
        const originalFile = new File(['original'], 'old-app.pdf', { type: 'application/pdf' });
        const replacementFile = new File(['replacement'], 'new-app.pdf', { type: 'application/pdf' });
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

        await component.remountFormInputs();
        component.populateMockFileInput(component.formData.documents, originalFile);

        const submitPromise = component.handleSubmit();

        await uploadStarted;

        // Switch to application '1' while the upload for application '2' is still pending
        await component.$router.push({
            name: 'ApplicationConductHistory',
            params: { compact: CompactType.PSYPACT, applicationId: '1' },
        });
        await component.fetchApplication();
        await component.remountFormInputs();
        component.populateMockFileInput(component.formData.documents, replacementFile);

        const refreshCallsBeforeResolve = dispatchStub.getCalls()
            .filter((call) => call.args[0] === 'user/getApplicationRequestLicensee').length;

        resolveUpload?.({
            uploadedFiles: [{ documentId: 'doc-old', filename: 'old-app.pdf' }],
            failedFiles: [],
            outcomes: [],
            error: null,
        });
        await submitPromise;

        const refreshCallsAfterResolve = dispatchStub.getCalls()
            .filter((call) => call.args[0] === 'user/getApplicationRequestLicensee').length;

        dispatchStub.restore();

        expect(component.existingDocuments.map((file) => file.filename)).to.not.include('old-app.pdf');
        expect((component.formData.documents.value as any).map((file: File) => file.name))
            .to.matchPattern(['new-app.pdf']);
        expect(refreshCallsAfterResolve).to.equal(refreshCallsBeforeResolve);
    });
    it('should ignore a stale PATCH after navigating away and back to the same application', async () => {
        const wrapper = await mountPage('2');
        const component = wrapper.vm;
        const originalDispatch = store.dispatch.bind(store);
        let resolvePatch: ((value: any) => void) | null = null;
        const pendingPatch = new Promise((resolve) => {
            resolvePatch = resolve;
        });
        const dispatchStub = sinon.stub(store, 'dispatch').callsFake((type: any, payload?: any) => {
            if (type === 'user/updateApplicationRequestLicensee') {
                return pendingPatch;
            }

            return originalDispatch(type, payload);
        });

        component.removeExistingDocument(component.existingDocuments[0]);

        const submitPromise = component.handleSubmit();

        await nextTick();

        // Navigate away to application '1' and back to application '2' (recreating formData for the same ID)
        await component.$router.push({
            name: 'ApplicationConductHistory',
            params: { compact: CompactType.PSYPACT, applicationId: '1' },
        });
        await component.$router.push({
            name: 'ApplicationConductHistory',
            params: { compact: CompactType.PSYPACT, applicationId: '2' },
        });
        await component.fetchApplication();
        await nextTick();

        resolvePatch?.(component.application);
        await submitPromise;
        dispatchStub.restore();

        expect(dispatchStub.calledWith('user/deleteApplicationDocumentRequest')).to.equal(false);
        expect(component.isFormSuccessful).to.equal(false);
    });
    it('should retain succeeded files and keep only failed files selected on partial upload failure', async () => {
        const wrapper = await mountPage('2');
        const component = wrapper.vm;
        const goodFile = new File(['good'], 'good.pdf', { type: 'application/pdf' });
        const badFile = new File(['bad'], 'bad.pdf', { type: 'application/pdf' });

        await component.remountFormInputs();
        component.setFileInputFiles(component.formData.documents, [goodFile, badFile]);
        await nextTick();

        const uploadStub = sinon.stub(mockDataApi, 'postUploadApplicationDocument');
        const intentSpy = sinon.spy(mockDataApi, 'postUploadApplicationDocumentIntent');
        const refreshSpy = sinon.spy(mockDataApi, 'getAuthenticatedLicenseeApplication');

        uploadStub.onFirstCall().resolves({ status: 204 });
        uploadStub.onSecondCall().resolves({ status: 500 });
        uploadStub.onThirdCall().resolves({ status: 204 });

        await component.handleSubmit();
        await nextTick();

        expect(component.isFormSuccessful).to.equal(false);
        expect(component.isFormError).to.equal(true);
        expect(component.formData.submit.errorMessage).to.equal('Document Upload Failed');
        expect(refreshSpy.callCount).to.equal(0);
        expect(component.existingDocuments.map((file) => file.filename)).to.include('good.pdf');
        expect(component.existingDocuments.map((file) => file.filename)).to.not.include('bad.pdf');
        expect((component.formData.documents.value as any).map((file: File) => file.name))
            .to.matchPattern(['bad.pdf']);
        expect(wrapper.findAll('.documents-card .selected-file .file-name').map((node) => node.text()))
            .to.matchPattern(['bad.pdf']);

        // Retry Save: only bad.pdf should be uploaded, and refresh runs once all succeed
        await component.handleSubmit();
        uploadStub.restore();
        intentSpy.restore();
        refreshSpy.restore();

        expect(intentSpy.callCount).to.equal(2);
        expect(intentSpy.secondCall.args[1].fileNames).to.matchPattern(['bad.pdf']);
        expect(refreshSpy.callCount).to.equal(1);
        expect(component.isFormSuccessful).to.equal(true);
        expect(component.application.conductHistory.documents.map((file) => file.filename))
            .to.include('good.pdf')
            .and.include('bad.pdf');
    });
});
