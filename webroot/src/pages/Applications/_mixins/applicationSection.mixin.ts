//
//  applicationSection.mixin.ts
//  CompactConnect
//
//  Created by InspiringApps on 11/24/2026.
//

import { Component, mixins, Watch } from 'vue-facing-decorator';
import { computed, markRaw, nextTick } from 'vue';
import { stateList } from '@/app.config';
import MixinForm from '@components/Forms/_mixins/form.mixin';
import {
    Application,
    ApplicationAttestation,
    ApplicationAttestationsSerializer,
    ApplicationReview,
    ApplicationSection,
    ApplicationType,
    ApplicantSectionStatus,
    InterfaceApplicationCreate
} from '@models/Application/Application.model';
import { FormInput } from '@models/FormInput/FormInput.model';
import { State } from '@models/State/State.model';
import { ApplicationDocumentUploadBatchResult } from '@store/user/user.actions';
import Joi from 'joi';
import { isValidPhoneNumber } from 'libphonenumber-js';
import moment from 'moment';

export interface SelectOption {
    value: string | number | boolean | null;
    name: string;
    isDisabled?: boolean;
}

export const applicationSectionRoutes: Record<ApplicationSection, string> = {
    [ApplicationSection.PERSONAL_INFORMATION]: 'ApplicationPersonalInformation',
    [ApplicationSection.LICENSE_HISTORY]: 'ApplicationLicenseHistory',
    [ApplicationSection.EDUCATION]: 'ApplicationEducation',
    [ApplicationSection.CONDUCT_HISTORY]: 'ApplicationConductHistory',
    [ApplicationSection.HOME_STATE]: 'ApplicationHomeState',
    [ApplicationSection.ACKNOWLEDGEMENTS]: 'ApplicationAcknowledgements',
    [ApplicationSection.PAYMENT]: 'ApplicationPaymentSummary',
};

export const applicationSectionOrder: Array<ApplicationSection> = [
    ApplicationSection.PERSONAL_INFORMATION,
    ApplicationSection.LICENSE_HISTORY,
    ApplicationSection.EDUCATION,
    ApplicationSection.CONDUCT_HISTORY,
    ApplicationSection.HOME_STATE,
    ApplicationSection.ACKNOWLEDGEMENTS,
];

export const applicationTextMaxLength = 80;
export const applicationDocumentTypes = [
    'application/pdf',
    'image/png',
    'image/jpeg',
    'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
];
export const applicationDocumentExtensions = ['pdf', 'jpg', 'jpeg', 'png', 'docx'];
export const applicationDocumentMaxSizeMb = 10;
export const applicationDocumentMinSizeBytes = 1;

export const createMockPdfFile = (filename: string, text = 'Test file'): File => {
    const escapedText = text.replace(/[\\()]/g, '\\$&');
    const contentStream = `BT /F1 18 Tf 72 720 Td (${escapedText}) Tj ET\n`;
    const objects = [
        '1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n',
        '2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n',
        '3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792]'
            + ' /Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>\nendobj\n',
        '4 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>\nendobj\n',
        `5 0 obj\n<< /Length ${contentStream.length} >>\nstream\n${contentStream}endstream\nendobj\n`,
    ];
    let pdf = '%PDF-1.4\n';
    const offsets: Array<number> = [];

    objects.forEach((object) => {
        offsets.push(pdf.length);
        pdf += object;
    });

    const xrefOffset = pdf.length;
    const xrefEntries = offsets
        .map((offset) => `${String(offset).padStart(10, '0')} 00000 n \n`)
        .join('');

    pdf += `xref\n0 ${objects.length + 1}\n0000000000 65535 f \n${xrefEntries}`;
    pdf += `trailer\n<< /Size ${objects.length + 1} /Root 1 0 R >>\nstartxref\n${xrefOffset}\n%%EOF\n`;

    return new File([pdf], filename, { type: 'application/pdf' });
};

@Component({
    name: 'MixinApplicationSection',
})
class MixinApplicationSection extends mixins(MixinForm) {
    //
    // Data
    //
    sectionKey: ApplicationSection = ApplicationSection.PERSONAL_INFORMATION;
    hasFetched = false;
    fetchedApplication: Application | null = null;
    isFormReady = false;
    isPageActive = true;
    saveApplicationId = '';
    activeSaveFormData: Record<string, FormInput> | null = null;
    formRenderKey = 0;
    watchedFormKeys: Array<string> = [];

