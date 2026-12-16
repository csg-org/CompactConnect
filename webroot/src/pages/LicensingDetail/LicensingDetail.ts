//
//  LicensingDetail.ts
//  CompactConnect
//
//  Created by InspiringApps on 7/1/2024.
//

import { Component, Vue } from 'vue-facing-decorator';
import { Permission } from '@/app.config';
import LoadingSpinner from '@components/LoadingSpinner/LoadingSpinner.vue';
import LicenseCard from '@/components/LicenseCard/LicenseCard.vue';
import PrivilegeCard from '@/components/PrivilegeCard/PrivilegeCard.vue';
import PrivilegeStateMap from '@components/PrivilegeStateMap/PrivilegeStateMap.vue';
import InputToggle from '@components/Forms/InputToggle/InputToggle.vue';
import PracticeStates from '@/components/Licensee/PracticeStates/PracticeStates.vue';
import MilitaryAffiliationInfoBlock from '@components/MilitaryAffiliationInfoBlock/MilitaryAffiliationInfoBlock.vue';
import CollapseCaretButton from '@components/CollapseCaretButton/CollapseCaretButton.vue';
import AlertTriangleIcon from '@components/Icons/AlertTriangle/AlertTriangle.vue';
import AlertCircleIcon from '@components/Icons/AlertCircle/AlertCircle.vue';
import LicenseIcon from '@components/Icons/LicenseIcon/LicenseIcon.vue';
import ExpirationExplanationIcon from '@components/Icons/ExpirationExplanationIcon/ExpirationExplanationIcon.vue';
import { FormInput } from '@models/FormInput/FormInput.model';
import { CompactType } from '@models/Compact/Compact.model';
import { StaffUser } from '@models/StaffUser/StaffUser.model';
import { Licensee } from '@models/Licensee/Licensee.model';
import { License, LicenseStatus } from '@models/License/License.model';
import { State } from '@models/State/State.model';
import { LicenseHistoryItem } from '@models/LicenseHistoryItem/LicenseHistoryItem.model';
import { dataApi } from '@network/data.api';

@Component({
    name: 'LicensingDetail',
    components: {
        LoadingSpinner,
        LicenseCard,
        PrivilegeCard,
        PrivilegeStateMap,
        InputToggle,
        PracticeStates,
        CollapseCaretButton,
        AlertTriangleIcon,
        AlertCircleIcon,
        LicenseIcon,
        MilitaryAffiliationInfoBlock,
        ExpirationExplanationIcon
    }
})
export default class LicensingDetail extends Vue {
    //
    // Data
    //
    isPersonalInfoCollapsed = false;
    isLicensesCollapsed = false;
    isPrivsCollapsed = false;
    privilegeViewInput: FormInput = new FormInput();
    isHistoryCollapsed = false;
    licenseeFullSsnLoading = false;
    licenseeFullSsn = '';
    licenseeFullSsnError = '';

    //
    // Lifecycle
    //
    async created() {
        this.initPrivilegeViewInput();
        await this.fetchLicenseeData();

        if (!this.licensee) {
            this.$router.push({ name: '404' });
        }
    }

    //
    // Computed
    //
    get userStore() {
        return this.$store.state.user;
    }

    get licenseStore(): any {
        return this.$store.state.license;
    }

    get compact(): string {
        const defaultCompactType = this.$store.state.user.currentCompact?.type;

        return this.$route.params.compact as string || defaultCompactType;
    }

    get loggedInUser(): StaffUser {
        return this.userStore.model;
    }

    get hasLoggedInReadSsnAccessForLicensee(): boolean {
        const {
            compact,
            loggedInUser,
            $isAppModeJcc,
            licenseeStates
        } = this;
        let hasLoggedInReadSsnAccess = false;

        if (compact && loggedInUser && $isAppModeJcc) {
            hasLoggedInReadSsnAccess = licenseeStates.some((state) => loggedInUser.hasPermission(
                Permission.READ_SSN,
                this.compact as CompactType,
                state
            ));
        }

        return hasLoggedInReadSsnAccess;
    }

    get isLoading(): boolean {
        return this.licenseStore?.isLoading || false;
    }

    get licenseeId(): string {
        return this.$route.params.licenseeId as string || '';
    }

