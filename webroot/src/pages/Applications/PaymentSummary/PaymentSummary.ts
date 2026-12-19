//
//  PaymentSummary.ts
//  CompactConnect
//
//  Created by InspiringApps on 12/10/2026.
//

import {
    Component,
    mixins,
    Watch,
    toNative
} from 'vue-facing-decorator';
import { reactive, computed, nextTick } from 'vue';
import MixinForm from '@components/Forms/_mixins/form.mixin';
import InputCheckbox from '@components/Forms/InputCheckbox/InputCheckbox.vue';
import InputSubmit from '@components/Forms/InputSubmit/InputSubmit.vue';
import MockPopulate from '@components/Forms/MockPopulate/MockPopulate.vue';
import PrivilegePurchaseAcceptUI, { AcceptUiResponse } from '@components/PrivilegePurchaseAcceptUI/PrivilegePurchaseAcceptUI.vue';
import PageLoadingMask from '@components/Page/PageLoadingMask/PageLoadingMask.vue';
import {
    Application,
    ApplicationAttestation,
    ApplicationAttestationsSerializer,
    ApplicationSection,
    ApplicationStatus,
    ApplicationType
} from '@models/Application/Application.model';
import { ApplicationConfig } from '@models/ApplicationConfig/ApplicationConfig.model';
import { PaymentSdkConfig } from '@models/CompactFeeConfig/CompactFeeConfig.model';
import { FormInput } from '@models/FormInput/FormInput.model';
import Joi from 'joi';
import { v4 as uuidv4 } from 'uuid';

export const submitAttestationId = 'submission-does-not-guarantee-approval';
export const applicationTermsUrl = 'https://psypact.gov/page/Application_FAQs';

export interface FeeLineItem {
    type: ApplicationType;
    label: string;
    amount: number;
    amountDisplay: string;
}

interface ApplicationTypeConfig {
    key?: string;
    abbrev?: string;
}

@Component({
    name: 'PaymentSummary',
    components: {
        InputCheckbox,
        InputSubmit,
        MockPopulate,
        PrivilegePurchaseAcceptUI,
        PageLoadingMask,
    }
})
class PaymentSummary extends mixins(MixinForm) {
    //
    // Data
    //
    hasFetched = false;
    fetchedApplication: Application | null = null;
    isPageActive = true;
    formErrorMessage = '';
    applicationTermsUrl = applicationTermsUrl;
    submitRequestId = ''; // Retries must reuse the same ID so the server can't charge twice

    //
    // Lifecycle
    //
    async created() {
        this.initFormInputs();
        await this.fetchData();
    }

    beforeUnmount() {
        this.isPageActive = false;
        this.closeAcceptUiPopup();
    }

    //
    // Computed
    //
    get userStore(): any {
        return this.$store.state.user;
    }

    get compactType(): string {
        return this.userStore.currentCompact?.type || String(this.$route.params.compact || '');
    }

    get applicationId(): string {
        return String(this.$route.params.applicationId || '');
    }

    get hasChecklistRoute(): boolean {
        return Boolean(this.compactType && this.applicationId);
    }

    get checklistRoute(): object {
        return {
            name: 'ApplicationChecklist',
            params: { compact: this.compactType, applicationId: this.applicationId },
        };
    }

    get storeApplication(): Application | null {
        const applications: Array<Application> = this.userStore.model?.licensee?.applications || [];

        return applications.find((application) => String(application.id) === this.applicationId) || null;
    }

    get application(): Application | null {
        return this.storeApplication || this.fetchedApplication;
    }

    get applicationConfig(): ApplicationConfig | null {
        return this.userStore.applicationConfig;
    }

    get paymentSdkConfig(): PaymentSdkConfig | null {
        return this.applicationConfig?.paymentSdkConfig || null;
    }

    get isLoadError(): boolean {
        return this.hasFetched && !this.application;
    }

    get isReadyToSubmit(): boolean {
        const { application } = this;

        return Boolean(application?.isEditableByApplicant() && application?.areAllSectionsCompleteForApplicant());
    }

    get isFeeWaived(): boolean {
        return this.application?.isFeeWaived() || false;
    }

    get isResubmission(): boolean {
        return this.application?.isNeedsAttention() || false;
    }

    get isPaymentRequired(): boolean {
        return this.application?.isPaymentRequired() || false;
    }

    get isFeeUnavailable(): boolean {
        return this.hasFetched && this.isPaymentRequired && !this.applicationConfig;
    }

    get submitAttestation(): ApplicationAttestation | null {
        const attestations: Array<ApplicationAttestation> = this.application?.payment?.attestations || [];

        return attestations.find((attestation) => attestation.attestationId === submitAttestationId) || null;
    }

