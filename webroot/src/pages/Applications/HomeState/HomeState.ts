//
//  HomeState.ts
//  CompactConnect
//
//  Created by InspiringApps on 11/24/2026.
//

import { Component, mixins, toNative } from 'vue-facing-decorator';
import { reactive, computed } from 'vue';
import MixinApplicationSection, { createMockPdfFile } from '@pages/Applications/_mixins/applicationSection.mixin';
import ApplicationSectionLayout from '@components/ApplicationSectionLayout/ApplicationSectionLayout.vue';
import ApplicationFileList from '@components/ApplicationFileList/ApplicationFileList.vue';
import InputSelect from '@components/Forms/InputSelect/InputSelect.vue';
import InputDate from '@components/Forms/InputDate/InputDate.vue';
import InputCheckbox from '@components/Forms/InputCheckbox/InputCheckbox.vue';
import InputFile from '@components/Forms/InputFile/InputFile.vue';
import {
    Application,
    ApplicationAttestation,
    ApplicationFile,
    ApplicationHomeState,
    ApplicationSection,
    ApplicationType
} from '@models/Application/Application.model';
import { FormInput } from '@models/FormInput/FormInput.model';
import Joi from 'joi';

export const homeStatePolicyUrl = 'https://psypact.gov/general/custom.asp?page=telepsychology';

interface HomeStateSection {
    type: ApplicationType;
    typeName: string;
    homeState: ApplicationHomeState;
}

@Component({
    name: 'HomeState',
    components: {
        ApplicationSectionLayout,
        ApplicationFileList,
        InputSelect,
        InputDate,
        InputCheckbox,
        InputFile,
    },
})
class HomeState extends mixins(MixinApplicationSection) {
    //
    // Data
    //
    sectionKey = ApplicationSection.HOME_STATE;
    existingDocuments: Record<string, Array<ApplicationFile>> = {};
    removedDocumentIds: Array<string> = [];
    homeStatePolicyUrl = homeStatePolicyUrl;

    //
    // Computed
    //
    // One entry per selected application type. If the server omitted applicationTypes (common right after create),
    // fall back to blank entries so the state / military UI still renders.
    get homeStateApplicationTypes(): Array<ApplicationHomeState> {
        const types: Array<ApplicationType> = this.applicationData.types || [];
        const storedHomeStates: Array<ApplicationHomeState> = this.sectionData.applicationTypes || [];

        return types.map((type) => {
            const stored = storedHomeStates.find((homeState) => homeState.applicationType === type);

            return stored || {
                applicationType: type,
                state: null,
                startDate: null,
                isActiveMilitary: false,
                militaryDocuments: [],
            };
        });
    }

    get homeStateSections(): Array<HomeStateSection> {
        const typeTranslations = this.$tm('application.applicationTypes') || [];

        return this.homeStateApplicationTypes.map((homeState) => {
            const type = homeState.applicationType as ApplicationType;

            return {
                type,
                typeName: typeTranslations.find((translate) => translate.key === type)?.abbrev || type,
                homeState,
            };
        });
    }

    get attestations(): Array<ApplicationAttestation> {
        return this.sectionData.attestations || [];
    }

    get attestationInputs(): Array<FormInput> {
        return this.attestations
            .map((attestation) => this.formData[this.getAttestationKey(attestation)])
            .filter((formInput) => Boolean(formInput));
    }

    //
    // Methods
    //
    formInputFor(type: string, field: string): FormInput {
        return this.formData[`${type}${field}`];
    }

    isActiveMilitary(type: string): boolean {
        return (this.formInputFor(type, 'IsActiveMilitary')?.value as unknown) === true;
    }

