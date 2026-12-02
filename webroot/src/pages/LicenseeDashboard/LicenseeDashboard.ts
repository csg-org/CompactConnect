//
//  LicenseeDashboard.ts
//  CompactConnect
//
//  Created by InspiringApps on 9/23/2024.
//

import { Component, Vue } from 'vue-facing-decorator';
import { reactive } from 'vue';
import { FormInput } from '@/models/FormInput/FormInput.model';
import HomeStateBlock from '@/components/HomeStateBlock/HomeStateBlock.vue';
import LicenseCard from '@/components/LicenseCard/LicenseCard.vue';
import AuthorizationCard from '@components/AuthorizationCard/AuthorizationCard.vue';
import ApplicationStatusCard from '@components/ApplicationStatusCard/ApplicationStatusCard.vue';
import PrivilegeCard from '@/components/PrivilegeCard/PrivilegeCard.vue';
import PrivilegeStateMap from '@components/PrivilegeStateMap/PrivilegeStateMap.vue';
import InputToggle from '@components/Forms/InputToggle/InputToggle.vue';
import PracticeStates from '@/components/Licensee/PracticeStates/PracticeStates.vue';
import InputButton from '@components/Forms/InputButton/InputButton.vue';
import InputSubmit from '@components/Forms/InputSubmit/InputSubmit.vue';
import CollapseCaretButton from '@components/CollapseCaretButton/CollapseCaretButton.vue';
import ExpirationExplanationIcon from '@components/Icons/ExpirationExplanationIcon/ExpirationExplanationIcon.vue';
import Modal from '@components/Modal/Modal.vue';
import { Compact } from '@models/Compact/Compact.model';
import { License, LicenseStatus } from '@models/License/License.model';
import { Licensee } from '@models/Licensee/Licensee.model';
import { State } from '@models/State/State.model';
import { LicenseeUser } from '@/models/LicenseeUser/LicenseeUser.model';
import { Authorization } from '@models/Authorization/Authorization.model';
import { Application, ApplicationType } from '@models/Application/Application.model';
import InfoCircle from '@/components/Icons/InfoCircle/InfoCircle.vue';

export interface AuthorizationSlot {
    type: ApplicationType;
    authorization: Authorization | null;
}

@Component({
    name: 'LicenseeDashboard',
    components: {
        HomeStateBlock,
        LicenseCard,
        AuthorizationCard,
        ApplicationStatusCard,
        PrivilegeCard,
        PrivilegeStateMap,
        InputToggle,
        PracticeStates,
        InputButton,
        InputSubmit,
        CollapseCaretButton,
        Modal,
        InfoCircle,
        ExpirationExplanationIcon
    }
})
export default class LicenseeDashboard extends Vue {
    //
    // Data
    //
    isPrivsCollapsed = false;
    privilegeViewInput: FormInput = new FormInput();
    isPastPrivsCollapsed = false;
    isPurchaseUnavailableModalDisplayed = false;
    formData: any = {};

    //
    // Lifecycle
    //
    created() {
        this.initPrivilegeViewInput();
        this.initFormInputs();
    }

    //
    // Computed
    //
    get userStore(): any {
        return this.$store.state.user;
    }

    get currentCompact(): Compact | null {
        return this.userStore?.currentCompact || null;
    }

    get currentCompactType(): string | null {
        return this.currentCompact?.type || null;
    }

    get user(): LicenseeUser | null {
        return this.userStore.model;
    }

    get userFullName(): string {
        let name = '';

        if (this.user) {
            name = this.user.getFullName();
        }

        return name;
    }

    get licensee(): Licensee {
        return this.user?.licensee || new Licensee();
    }

    get homeJurisdiction(): State | null {
        return this.licensee?.homeJurisdiction || null;
    }

    get isEncumbered(): boolean {
        return this.licensee?.isEncumbered() || false;
    }

    get isPurchaseBlockedByEncumbranceWaitPeriod(): boolean {
        return this.licensee?.isPurchaseBlockedByEncumbranceWaitPeriod(this.currentCompactType) || false;
    }

    get isGenerateProofEnabled(): boolean {
        return this.licenseePrivileges.filter((privilege: License) =>
            privilege.status === LicenseStatus.ACTIVE).length > 0;
    }