    get isSubmitAttestationUnavailable(): boolean {
        return Boolean(this.application) && !this.submitAttestation;
    }

    get isSubmitAvailable(): boolean {
        return Boolean(this.submitAttestation) && !this.isFeeUnavailable;
    }

    get isSubmitEnabled(): boolean {
        const canSubmitPayment = !this.isPaymentRequired || Boolean(this.paymentSdkConfig);

        return this.isSubmitAvailable && this.isFormValid && !this.isFormLoading && canSubmitPayment;
    }

    get applicationTypeConfigs(): Array<ApplicationTypeConfig> {
        return this.$tm('application.applicationTypes') || [];
    }

    get feeLineItems(): Array<FeeLineItem> {
        const types: Array<ApplicationType> = this.application?.types || [];
        const paymentCompensated: Array<ApplicationType> = this.application?.paymentCompensated || [];

        return types.map((type) => {
            const typeConfig = this.applicationTypeConfigs.find((config) => config.key === type);
            const amount = (!this.isPaymentRequired || paymentCompensated.includes(type))
                ? 0
                : (this.applicationConfig?.feeForType(type) || 0);

            return {
                type,
                label: this.$t('application.applicationTypeFee', { type: typeConfig?.abbrev || type }),
                amount,
                amountDisplay: this.formatAmount(amount),
            };
        });
    }

    get totalFeeDisplay(): string {
        return this.formatAmount(this.feeLineItems.reduce((total, lineItem) => total + lineItem.amount, 0));
    }

    get pageTitle(): string {
        let title = this.$t('application.paymentSummaryTitle');

        if (this.isResubmission) {
            title = this.$t('application.resubmitSummaryTitle');
        } else if (this.isFeeWaived) {
            title = this.$t('application.submitSummaryTitle');
        }

        return title;
    }

    get pageIntro(): string {
        let intro = this.$t('application.paymentSummaryIntro');

        if (this.isResubmission) {
            intro = this.$t('application.resubmitSummaryIntro');
        } else if (this.isFeeWaived) {
            intro = this.$t('application.submitSummaryIntro');
        }

        return intro;
    }

    get submitLabel(): string {
        let label = this.$t('application.payAndSubmit');

        if (this.isFormLoading) {
            label = this.$t('application.submittingApplication');
        } else if (!this.isPaymentRequired) {
            label = this.$t('application.submitApplication');
        }

        return label;
    }

    get isMockPopulateEnabled(): boolean {
        return Boolean(this.$envConfig.isDevelopment);
    }

    //
    // Methods
    //
    async fetchData(): Promise<void> {
        const { applicationId } = this;
        const [ application ] = await Promise.all([
            this.$store.dispatch('user/getApplicationRequestLicensee', { applicationId }),
            this.$store.dispatch('user/getApplicationConfigRequest', { compact: this.compactType }),
        ]);

        if (applicationId === this.applicationId) {
            this.fetchedApplication = application || null;
            this.hasFetched = true;

            if (this.application && !this.isReadyToSubmit && this.isPageActive) {
                this.goToChecklist();
            } else if (this.submitAttestation?.value === true) {
                this.populateFormInput(this.formData.submitAttestation, true);
                this.checkValidForAll();
            }
        }
    }

    initFormInputs(): void {
        this.formData = reactive({
            submitAttestation: new FormInput({
                id: 'submit-attestation',
                name: 'submit-attestation',
                label: computed(() => this.submitAttestation?.text || ''),
                validation: Joi.boolean().valid(true).required().messages({
                    'any.required': this.$t('inputErrors.required'),
                    'boolean.base': this.$t('inputErrors.required'),
                    'any.only': this.$t('inputErrors.required'),
                }),
                value: false,
            }),
            submit: new FormInput({
                isSubmitInput: true,
                id: 'submit-application',
            }),
        });
        this.watchFormInputs();
    }

    formatAmount(amount: number): string {
        return `$${amount.toFixed(2)}`;
    }

    prepAttestationRequestData(): object {
        const application = this.application as Application;
        const paymentAttestations: Array<ApplicationAttestation> = application.payment?.attestations || [];
        const attestations = paymentAttestations.map((attestation) => (
            (attestation.attestationId === submitAttestationId)
                ? { ...attestation, value: this.formValues.submitAttestation }
                : attestation
        ));

        return {
            id: application.id,
            [ApplicationSection.PAYMENT]: {
                attestations: ApplicationAttestationsSerializer.toServer(attestations),
            },
        };
    }