    initFormInputs(): void {
        const formData: any = {};
        const existingDocuments: Record<string, Array<ApplicationFile>> = {};

        this.homeStateSections.forEach(({ type, typeName, homeState }) => {
            formData[`${type}State`] = new FormInput({
                id: `${type}-home-state`,
                name: `${type}-home-state`,
                label: computed(() => this.$t('application.homeStateLabel', { type: typeName })),
                value: homeState.state || '',
                valueOptions: this.stateOptions,
                validation: Joi.string().required().messages(this.joiMessages.string),
            });
            formData[`${type}StartDate`] = new FormInput({
                id: `${type}-start-date`,
                name: `${type}-start-date`,
                label: computed(() => this.$t('application.startDateLabel')),
                placeholder: 'MM/DD/YYYY',
                value: homeState.startDate || '',
                validation: this.dateValidation(),
            });
            formData[`${type}IsActiveMilitary`] = new FormInput({
                id: `${type}-is-active-military`,
                name: `${type}-is-active-military`,
                label: computed(() => this.$t('application.isActiveMilitaryLabel')),
                value: homeState.isActiveMilitary === true,
            });
            formData[`${type}MilitaryDocuments`] = this.createFileInput(
                `${type}-military-documents`,
                this.$t('application.militaryDocumentsTitle')
            );

            existingDocuments[type] = [...(homeState.militaryDocuments || [])];
        });

        this.attestations.forEach((attestation) => {
            formData[this.getAttestationKey(attestation)] = this.createAttestationCheckboxInput(attestation);
        });

        formData.submit = new FormInput({
            isSubmitInput: true,
            id: 'submit-home-state',
        });

        this.formData = reactive(formData);
        this.existingDocuments = existingDocuments;
        this.removedDocumentIds = [];
        this.homeStateSections.forEach(({ type }) => this.updateMilitaryDocumentsValidation(type));
        this.watchFormInputs();
    }

    updateMilitaryDocumentsValidation(type: string): void {
        const isRequired = this.isActiveMilitary(type) && !(this.existingDocuments[type] || []).length;
        const validation = (isRequired) ? Joi.array().min(1) : Joi.array();

        this.updateInputValidation(
            this.formInputFor(type, 'MilitaryDocuments'),
            validation.messages(this.joiMessages.files)
        );
    }

    onActiveMilitaryChange(type: string): void {
        this.updateMilitaryDocumentsValidation(type);
    }

    removeExistingDocument(type: string, file: ApplicationFile): void {
        this.existingDocuments = {
            ...this.existingDocuments,
            [type]: (this.existingDocuments[type] || []).filter((document) => document !== file),
        };

        if (file.documentId && !this.removedDocumentIds.includes(file.documentId)) {
            this.removedDocumentIds = [...this.removedDocumentIds, file.documentId];
        }

        this.updateMilitaryDocumentsValidation(type);
        this.updateFormSubmitSuccess('');
    }

    mockPopulate(): void {
        const mockStates = ['co', 'ne', 'ky'];

        this.homeStateSections.forEach((section, index) => {
            this.formInputFor(section.type, 'State').value = mockStates[index % mockStates.length];
            this.formInputFor(section.type, 'StartDate').value = '2020-01-15';
            this.formInputFor(section.type, 'IsActiveMilitary').value = true as any;
            this.updateMilitaryDocumentsValidation(section.type);
        });
        this.attestationInputs.forEach((formInput) => {
            formInput.value = true as any;
        });
    }

    mockPopulateFiles(): void {
        this.homeStateSections.forEach(({ type }) => {
            this.populateMockFileInput(
                this.formInputFor(type, 'MilitaryDocuments'),
                createMockPdfFile(`mock-${type}-military-orders.pdf`)
            );
        });
    }

    afterClearForm(): void {
        this.homeStateSections.forEach(({ type }) => this.updateMilitaryDocumentsValidation(type));
    }