    get licensee(): Licensee | null {
        const { licenseeId } = this;
        let storeRecord: Licensee | null = null;

        if (licenseeId && this.licenseStore.model) {
            storeRecord = this.$store.getters['license/licenseeById'](licenseeId);
        }

        return storeRecord;
    }

    get licenseeNameDisplay(): string {
        return this.licensee?.nameDisplay() || '';
    }

    get homeState(): State | null {
        return this.licensee?.homeJurisdiction || null;
    }

    get homeStateName(): string {
        return this.homeState?.name() || '';
    }

    get licenseeHomeStateDisplay(): string {
        return this.licensee?.homeJurisdictionDisplay() || '';
    }

    get dob(): string {
        return this.licensee?.dobDisplay() || '';
    }

    get ssn(): string {
        return this.licensee?.ssnDisplay() || '';
    }

    get birthMonthDay(): string {
        return this.licensee?.birthMonthDay || '';
    }

    get addressLine1(): string {
        return this.licensee?.bestLicenseMailingAddress()?.street1 || '';
    }

    get addressLine2(): string {
        return this.licensee?.bestLicenseMailingAddress()?.street2 || '';
    }

    get addressLine3(): string {
        const bestLicenseAddress = this.licensee?.bestLicenseMailingAddress() || {};
        const { city = '', state = null, zip = '' } = bestLicenseAddress;
        const stateAbbrev = state?.abbrev?.toUpperCase();
        const delim = (city && stateAbbrev) ? ', ' : '';

        return `${city}${delim}${stateAbbrev} ${zip}`.trim();
    }

    get registrationEmail(): string {
        return this.licensee?.compactConnectEmail || '';
    }

    get stateEmail(): string {
        return this.licensee?.bestLicense().email || '';
    }

    get phoneNumber(): string {
        return this.licensee?.bestLicensePhoneNumberDisplay() || '';
    }

    get licenseeLicenses(): Array<License> {
        return (this.licensee?.licenses || []).slice().sort(this.sortLicenses);
    }

    get activeLicenses(): Array<License> {
        return this.licenseeLicenses.filter((license) => (license.status === LicenseStatus.ACTIVE));
    }

    get licenseePrivileges(): Array<License> {
        return (this.licensee?.privileges || []).slice().sort(this.sortPrivileges);
    }

    get licenseeStates(): Array<string> {
        const licenseStates = this.activeLicenses
            .map((license) => license.issueState?.abbrev || '')
            .filter((state) => !!state);
        const privilegeStates = this.licenseePrivileges
            .map((privilege) => privilege.issueState?.abbrev || '')
            .filter((state) => !!state);

        return licenseStates.concat(privilegeStates);
    }

    get privilegesTitle(): string {
        const usesPracticeTitle = this.$isAppModePsyPact || this.$isAppModeSocialWork;
        let title = this.$t('licensing.privileges');

        if (usesPracticeTitle) {
            title = this.$t('licensing.providerPracticeStates');
        }

        return title;
    }

    get isPrivilegeListView(): boolean {
        return this.privilegeViewInput.value === 'list';
    }

    get isLicenseeUnderInvestigation(): boolean {
        return this.licensee?.isUnderInvestigation() || false;
    }

    get licenseeInvestigationAlertContent(): string {
        const investigationStates = this.licensee?.underInvestigationStates() || [];
        const statesContent = (investigationStates.length === 1)
            ? investigationStates[0].name()
            : this.$t('licensing.underInvestigationAlertMultipleLocations');
        let alertContent = '';

        if (investigationStates.length) {
            alertContent += `${this.$t('licensing.underInvestigationAlertLocation', { locations: statesContent })}
            ${this.$t('licensing.underInvestigationAlertStatus')}`;
        }

        return alertContent;
    }

    get licenseeHistory(): Array<LicenseHistoryItem> {
        return (this.licensee?.history() || []).slice().sort(this.sortHistory);
    }

    //
    // Methods
    //
    async fetchLicenseeData(): Promise<void> {
        const { licenseeId } = this;

        await this.$store.dispatch('license/getLicenseeRequest', { compact: this.compact, licenseeId });
    }

    isLicenseActive(license: License): boolean {
        return license?.status === LicenseStatus.ACTIVE;
    }