    getSubmitRequestId(): string {
        if (!this.submitRequestId) {
            this.submitRequestId = uuidv4();
        }

        return this.submitRequestId;
    }

    handlePaymentButtonClick(): void {
        this.validateAll({ asTouched: true });
    }

    async handleFormSubmit(): Promise<void> {
        // The paid path submits through the payment widget response instead
        if (!this.isPaymentRequired) {
            await this.handleSubmit({});
        }
    }

    async acceptUiSuccessResponse(response: AcceptUiResponse): Promise<void> {
        await this.handleSubmit(response?.opaqueData || {});
    }

    async acceptUiErrorResponse(): Promise<void> {
        await this.showFormErrorMessage(this.$t('payment.confirmCardDetailsError'));
    }

    async showFormErrorMessage(message: string): Promise<void> {
        this.isFormError = true;
        this.formErrorMessage = message;
        await nextTick();
        this.scrollToElement('submit-error');
    }

    async handleSubmit(opaqueData: object = {}): Promise<void> {
        this.validateAll({ asTouched: true });

        if (this.isFormValid && this.isSubmitAvailable && !this.isFormLoading) {
            const { applicationId, isResubmission } = this;
            let errorMessage = '';

            this.startFormLoading();
            this.formErrorMessage = '';

            try {
                const requestId = this.getSubmitRequestId();
                let application = await this.$store.dispatch('user/updateApplicationRequestLicensee', {
                    data: this.prepAttestationRequestData(),
                });

                if (application && isResubmission) {
                    application = await this.$store.dispatch('user/resubmitApplicationRequestLicensee', {
                        applicationId,
                        requestId,
                    });
                } else if (application) {
                    application = await this.$store.dispatch('user/submitApplicationRequestLicensee', {
                        applicationId,
                        requestId,
                        opaqueData,
                    });
                }

                if (application) {
                    this.goToSuccess(applicationId, isResubmission);
                }
            } catch (err: any) {
                if (err?.isPendingTimeout) {
                    await this.$store.dispatch('user/getApplicationsRequestLicensee');

                    const refreshedStatus = this.application?.status;
                    const submittedStatuses = (isResubmission)
                        ? [
                            ApplicationStatus.FIRST_REVIEW,
                            ApplicationStatus.SECOND_REVIEW,
                            ApplicationStatus.FINAL_REVIEW,
                        ]
                        : [ApplicationStatus.STAFF_REVIEW];

                    // The list refresh can land after the poll gives up; treat that as a completed submission
                    if (refreshedStatus && submittedStatuses.includes(refreshedStatus)) {
                        this.goToSuccess(applicationId, isResubmission);
                    } else {
                        errorMessage = this.$t('application.requestProcessing');
                    }
                } else {
                    errorMessage = err?.message || this.$t('application.submitError');
                }
            } finally {
                this.endFormLoading();
            }

            if (errorMessage && this.isPageActive && applicationId === this.applicationId) {
                await this.showFormErrorMessage(errorMessage);
            }
        }
    }

    goToSuccess(applicationId: string, isResubmission = false): void {
        if (this.isPageActive && applicationId === this.applicationId) {
            this.$router.push({
                name: 'ApplicationSubmitSuccess',
                params: { compact: this.compactType, applicationId },
                query: (isResubmission) ? { updated: 'true' } : {},
            });
        }
    }

    scrollToElement(elementId: string): void {
        const element = document.getElementById(elementId);

        if (element && typeof element.scrollIntoView === 'function') {
            element.scrollIntoView({ behavior: 'smooth', block: 'center' });
        }
    }

    goToChecklist(): void {
        this.$router.replace(this.checklistRoute);
    }

    async mockPopulate(): Promise<void> {
        // Test credit card number for the payment widget sandbox
        navigator.clipboard?.writeText(`5424 0000 0000 0015`);
        this.formData.submitAttestation.value = true;
        this.validateAll({ asTouched: true });
        await nextTick();
        this.scrollToElement('payment-summary-footer');
    }

    closeAcceptUiPopup(): void {
        const acceptUiComponent = this.$refs.acceptUiComponent as any;

        if (acceptUiComponent && typeof acceptUiComponent.unloadPaymentDetailsUi === 'function') {
            acceptUiComponent.unloadPaymentDetailsUi();
        }
    }

    //
    // Watchers
    //
    @Watch('applicationId') async onApplicationIdChange(): Promise<void> {
        this.fetchedApplication = null;
        this.hasFetched = false;
        this.formErrorMessage = '';
        this.submitRequestId = '';
        this.formData.submitAttestation.value = false;
        await this.fetchData();
    }
}

export default toNative(PaymentSummary);

// export default PaymentSummary;