    get isPrivilegePurchaseEnabled(): boolean {
        return this.licensee?.canPurchasePrivileges(this.currentCompactType) || false;
    }

    get isMilitaryStatusInitializing(): boolean {
        return this.licensee?.isMilitaryStatusInitializing() || false;
    }

    get licenseeLicenses(): Array<License> {
        return this.licensee.licenses || [];
    }

    get hasEligibleLicenses(): boolean {
        return Boolean(this.licensee?.purchaseEligibleLicenses().length);
    }

    get licenseePrivileges(): Array<License> {
        return this.licensee.privileges || [];
    }

    get licenseeAuthorizations(): Array<Authorization> {
        return this.licensee.authorizations || [];
    }

    get authorizationSlots(): Array<AuthorizationSlot> {
        const authorizationTypes = [ApplicationType.APIT, ApplicationType.TAP];

        return authorizationTypes.map((type) => {
            const typeAuthorizations = this.licenseeAuthorizations
                .filter((authorization: Authorization) => authorization.type === type)
                .sort((authorization1: Authorization, authorization2: Authorization) =>
                    (authorization2.expireDate || '').localeCompare(authorization1.expireDate || ''));

            return {
                type,
                authorization: typeAuthorizations[0] || null,
            };
        });
    }

    get licenseeApplications(): Array<Application> {
        return this.licensee.applications || [];
    }

    get licenseePrivilegesTitle(): string {
        const usesPracticeTitle = this.$isAppModePsyPact || this.$isAppModeSocialWork;
        let title = this.$t('licensing.privileges');

        if (usesPracticeTitle) {
            title = this.$t('licensing.providerPracticeStatesSelf');
        }

        return title;
    }

    get isPrivilegeListView(): boolean {
        return this.privilegeViewInput.value === 'list';
    }

    //
    // Methods
    //
    startPrivPurchaseFlow() {
        this.$router.push({
            name: 'PrivilegePurchaseInformationConfirmation',
            params: { compact: this.currentCompactType }
        });
    }

    viewLicenseeProof() {
        this.$router.push({
            name: 'LicenseeVerification',
            params: { compact: this.currentCompactType }
        });
    }

    isLicenseActive(license: License): boolean {
        return license && license.status === LicenseStatus.ACTIVE;
    }

    togglePrivsCollapsed() {
        this.isPrivsCollapsed = !this.isPrivsCollapsed;
    }

    initPrivilegeViewInput(): void {
        const value = (this.$isAppModePsyPact) ? 'list' : 'map';

        this.privilegeViewInput = new FormInput({
            id: 'privilege-view',
            name: 'privilegeView',
            label: this.$t('licensing.privilegeViewLabel'),
            shouldHideLabel: true,
            shouldHideMargin: true,
            value,
            valueOptions: [
                { value: 'map', name: this.$t('licensing.privilegeViewMap') },
                { value: 'list', name: this.$t('licensing.privilegeViewList') },
            ],
        });
    }

    togglePastPrivsCollapsed() {
        this.isPastPrivsCollapsed = !this.isPastPrivsCollapsed;
    }

    async openPurchaseUnavailableModal(): Promise<void> {
        this.isPurchaseUnavailableModalDisplayed = true;
    }

    closePurchaseUnavailableModal(): void {
        this.isPurchaseUnavailableModalDisplayed = false;
    }

    initFormInputs(): void {
        this.formData = reactive({
            close: new FormInput({
                isSubmitInput: true,
                id: 'submit-close-purchase-unavailable',
            }),
        });
    }

    focusTrapPurchaseUnavailable(event: KeyboardEvent): void {
        const closeButton = document.getElementById('submit-close-purchase-unavailable');
        const militaryLink = document.getElementById('military-status-link');
        // Array of focusable elements in order
        const focusables = [militaryLink, closeButton]
            .filter((element) => element !== null) as HTMLElement[];
        const currentIndex = focusables.indexOf(document.activeElement as HTMLElement);
        let nextIndex;

        if (focusables.length > 0) {
            if (event.shiftKey) {
                nextIndex = (currentIndex <= 0) ? focusables.length - 1 : currentIndex - 1;
            } else {
                nextIndex = (currentIndex === focusables.length - 1) ? 0 : currentIndex + 1;
            }

            focusables[nextIndex]?.focus();
            event.preventDefault();
        }
    }
}