    //
    // Lifecycle
    //
    async created() {
        await this.fetchApplication();
    }

    beforeUnmount() {
        this.isPageActive = false;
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

    get storeApplication(): Application | null {
        const applications: Array<Application> = this.userStore.model?.licensee?.applications || [];

        return applications.find((application) => String(application.id) === this.applicationId) || null;
    }

    get application(): Application | null {
        return this.storeApplication || this.fetchedApplication;
    }

    get applicationData(): InterfaceApplicationCreate {
        return (this.application || {}) as InterfaceApplicationCreate;
    }

    get sectionData(): any {
        return (this.applicationData as any)[this.sectionKey] || {};
    }

    get isLoadError(): boolean {
        return this.hasFetched && !this.application;
    }

    get isEditable(): boolean {
        return this.application?.isEditableByApplicant() || false;
    }

    get sectionTitle(): string {
        const sectionConfigs = this.$tm('application.applicationSections') || [];
        const sectionConfig = sectionConfigs.find((config) => config.key === this.sectionKey);

        return sectionConfig?.name || '';
    }

    get isNeedsAttention(): boolean {
        return this.sectionData.applicantStatus === ApplicantSectionStatus.NEEDS_ATTENTION;
    }

    get attentionNotes(): Array<string> {
        const reviews: Array<ApplicationReview> = this.sectionData.reviews || [];

        return reviews
            .map((review) => review.notesForApplicant || '')
            .filter((note) => Boolean(note));
    }

    get nextRoute(): object {
        const sectionIndex = applicationSectionOrder.indexOf(this.sectionKey);
        const nextSection = applicationSectionOrder[sectionIndex + 1];
        const params = { compact: this.compactType, applicationId: this.applicationId };

        return (nextSection)
            ? { name: applicationSectionRoutes[nextSection], params }
            : { name: 'ApplicationChecklist', params };
    }

    get isMockPopulateEnabled(): boolean {
        return Boolean(this.$envConfig?.isDevelopment);
    }

    get saveLabel(): string {
        let label = this.$t('common.save');

        if (this.isFormLoading) {
            label = this.$t('common.saving');
        } else if (this.isFormSuccessful) {
            label = this.$t('common.saved');
        }

        return label;
    }

    get isSaveEnabled(): boolean {
        return this.isEditable && !this.isFormLoading && !this.isFormSuccessful;
    }

    get yesNoOptions(): Array<SelectOption> {
        return [
            { value: true, name: this.$t('common.yes') },
            { value: false, name: this.$t('common.no') },
        ];
    }

    get stateOptions(): Array<SelectOption> {
        return this.getStateOptions(this.$t('application.selectState'));
    }

    get attestationMessages(): any {
        const required = this.$t('inputErrors.required');

        return {
            'any.required': required,
            'boolean.base': required,
            'any.only': this.$t('application.mustAnswerYes'),
        };
    }

    get applicationFileConfig(): any {
        return {
            accepts: applicationDocumentTypes,
            acceptExtensions: applicationDocumentExtensions,
            allowMultiple: true,
            minSizeBytes: applicationDocumentMinSizeBytes,
            maxSizeMbPer: applicationDocumentMaxSizeMb,
            maxSizeMbAll: applicationDocumentMaxSizeMb * 5,
            hint: computed(() => this.$t('application.fileTypesHint')),
        };
    }

    //
    // Methods
    //
    async fetchApplication(): Promise<void> {
        const { applicationId } = this;
        const application = await this.$store.dispatch('user/getApplicationRequestLicensee', { applicationId });

        if (applicationId === this.applicationId) {
            this.fetchedApplication = application || null;
            this.hasFetched = true;

            if (this.application && this.isPageActive) {
                this.initFormInputs();
                this.isFormReady = true;
            }
        }
    }

    getStateOptions(placeholder: string): Array<SelectOption> {
        const options: Array<SelectOption> = [{ value: '', name: placeholder }];

        stateList.forEach((stateAbbrev) => {
            options.push({
                value: stateAbbrev.toLowerCase(),
                name: new State({ abbrev: stateAbbrev }).name(),
            });
        });

        return options;
    }

    valueOrEmpty(value: any): any {
        return value ?? '';
    }

    textValidation(config: { isRequired?: boolean, max?: number } = {}): Joi.StringSchema {
        const { isRequired = true, max = applicationTextMaxLength } = config;
        const validation = Joi.string().max(max);

        return ((isRequired) ? validation.required() : validation.allow(''))
            .messages(this.joiMessages.string) as Joi.StringSchema;
    }

    dateValidation(isRequired = true): Joi.StringSchema {
        const validation = Joi.string().pattern(/^\d{2}\/\d{2}\/\d{4}$/).custom((value, helpers) => {
            const parsed = moment(value, 'MM/DD/YYYY', true);
            const isFuture = parsed.isValid() && parsed.isAfter(moment(), 'day');

            return (isFuture) ? helpers.error('date.future') : value;
        });

        return ((isRequired) ? validation.required() : validation.allow(''))
            .messages({
                ...this.joiMessages.dateWithFormat('MM/DD/YYYY'),
                'date.future': this.$t('inputErrors.futureDate'),
            }) as Joi.StringSchema;
    }

    phoneValidation(isRequired = true): Joi.StringSchema {
        const validation = Joi.string().custom((value, helpers) => (
            (isValidPhoneNumber(value)) ? value : helpers.error('string.phone')
        ));

        return ((isRequired) ? validation.required() : validation.allow(''))
            .messages({
                ...this.joiMessages.string,
                'string.phone': this.$t('inputErrors.phone'),
            }) as Joi.StringSchema;
    }

    numericValidation(length: number, isRequired = true): Joi.StringSchema {
        const validation = Joi.string().pattern(new RegExp(`^\\d{${length}}$`));

        return ((isRequired) ? validation.required() : validation.allow(''))
            .messages({
                ...this.joiMessages.string,
                'string.pattern.base': this.$t('application.numericLengthFormat', { length }),
            }) as Joi.StringSchema;
    }

    getAttestationKey(attestation: ApplicationAttestation, prefix = 'attestation'): string {
        return `${prefix}-${attestation.attestationId}`;
    }

    createYesNoInput(config: {
        name: string,
        label: any,
        value?: boolean | null,
        isRequired?: boolean,
        mustBeTrue?: boolean,
    }): FormInput {
        const {
            name, label, value = null, isRequired = true, mustBeTrue = false
        } = config;
        let validation = (mustBeTrue) ? Joi.boolean().valid(true) : Joi.boolean();

        validation = (isRequired) ? validation.required() : validation.allow(null);

        // The radio group is labelled by an element with an id matching the input name
        return new FormInput({
            id: `${name}-group`,
            name,
            label,
            shouldHideLabel: true,
            value: value ?? null,
            valueOptions: this.yesNoOptions,
            validation: validation.messages(this.attestationMessages),
        });
    }

    createAttestationRadioInput(
        attestation: ApplicationAttestation,
        config: { prefix?: string, mustBeTrue?: boolean } = {}
    ): FormInput {
        const { prefix, mustBeTrue = false } = config;

        return this.createYesNoInput({
            name: this.getAttestationKey(attestation, prefix),
            label: attestation.text || '',
            value: attestation.value,
            mustBeTrue,
        });
    }

    createAttestationCheckboxInput(attestation: ApplicationAttestation, prefix?: string): FormInput {
        const key = this.getAttestationKey(attestation, prefix);

        return new FormInput({
            id: key,
            name: key,
            label: attestation.text || '',
            value: attestation.value === true,
            validation: Joi.boolean().valid(true).required().messages(this.attestationMessages),
        });
    }

    prepAttestations(attestations: Array<ApplicationAttestation> = [], config: { prefix?: string } = {}): Array<any> {
        const { prefix } = config;

        return ApplicationAttestationsSerializer.toServer(attestations.map((attestation) => {
            const formInput = this.formData[this.getAttestationKey(attestation, prefix)];
            const value = (formInput) ? formInput.value : attestation.value;

            return { ...attestation, value };
        }));
    }

    createFileInput(id: string, label: string): FormInput {
        return new FormInput({
            id,
            name: id,
            label,
            shouldHideLabel: true,
            value: [],
            fileConfig: this.applicationFileConfig,
        });
    }

    async uploadFiles(
        files: Array<File> = [],
        config: { section?: ApplicationSection, applicationType?: ApplicationType } = {}
    ): Promise<ApplicationDocumentUploadBatchResult> {
        let result: ApplicationDocumentUploadBatchResult = {
            uploadedFiles: [],
            failedFiles: [],
            outcomes: [],
            error: null,
        };

        if (files.length) {
            result = await this.$store.dispatch('user/uploadApplicationDocumentsRequest', {
                applicationId: this.saveApplicationId || this.applicationId,
                section: config.section || this.sectionKey,
                applicationType: config.applicationType,
                files,
            });
        }

        return result;
    }

    async deleteDocument(documentId: string): Promise<Application | null> {
        return this.$store.dispatch('user/deleteApplicationDocumentRequest', {
            applicationId: this.saveApplicationId || this.applicationId,
            documentId,
        });
    }

    async refreshSavedApplication(): Promise<Application> {
        const application = await this.$store.dispatch('user/getApplicationRequestLicensee', {
            applicationId: this.saveApplicationId || this.applicationId,
        });

        if (!application) {
            throw new Error(this.$t('application.sectionRefreshError'));
        }

        return application;
    }

    setFileInputFiles(formInput?: FormInput, files: Array<File> = []): void {
        if (formInput) {
            const fileInput = (this.$el?.querySelector?.(`input#${formInput.id}`)
                || document.getElementById(formInput.id)) as HTMLInputElement | null;

            if (fileInput) {
                /* istanbul ignore if */
                if (typeof DataTransfer === 'function') {
                    const container = new DataTransfer();

                    files.forEach((file) => container.items.add(file));
                    fileInput.files = container.files;
                } else {
                    Object.defineProperty(fileInput, 'files', { value: [...files], configurable: true });
                }

                fileInput.dispatchEvent(new Event('change'));
            } else {
                formInput.value = [...files] as any;
                formInput.validate();
            }
        }
    }

    isCurrentSaveForm(targetApplicationId: string, targetFormData: Record<string, FormInput>): boolean {
        return this.isPageActive && targetApplicationId === this.applicationId && this.formData === targetFormData;
    }

    async syncSectionDocuments(): Promise<Application | null> { // Override in sections with uploaded files.
        return null;
    }

    toggleFormInputs(formInputs: Record<string, FormInput>, isShown: boolean): void {
        const { formData } = this;
        let isChanged = false;

        Object.keys(formInputs).forEach((key) => {
            if (isShown && !formData[key]) {
                formData[key] = formInputs[key];
                isChanged = true;
            } else if (!isShown && formData[key]) {
                delete formData[key];
                isChanged = true;
            }
        });

        if (isChanged) {
            this.watchFormInputs();
        }
    }

    updateInputValidation(formInput: FormInput, validation: Joi.Schema): void {
        if (formInput) {
            formInput.validation = markRaw(validation) as any;
            formInput.validate();
            this.checkValidForAll();
        }
    }

    prepSectionRequestData(): Promise<object> | object { // Placeholder method for implementing section pages.
        return {};
    }

    mockPopulate(): void { // Placeholder method for implementing section pages.
        // Continue
    }

    mockPopulateFiles(): void { // Placeholder method for section pages to populate file inputs after remount.
        // Continue
    }

    populateMockFileInput(formInput: FormInput, file: File): void {
        this.setFileInputFiles(formInput, [file]);
    }

    clearableFormInputs(): Array<FormInput> { // Section pages override this to include hidden conditional inputs.
        return this.formInputs;
    }

    afterClearForm(): void { // Placeholder method for section pages to clear any non-input state.
        // Continue
    }

    clearFormValues(): void {
        this.clearableFormInputs().filter((formInput) => !formInput.isSubmitInput).forEach((formInput) => {
            const isYesNo = (formInput.valueOptions || []).some((option: any) => typeof option.value === 'boolean');
            let value: any = '';

            if (isYesNo) {
                value = null;
            } else if (typeof formInput.value === 'boolean') {
                value = false;
            } else if (Array.isArray(formInput.value)) {
                value = [];
            }

            formInput.value = value;
            formInput.isTouched = false;
            formInput.errorMessage = '';
        });
        this.afterClearForm();
    }

    async remountFormInputs(config: { asTouched?: boolean } = {}): Promise<void> {
        // Some inputs (e.g. file) only read their value on mount, so re-render them after programmatic changes
        this.formRenderKey += 1;
        await nextTick();
        this.validateAll({ skipErrorScroll: true, ...config });
    }

    async handleMockPopulate(): Promise<void> {
        this.mockPopulate();
        await this.remountFormInputs({ asTouched: true });
        this.mockPopulateFiles();
        this.checkValidForAll();
        this.scrollToElement(this.formData.submit?.id);
    }

    async handleClearForm(): Promise<void> {
        this.clearFormValues();
        await this.remountFormInputs();
    }

    scrollToElement(elementId?: string): void {
        const element = (elementId) ? document.getElementById(elementId) : null;

        if (element && typeof element.scrollIntoView === 'function') {
            element.scrollIntoView({ behavior: 'smooth', block: 'center' });
        }
    }

    watchFormInputs(): void {
        const { formData } = this;

        // Section forms re-init after saves & add / remove dynamic inputs, so only watch each key once
        this.formKeys.forEach((key) => {
            if (!formData[key].isSubmitInput && !this.watchedFormKeys.includes(key)) {
                this.watchedFormKeys.push(key);
                this.$watch(`formData.${key}`, () => {
                    this.checkValidForAll();
                    this.updateFormSubmitSuccess('');

                    if (!this.isFormError) {
                        this.updateFormSubmitError('');
                    }
                }, { deep: true });
            }
        });

        this.validateAll({ skipErrorScroll: true });
    }

    updateFormSubmitSuccess(message: string): void {
        this.formSubmitInputs.forEach((submitInput) => {
            submitInput.successMessage = message;
        });

        // Further edits after a successful save need to be saved before continuing
        if (!message) {
            this.isFormSuccessful = false;
        }
    }

    async handleSubmit(): Promise<void> {
        this.validateAll({ asTouched: true });

        if (this.isFormValid && this.isSaveEnabled) {
            const { applicationId, formData: targetFormData } = this;

            this.saveApplicationId = applicationId;
            this.activeSaveFormData = targetFormData;
            this.startFormLoading();

            try {
                const sectionData = await this.prepSectionRequestData();
                let application = await this.$store.dispatch('user/updateApplicationRequestLicensee', {
                    data: {
                        id: applicationId,
                        [this.sectionKey]: sectionData,
                    },
                });

                if (application && this.isCurrentSaveForm(applicationId, targetFormData)) {
                    const syncedApplication = await this.syncSectionDocuments();

                    if (syncedApplication) {
                        application = syncedApplication;
                    }
                }

                if (application && this.isCurrentSaveForm(applicationId, targetFormData)) {
                    this.fetchedApplication = application;
                    this.initFormInputs();
                    this.formRenderKey += 1;
                    await nextTick();
                    this.isFormSuccessful = true;
                    await nextTick();
                    this.scrollToElement('section-continue-button');
                    (this.$el.querySelector('#section-continue-button') as HTMLElement)?.focus();
                }
            } catch (err: any) {
                if (this.isCurrentSaveForm(applicationId, targetFormData)) {
                    this.setError(err?.message || this.$t('serverErrors.networkError'));
                }
            } finally {
                if (this.activeSaveFormData === targetFormData) {
                    this.saveApplicationId = '';
                    this.activeSaveFormData = null;
                    this.endFormLoading();
                }
            }
        }
    }

    continueToNextSection(): void {
        this.$router.push(this.nextRoute);
    }

    //
    // Watchers
    //
    @Watch('applicationId') async onApplicationIdChange(): Promise<void> {
        this.fetchedApplication = null;
        this.hasFetched = false;
        this.isFormReady = false;
        this.isFormSuccessful = false;
        await this.fetchApplication();
    }
}

// export default toNative(MixinApplicationSection);

export default MixinApplicationSection;
