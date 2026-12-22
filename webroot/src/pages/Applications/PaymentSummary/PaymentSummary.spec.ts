//
//  PaymentSummary.spec.ts
//  CompactConnect
//
//  Created by InspiringApps on 12/10/2026.
//

import chaiMatchPattern from 'chai-match-pattern';
import { use, expect } from 'chai';
import sinon from 'sinon';
import { mountFull, mountShallow } from '@tests/helpers/setup';
import PaymentSummary from '@pages/Applications/PaymentSummary/PaymentSummary.vue';
import PrivilegePurchaseAcceptUI from '@components/PrivilegePurchaseAcceptUI/PrivilegePurchaseAcceptUI.vue';
import PageLoadingMask from '@components/Page/PageLoadingMask/PageLoadingMask.vue';
import { CompactSerializer, CompactType } from '@models/Compact/Compact.model';
import { Application, ApplicationStatus } from '@models/Application/Application.model';
import { dataApi as mockDataApi } from '@network/mocks/mock.data.api';
import store from '@store/index';
import { MutationTypes } from '@store/user/user.mutations';
import { nextTick } from 'vue';
import { flushPromises } from '@vue/test-utils';
import _ from 'lodash';

use(chaiMatchPattern);

const submitAttestationText = 'I acknowledge this submission does not guarantee approval and that my application fee is non-refundable.';

const mountPage = async (applicationId: string, mountFn = mountFull) => {
    const wrapper = await mountFn(PaymentSummary);
    const component = wrapper.vm;

    await flushPromises();
    await component.$router.push({
        name: 'ApplicationPaymentSummary',
        params: { compact: CompactType.PSYPACT, applicationId },
    });
    await component.fetchData();
    await nextTick();

    return wrapper;
};

const completeNeedsAttentionApplication = async () => {
    await store.dispatch('user/updateApplicationRequestLicensee', {
        data: { id: '4', education: {}},
    });
};