    isLicenseExpired(license: License): boolean {
        return license?.isExpired() || false;
    }

    togglePersonalInfoCollapsed(): void {
        this.isPersonalInfoCollapsed = !this.isPersonalInfoCollapsed;
    }

    toggleLicensesCollapsed(): void {
        this.isLicensesCollapsed = !this.isLicensesCollapsed;
    }

    togglePrivsCollapsed(): void {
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

    toggleHistoryCollapsed(): void {
        this.isHistoryCollapsed = !this.isHistoryCollapsed;
    }

    sortingChange(): boolean {
        // Sorting not API supported
        return false;
    }

    paginationChange(): boolean {
        // Pagination not API supported
        return false;
    }

    sortLicenses(license1: License, license2: License): number {
        let sort = this.sortByIssueState(license1, license2);

        if (sort === 0) {
            sort = this.sortByLicenseType(license1, license2);
        }

        return sort;
    }

    sortPrivileges(privilege1: License, privilege2: License): number {
        let sort = this.sortByLicenseType(privilege1, privilege2);

        if (sort === 0) {
            sort = this.sortByIssueState(privilege1, privilege2);
        }

        return sort;
    }

    sortByLicenseType(license1: License, license2: License): number {
        const licenseType1 = license1.licenseTypeAbbreviation();
        const licenseType2 = license2.licenseTypeAbbreviation();
        let sort = 0;

        if (licenseType1 < licenseType2) {
            sort = -1;
        } else if (licenseType1 > licenseType2) {
            sort = 1;
        }

        return sort;
    }

    sortByIssueState(license1: License, license2: License): number {
        const state1 = license1.issueState?.name().toLowerCase() || '';
        const state2 = license2.issueState?.name().toLowerCase() || '';
        let sort = 0;

        if (state1 < state2) {
            sort = -1;
        } else if (state1 > state2) {
            sort = 1;
        }

        return sort;
    }

    sortHistory(event1: LicenseHistoryItem, event2: LicenseHistoryItem): number {
        let sort = this.sortByHistoryDate(event1, event2);

        if (sort === 0) {
            sort = this.sortByHistoryLicenseBeforePrivilege(event1, event2);
        }

        if (sort === 0) {
            sort = this.sortByHistoryState(event1, event2);
        }

        return sort;
    }

    sortByHistoryDate(event1: LicenseHistoryItem, event2: LicenseHistoryItem): number {
        const date1 = event1.effectiveDateSortValue();
        const date2 = event2.effectiveDateSortValue();
        let sort = 0;

        if (date1 < date2) {
            sort = -1;
        } else if (date1 > date2) {
            sort = 1;
        }

        return sort;
    }

    sortByHistoryLicenseBeforePrivilege(event1: LicenseHistoryItem, event2: LicenseHistoryItem): number {
        const isLicense1 = event1.type === 'licenseUpdate';
        const isLicense2 = event2.type === 'licenseUpdate';
        let sort = 0;

        if (isLicense1 && !isLicense2) {
            sort = -1;
        } else if (!isLicense1 && isLicense2) {
            sort = 1;
        }

        return sort;
    }

    sortByHistoryState(event1: LicenseHistoryItem, event2: LicenseHistoryItem): number {
        const state1 = event1.state?.name().toLowerCase() || '';
        const state2 = event2.state?.name().toLowerCase() || '';
        let sort = 0;

        if (state1 < state2) {
            sort = -1;
        } else if (state1 > state2) {
            sort = 1;
        }

        return sort;
    }

    async revealFullSsn(): Promise<void> {
        this.licenseeFullSsnLoading = true;
        this.licenseeFullSsn = '';
        this.licenseeFullSsnError = '';

        const { compact, licenseeId } = this;
        let isError = false;
        const ssnFullResponse = await dataApi.getLicenseeSsn(compact, licenseeId).catch((error) => {
            isError = true;
            this.licenseeFullSsnError = error?.response?.data?.message || this.$t('serverErrors.networkError');
        });

        if (!isError && ssnFullResponse?.ssn) {
            this.licenseeFullSsn = ssnFullResponse.ssn;
        }

        this.licenseeFullSsnLoading = false;
    }
}