    prepSectionRequestData(): object {
        const { formValues } = this;
        const shownTypes = this.homeStateSections.map((section) => section.type);
        const storedHomeStates: Array<ApplicationHomeState> = this.sectionData.applicationTypes || [];
        const shownApplicationTypes = this.homeStateSections.map(({ type }) => ({
            applicationType: type,
            state: formValues[`${type}State`],
            startDate: formValues[`${type}StartDate`],
            isActiveMilitary: formValues[`${type}IsActiveMilitary`] === true,
        }));
        // Keep any stored entries for types no longer on the application unchanged
        const preservedApplicationTypes = storedHomeStates
            .filter((homeState) => (
                homeState.applicationType
                && !shownTypes.includes(homeState.applicationType)
            ))
            .map((homeState) => ({
                applicationType: homeState.applicationType,
                state: homeState.state ?? '',
                startDate: homeState.startDate ?? '',
                isActiveMilitary: homeState.isActiveMilitary === true,
            }));

        // PATCH saves applicationTypes & leaves stored file lists untouched; document sync runs after PATCH
        return {
            applicationTypes: [...shownApplicationTypes, ...preservedApplicationTypes],
            attestations: this.prepAttestations(this.attestations),
        };
    }

    async syncSectionDocuments(): Promise<Application | null> {
        const targetApplicationId = this.saveApplicationId || this.applicationId;
        const targetFormData = this.formData;
        const { formValues } = this;
        const uncheckedMilitaryDocs: Array<{ type: string, documentId: string }> = [];

        this.homeStateSections.forEach(({ type }) => {
            if (formValues[`${type}IsActiveMilitary`] !== true) {
                (this.existingDocuments[type] || []).forEach((document) => {
                    if (document.documentId) {
                        uncheckedMilitaryDocs.push({ type, documentId: document.documentId });
                    }
                });
            }
        });

        const deleteIds = Array.from(new Set([
            ...this.removedDocumentIds,
            ...uncheckedMilitaryDocs.map((entry) => entry.documentId),
        ]));
        const uploads = this.homeStateSections
            .filter(({ type }) => (
                formValues[`${type}IsActiveMilitary`] === true
                && (formValues[`${type}MilitaryDocuments`] || []).length > 0
            ))
            .map(({ type }) => ({
                type,
                files: formValues[`${type}MilitaryDocuments`] as Array<File>,
            }));
        let updatedApplication: Application | null = await deleteIds.reduce<Promise<Application | null>>(
            async (previous, documentId) => {
                await previous;
                const application = await this.deleteDocument(documentId);

                if (this.isCurrentSaveForm(targetApplicationId, targetFormData)) {
                    this.removedDocumentIds = this.removedDocumentIds.filter((id) => id !== documentId);
                    uncheckedMilitaryDocs
                        .filter((entry) => entry.documentId === documentId)
                        .forEach(({ type }) => {
                            this.existingDocuments = {
                                ...this.existingDocuments,
                                [type]: (this.existingDocuments[type] || []).filter(
                                    (document) => document.documentId !== documentId
                                ),
                            };
                        });
                }

                return application;
            },
            Promise.resolve(null)
        );

        if (uploads.length && this.isCurrentSaveForm(targetApplicationId, targetFormData)) {
            const uploadErrors: Array<Error> = [];

            await uploads.reduce<Promise<any>>(
                async (previous, { type, files }) => {
                    await previous;

                    if (!this.isCurrentSaveForm(targetApplicationId, targetFormData)) {
                        return null;
                    }

                    const {
                        uploadedFiles,
                        failedFiles,
                        error,
                    } = await this.uploadFiles(files, {
                        section: ApplicationSection.HOME_STATE,
                        applicationType: type,
                    });

                    if (this.isCurrentSaveForm(targetApplicationId, targetFormData)) {
                        if (uploadedFiles.length) {
                            this.existingDocuments = {
                                ...this.existingDocuments,
                                [type]: [...(this.existingDocuments[type] || []), ...uploadedFiles],
                            };
                        }

                        this.updateMilitaryDocumentsValidation(type);
                        this.setFileInputFiles(this.formInputFor(type, 'MilitaryDocuments'), failedFiles);
                    }

                    if (error) {
                        uploadErrors.push(error);
                    }

                    return null;
                },
                Promise.resolve()
            );

            if (this.isCurrentSaveForm(targetApplicationId, targetFormData)) {
                if (uploadErrors.length) {
                    throw uploadErrors[0];
                }

                updatedApplication = await this.refreshSavedApplication();
            }
        }

        return updatedApplication;
    }
}

export default toNative(HomeState);

// export default HomeState;