describe('PaymentSummary page', async () => {
    beforeEach(async () => {
        await store.dispatch('user/setCurrentCompact', CompactSerializer.fromServer({ type: CompactType.PSYPACT }));
    });
    afterEach(() => {
        mockDataApi.resetCreatedApplications();
    });
    it('should mount the page component', async () => {
        const wrapper = await mountShallow(PaymentSummary);

        expect(wrapper.exists()).to.equal(true);
        expect(wrapper.findComponent(PaymentSummary).exists()).to.equal(true);
    });
    it('should request the licensee application and the application config', async () => {
        const dispatchSpy = sinon.spy(store, 'dispatch');

        await mountPage('7', mountShallow);
        dispatchSpy.restore();

        expect(dispatchSpy.calledWith('user/getApplicationRequestLicensee', { applicationId: '7' })).to.equal(true);
        expect(dispatchSpy.calledWith('user/getApplicationConfigRequest', { compact: CompactType.PSYPACT }))
            .to.equal(true);
    });
    it('should show the page loading mask while the form is submitting', async () => {
        const wrapper = await mountPage('7');
        const component = wrapper.vm;

        expect(wrapper.findComponent(PageLoadingMask).exists()).to.equal(false);
        expect(wrapper.find('[role="status"]').text()).to.equal('');

        component.isFormLoading = true;
        await nextTick();

        expect(wrapper.findComponent(PageLoadingMask).exists()).to.equal(true);
        expect(wrapper.find('[role="status"]').attributes('aria-live')).to.equal('polite');
        expect(wrapper.find('[role="status"]').text()).to.equal('Submitting application...');
    });
    it('should display the payment summary with compensated types at no cost', async () => {
        const wrapper = await mountPage('7');
        const component = wrapper.vm;

        expect(component.isFeeWaived).to.equal(false);
        expect(wrapper.find('.payment-summary-title').text()).to.equal('Pay and submit application');
        expect(wrapper.find('.payment-summary-intro').text())
            .to.equal('Make a payment with the button below, which will submit your application for staff review.');
        expect(wrapper.find('.card-title').text()).to.equal('Payment summary');
        expect(wrapper.findAll('.fee-list .fee-row').map((row) => [
            row.find('.fee-label').text(),
            row.find('.fee-amount').text(),
        ])).to.matchPattern([
            ['APIT authorization application fee', '$100.00'],
            ['TAP authorization application fee', '$0.00'],
        ]);
        expect(wrapper.find('.fee-total .fee-label').text()).to.equal('Total');
        expect(wrapper.find('.fee-total .fee-amount').text()).to.equal('$100.00');
    });
    it('should display the submit attestation with a link to the full terms', async () => {
        const wrapper = await mountPage('7');
        const component = wrapper.vm;
        const termsLink = wrapper.find('.terms-link');

        expect(component.submitAttestation?.attestationId).to.equal('submission-does-not-guarantee-approval');
        expect(wrapper.find('.attestation-checkbox .input-label').text()).to.equal(submitAttestationText);
        expect(component.formData.submitAttestation.value).to.equal(false);
        expect(termsLink.text()).to.include('Read full terms');
        expect(termsLink.attributes('href')).to.equal('https://psypact.gov/page/Application_FAQs');
        expect(termsLink.attributes('target')).to.equal('_blank');
        expect(termsLink.attributes('rel')).to.equal('noopener noreferrer');
    });
    it('should require the submit attestation', async () => {
        const wrapper = await mountPage('7', mountShallow);
        const component = wrapper.vm;
        const { formData } = component;

        component.validateAll({ asTouched: true, skipErrorScroll: true });

        expect(component.isFormValid).to.equal(false);
        expect(formData.submitAttestation.errorMessage).to.equal('Required field');

        formData.submitAttestation.value = true;
        component.validateAll({ asTouched: true, skipErrorScroll: true });

        expect(component.isFormValid).to.equal(true);
    });
    it('should show the payment widget with a validation overlay until the attestation is accepted', async () => {
        const wrapper = await mountPage('7');
        const acceptUi = wrapper.findComponent(PrivilegePurchaseAcceptUI);

        expect(acceptUi.exists()).to.equal(true);
        expect(acceptUi.props('paymentSdkConfig')).to.matchPattern({
            loginId: _.isString,
            clientKey: _.isString,
            isSandboxMode: true,
        });
        expect(acceptUi.props('buttonLabel')).to.equal('Pay & submit application');
        expect(acceptUi.props('isEnabled')).to.equal(false);
        expect(wrapper.find('.payment-overlay-button input').attributes('value')).to.equal('Pay & submit application');

        await wrapper.find('#submit-attestation').setValue(true);

        expect(wrapper.findComponent(PrivilegePurchaseAcceptUI).props('isEnabled')).to.equal(true);
        expect(wrapper.find('.payment-overlay-button').exists()).to.equal(false);
    });
    it('should keep the payment overlay until the payment config is available', async () => {
        const wrapper = await mountPage('7');
        const component = wrapper.vm;

        store.commit(`user/${MutationTypes.GET_APPLICATION_CONFIG_SUCCESS}`, null);
        component.hasFetched = false;
        component.formData.submitAttestation.value = true;
        component.validateAll({ asTouched: true, skipErrorScroll: true });
        await nextTick();

        expect(component.paymentSdkConfig).to.equal(null);
        expect(component.isFeeUnavailable).to.equal(false);
        expect(component.isSubmitEnabled).to.equal(false);
        expect(wrapper.find('.fee-unavailable').exists()).to.equal(false);
        expect(wrapper.find('.payment-overlay-button').exists()).to.equal(true);
        expect(wrapper.findComponent(PrivilegePurchaseAcceptUI).exists()).to.equal(false);

        await store.dispatch('user/getApplicationConfigRequest', { compact: CompactType.PSYPACT });
        await nextTick();

        expect(component.isSubmitEnabled).to.equal(true);
        expect(wrapper.findComponent(PrivilegePurchaseAcceptUI).exists()).to.equal(true);
        expect(wrapper.find('.payment-overlay-button').exists()).to.equal(false);
    });
    it('should validate the attestation when the payment overlay button is clicked', async () => {
        const wrapper = await mountPage('7', mountShallow);
        const component = wrapper.vm;
        const validateStub = sinon.stub(component, 'validateAll');

        component.handlePaymentButtonClick();
        validateStub.restore();

        expect(validateStub.calledOnceWith({ asTouched: true })).to.equal(true);
    });
    it('should display the fee waived submission without the payment widget', async () => {
        const wrapper = await mountPage('2');
        const component = wrapper.vm;

        expect(component.isFeeWaived).to.equal(true);
        expect(wrapper.find('.payment-summary-title').text()).to.equal('Submit application');
        expect(wrapper.findAll('.fee-list .fee-amount').map((amount) => amount.text()))
            .to.matchPattern(['$0.00', '$0.00']);
        expect(wrapper.find('.fee-total .fee-amount').text()).to.equal('$0.00');
        expect(wrapper.find('.submit-button input').attributes('value')).to.equal('Submit application');
        expect(wrapper.findComponent(PrivilegePurchaseAcceptUI).exists()).to.equal(false);
    });
    it('should display a needs attention resubmission without payment and with the stored attestation', async () => {
        await completeNeedsAttentionApplication();

        const wrapper = await mountPage('4');
        const component = wrapper.vm;

        expect(component.isReadyToSubmit).to.equal(true);
        expect(component.isFeeWaived).to.equal(false);
        expect(component.isResubmission).to.equal(true);
        expect(component.isPaymentRequired).to.equal(false);
        expect(wrapper.find('.payment-summary-title').text()).to.equal('Resubmit application');
        expect(wrapper.find('.payment-summary-intro').text())
            .to.equal('Your updates will be resubmitted for staff review. No additional payment is required.');
        expect(wrapper.findAll('.fee-list .fee-amount').map((amount) => amount.text()))
            .to.matchPattern(['$0.00', '$0.00']);
        expect(wrapper.find('.fee-total .fee-amount').text()).to.equal('$0.00');
        expect(component.formData.submitAttestation.value).to.equal(true);
        expect(component.isFormValid).to.equal(true);
        expect(wrapper.find('.submit-button input').attributes('value')).to.equal('Submit application');
        expect(wrapper.find('.submit-button input').attributes('disabled')).to.equal(undefined);
        expect(wrapper.findComponent(PrivilegePurchaseAcceptUI).exists()).to.equal(false);
    });
    it('should resubmit a needs attention application with empty payment data and route to the updated success page', async () => {
        await completeNeedsAttentionApplication();

        const wrapper = await mountPage('4', mountShallow);
        const component = wrapper.vm;
        const dispatchSpy = sinon.spy(store, 'dispatch');
        const pushStub = sinon.stub(component.$router, 'push');

        await component.handleFormSubmit();
        dispatchSpy.restore();
        pushStub.restore();

        const attestationCall = dispatchSpy.getCalls().find((call) =>
            call.args[0] === 'user/updateApplicationRequestLicensee');
        const resubmitCall = dispatchSpy.getCalls().find((call) =>
            call.args[0] === 'user/resubmitApplicationRequestLicensee');

        expect(attestationCall?.args[1].data.payment.attestations[0]).to.matchPattern({
            attestationId: 'submission-does-not-guarantee-approval',
            value: true,
        });
        expect(resubmitCall?.args[1].applicationId).to.equal('4');
        expect(resubmitCall?.args[1].requestId).to.be.a('string');
        expect(pushStub.firstCall.args[0]).to.matchPattern({
            name: 'ApplicationSubmitSuccess',
            params: { compact: CompactType.PSYPACT, applicationId: '4' },
            query: { updated: 'true' },
        });
    });
    it('should redirect to the checklist when the application is not ready to submit', async () => {
        const wrapper = await mountPage('1', mountShallow);
        const component = wrapper.vm;
        const replaceStub = sinon.stub(component.$router, 'replace');

        await component.fetchData();
        replaceStub.restore();

        expect(component.isReadyToSubmit).to.equal(false);
        expect(replaceStub.firstCall.args[0]).to.matchPattern({
            name: 'ApplicationChecklist',
            params: { compact: CompactType.PSYPACT, applicationId: '1' },
        });
        expect(wrapper.find('.summary-card').exists()).to.equal(false);
        expect(wrapper.find('.payment-summary-footer').exists()).to.equal(false);
    });
    it('should display a load error when the application cannot be found', async () => {
        const wrapper = await mountPage('not-a-real-application');
        const component = wrapper.vm;

        expect(component.isLoadError).to.equal(true);
        expect(wrapper.find('.payment-summary-load-error').attributes('role')).to.equal('alert');
        expect(wrapper.find('.load-error-message').text())
            .to.equal('We couldn\'t load this application. Please try again later.');
        expect(wrapper.find('.payment-summary-load-error .text-link').text()).to.equal('Back to dashboard');
        expect(wrapper.find('.summary-card').exists()).to.equal(false);
        expect(wrapper.find('.payment-summary-footer').exists()).to.equal(false);
    });
    it('should disable submission when the submit attestation is missing from the application', async () => {
        const wrapper = await mountPage('not-a-real-application', mountShallow);
        const component = wrapper.vm;

        component.fetchedApplication = new Application({ id: 'not-a-real-application', attestations: [] });
        component.formData.submitAttestation.value = true;
        await nextTick();

        expect(component.submitAttestation).to.equal(null);
        expect(component.isSubmitAttestationUnavailable).to.equal(true);
        expect(component.isSubmitAvailable).to.equal(false);
        expect(component.isSubmitEnabled).to.equal(false);
    });
    it('should prep the payment attestation request data with the accepted attestation', async () => {
        const wrapper = await mountPage('7', mountShallow);
        const component = wrapper.vm;

        component.formData.submitAttestation.value = true;

        const requestData: any = component.prepAttestationRequestData();

        expect(requestData).to.matchPattern({
            id: '7',
            payment: {
                attestations: [{
                    attestationId: 'submission-does-not-guarantee-approval',
                    value: true,
                }],
            },
        });
    });
    it('should submit with the payment widget response and route to the success page', async () => {
        const wrapper = await mountPage('7', mountShallow);
        const component = wrapper.vm;
        const dispatchSpy = sinon.spy(store, 'dispatch');
        const pushStub = sinon.stub(component.$router, 'push');
        const opaqueData = { dataDescriptor: 'test-descriptor', dataValue: 'test-value' };
        const homeStateTypes = component.application.homeState.applicationTypes.map((homeState) => ({
            applicationType: homeState.applicationType,
            state: homeState.state,
            startDate: homeState.startDate,
        }));

        component.formData.submitAttestation.value = true;
        await component.acceptUiSuccessResponse({ opaqueData });
        dispatchSpy.restore();
        pushStub.restore();

        const attestationCall = dispatchSpy.getCalls().find((call) =>
            call.args[0] === 'user/updateApplicationRequestLicensee');
        const submitCall = dispatchSpy.getCalls().find((call) =>
            call.args[0] === 'user/submitApplicationRequestLicensee');
        const updatedApplication = await submitCall?.returnValue;

        expect(attestationCall?.args[1].data.payment.attestations[0].value).to.equal(true);
        expect(submitCall?.args[1].applicationId).to.equal('7');
        expect(submitCall?.args[1].requestId).to.be.a('string');
        expect(submitCall?.args[1].opaqueData).to.matchPattern(opaqueData);
        expect(updatedApplication.homeState.applicationTypes.map((homeState) => ({
            applicationType: homeState.applicationType,
            state: homeState.state,
            startDate: homeState.startDate,
        }))).to.matchPattern(homeStateTypes);
        expect(component.formErrorMessage).to.equal('');
        expect(pushStub.firstCall.args[0]).to.matchPattern({
            name: 'ApplicationSubmitSuccess',
            params: { compact: CompactType.PSYPACT, applicationId: '7' },
            query: {},
        });
    });
    it('should submit a fee waived application with empty payment data from the form', async () => {
        const wrapper = await mountPage('2', mountShallow);
        const component = wrapper.vm;
        const dispatchSpy = sinon.spy(store, 'dispatch');
        const pushStub = sinon.stub(component.$router, 'push');

        const homeStateTypes = component.application.homeState.applicationTypes.map((homeState) => ({
            applicationType: homeState.applicationType,
            state: homeState.state,
            startDate: homeState.startDate,
        }));

        component.formData.submitAttestation.value = true;
        await component.handleFormSubmit();
        dispatchSpy.restore();
        pushStub.restore();

        const attestationCall = dispatchSpy.getCalls().find((call) =>
            call.args[0] === 'user/updateApplicationRequestLicensee');
        const submitCall = dispatchSpy.getCalls().find((call) =>
            call.args[0] === 'user/submitApplicationRequestLicensee');
        const updatedApplication = await submitCall?.returnValue;

        expect(attestationCall?.args[1].data.payment.attestations[0].value).to.equal(true);
        expect(submitCall?.args[1].applicationId).to.equal('2');
        expect(submitCall?.args[1].opaqueData).to.matchPattern({});
        expect(updatedApplication.homeState.applicationTypes.map((homeState) => ({
            applicationType: homeState.applicationType,
            state: homeState.state,
            startDate: homeState.startDate,
        }))).to.matchPattern(homeStateTypes);
        expect(pushStub.firstCall.args[0]).to.matchPattern({
            name: 'ApplicationSubmitSuccess',
            params: { compact: CompactType.PSYPACT, applicationId: '2' },
            query: {},
        });
    });
    it('should not submit from the form on the paid path', async () => {
        const wrapper = await mountPage('7', mountShallow);
        const component = wrapper.vm;
        const submitStub = sinon.stub(component, 'handleSubmit');

        component.formData.submitAttestation.value = true;
        await component.handleFormSubmit();
        submitStub.restore();

        expect(submitStub.notCalled).to.equal(true);
    });
    it('should not submit when the attestation is not accepted', async () => {
        const wrapper = await mountPage('7', mountShallow);
        const component = wrapper.vm;
        const dispatchSpy = sinon.spy(store, 'dispatch');

        sinon.stub(component, 'showInvalidFormError');
        await component.handleSubmit({});
        dispatchSpy.restore();

        expect(dispatchSpy.calledWith('user/updateApplicationRequestLicensee')).to.equal(false);
    });
    it('should display the server error message when submission fails', async () => {
        const wrapper = await mountPage('7');
        const component = wrapper.vm;
        const dispatchStub = sinon.stub(component.$store, 'dispatch').rejects({ message: 'Card declined' });
        const scrollStub = sinon.stub(component, 'scrollToElement');

        component.formData.submitAttestation.value = true;
        await component.handleSubmit({});
        await nextTick();
        dispatchStub.restore();

        expect(component.isFormLoading).to.equal(false);
        expect(component.isFormError).to.equal(true);
        expect(wrapper.find('#submit-error').text()).to.equal('Card declined');
        expect(wrapper.find('#submit-error').attributes('role')).to.equal('alert');
        expect(scrollStub.calledWith('submit-error')).to.equal(true);
    });
    it('should route to success when a timed-out payment has reached staff review', async () => {
        const wrapper = await mountPage('7', mountShallow);
        const component = wrapper.vm;
        const pushStub = sinon.stub(component.$router, 'push');
        const dispatchStub = sinon.stub(component.$store, 'dispatch').callsFake((action) => {
            if (action === 'user/getApplicationsRequestLicensee') {
                component.application.status = ApplicationStatus.STAFF_REVIEW;
            }

            if (action === 'user/submitApplicationRequestLicensee') {
                const pendingError = new Error('still processing');

                (pendingError as any).isPendingTimeout = true;

                return Promise.reject(pendingError);
            }

            return Promise.resolve(component.application);
        });

        component.formData.submitAttestation.value = true;
        await component.handleSubmit({});
        dispatchStub.restore();
        pushStub.restore();

        expect(component.formErrorMessage).to.equal('');
        expect(pushStub.firstCall.args[0]).to.matchPattern({
            name: 'ApplicationSubmitSuccess',
            params: { compact: CompactType.PSYPACT, applicationId: '7' },
            query: {},
        });
    });
    it('should keep processing feedback visible when the refreshed application is not ready to submit', async () => {
        const wrapper = await mountPage('7');
        const component = wrapper.vm;
        const dispatchStub = sinon.stub(component.$store, 'dispatch').callsFake((action) => {
            if (action === 'user/getApplicationsRequestLicensee') {
                component.application.status = ApplicationStatus.INTERNAL_ERROR;
            }

            if (action === 'user/submitApplicationRequestLicensee') {
                const pendingError = new Error('still processing');

                (pendingError as any).isPendingTimeout = true;

                return Promise.reject(pendingError);
            }

            return Promise.resolve(component.application);
        });

        component.formData.submitAttestation.value = true;
        await component.handleSubmit({});
        await nextTick();
        dispatchStub.restore();

        expect(component.isReadyToSubmit).to.equal(false);
        expect(wrapper.find('.back-link').exists()).to.equal(true);
        expect(wrapper.find('.summary-card').exists()).to.equal(false);
        expect(wrapper.find('#submit-error').text())
            .to.equal('Your request is still processing. Please check your dashboard again in a few minutes.');
    });
    it('should route to the success page for any successful submission response', async () => {
        const wrapper = await mountPage('7', mountShallow);
        const component = wrapper.vm;
        const dispatchStub = sinon.stub(component.$store, 'dispatch')
            .resolves(new Application({ id: '7', status: ApplicationStatus.STAFF_REVIEW }));
        const pushStub = sinon.stub(component.$router, 'push');

        component.formData.submitAttestation.value = true;
        await component.handleSubmit({});
        dispatchStub.restore();
        pushStub.restore();

        expect(component.formErrorMessage).to.equal('');
        expect(pushStub.firstCall.args[0]).to.matchPattern({
            name: 'ApplicationSubmitSuccess',
            params: { compact: CompactType.PSYPACT, applicationId: '7' },
            query: {},
        });
    });
    it('should not route or show an error when the submission response is empty', async () => {
        const wrapper = await mountPage('7', mountShallow);
        const component = wrapper.vm;
        const dispatchStub = sinon.stub(component.$store, 'dispatch').resolves(null);
        const pushStub = sinon.stub(component.$router, 'push');

        component.formData.submitAttestation.value = true;
        await component.handleSubmit({});
        dispatchStub.restore();
        pushStub.restore();

        expect(pushStub.notCalled).to.equal(true);
        expect(component.formErrorMessage).to.equal('');
        expect(component.isFormLoading).to.equal(false);
    });
    it('should display an error when the payment widget returns an error', async () => {
        const wrapper = await mountPage('7', mountShallow);
        const component = wrapper.vm;
        const scrollStub = sinon.stub(component, 'scrollToElement');

        await component.acceptUiErrorResponse();

        expect(component.isFormError).to.equal(true);
        expect(component.formErrorMessage)
            .to.equal('There was an error confirming your payment details. Please try again.');
        expect(scrollStub.calledWith('submit-error')).to.equal(true);
    });
    it('should mock populate a valid form, then scroll to the footer', async () => {
        const wrapper = await mountPage('7', mountShallow);
        const component = wrapper.vm;
        const scrollStub = sinon.stub(component, 'scrollToElement');

        await component.mockPopulate();

        expect(component.isFormValid).to.equal(true);
        expect(component.formData.submitAttestation.value).to.equal(true);
        expect(scrollStub.calledOnceWith('payment-summary-footer')).to.equal(true);
    });
    it('should reset and refetch when the application ID changes', async () => {
        const wrapper = await mountPage('7', mountShallow);
        const component = wrapper.vm;

        component.formData.submitAttestation.value = true;
        component.formErrorMessage = 'Previous error';

        await component.$router.push({
            name: 'ApplicationPaymentSummary',
            params: { compact: CompactType.PSYPACT, applicationId: '2' },
        });
        await nextTick();

        expect(component.hasFetched).to.equal(false);
        expect(component.fetchedApplication).to.equal(null);
        expect(component.formData.submitAttestation.value).to.equal(false);
        expect(component.formErrorMessage).to.equal('');

        await component.fetchData();

        expect(component.application?.id).to.equal('2');
    });
});
