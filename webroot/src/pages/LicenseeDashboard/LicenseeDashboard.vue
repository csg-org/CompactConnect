<!--
    LicenseeDashboard.vue
    CompactConnect

    Created by InspiringApps on 9/23/2024.
-->

<template>
    <div class="licensee-dashboard-container">
        <div class="top-block">
            <div class="welcome-user">{{ $t('common.welcome') }}, {{ userFullName }}</div>
            <div class="button-block">
                <div v-if="$isAppGroupModePrivilegePurchase" class="btn-container">
                    <InputButton
                        :label="$t('licensing.generateVerification')"
                        :aria-label="$t('licensing.generateVerification')"
                        :isTransparent="true"
                        class="btn view-military-btn"
                        :isEnabled="isGenerateProofEnabled"
                        @click="viewLicenseeProof"
                    />
                    <div class="btn-subtext">{{ $t('licensing.generateVerificationSubtext') }}</div>
                </div>
                <div v-if="$isAppGroupModePrivilegePurchase" class="btn-container">
                    <InputButton
                        :label="`+ ${this.$t('licensing.obtainPrivileges')}`"
                        :aria-label="$t('licensing.obtainPrivileges')"
                        class="btn obtain-priv-btn"
                        :isEnabled="isPrivilegePurchaseEnabled"
                        @click="startPrivPurchaseFlow"
                    />
                    <div v-if="!isPrivilegePurchaseEnabled" class="btn-subtext why-unavailable-container">
                        {{ $t('licensing.whyUnavailable') }}
                        <span
                            class="icon-info-circle-container"
                            role="button"
                            tabindex="0"
                            :aria-label="$t('licensing.whyUnavailableInfoButton')"
                            @click="openPurchaseUnavailableModal"
                            @keyup.enter="openPurchaseUnavailableModal"
                        >
                          <InfoCircle />
                        </span>
                    </div>
                </div>
            </div>
        </div>
        <div class="license-section">
            <HomeStateBlock
                v-if="homeJurisdiction"
                :state="homeJurisdiction"
                class="no-touch-item"
            />
            <div
                v-for="(license, index) in licenseeLicenses"
                :key="'license'+index"
                class="no-touch-item license-chunk"
            >
                <LicenseCard
                    :license="license"
                    :licensee="licensee"
                    :homeState="homeJurisdiction"
                    :shouldIncludeLogo="true"
                />
            </div>
        </div>
        <div v-if="$isAppModePsyPact" class="authorization-section">
            <div
                v-for="authorizationSlot in authorizationSlots"
                :key="authorizationSlot.type"
                class="no-touch-item authorization-chunk"
            >
                <AuthorizationCard
                    :authorizationType="authorizationSlot.type"
                    :authorization="authorizationSlot.authorization"
                />
            </div>
        </div>
        <div v-if="$isAppModePsyPact && licenseeApplications.length" class="application-section">
            <ApplicationStatusCard
                v-for="application in licenseeApplications"
                :key="application.id"
                :application="application"
                class="application-chunk"
            />
        </div>
        <div class="privilege-section">
            <div class="privilege-section-title-row">
                <div class="title-info">
                    <div class="privilege-logo-container">
                        <img
                            class="home-state-img"
                            src="@assets/icons/ico-privilege.svg"
                            :alt="$t('licensing.privilegeIcon')"
                        />
                    </div>
                    <div class="title-text">{{ licenseePrivilegesTitle }}</div>
                    <ExpirationExplanationIcon v-if="!$isAppModePsyPact && !$isAppModeSocialWork" />
                </div>
                <CollapseCaretButton @toggleCollapse="togglePrivsCollapsed" />
            </div>
            <div v-if="!isPrivsCollapsed" class="privilege-view-toggle">
                <InputToggle :formInput="privilegeViewInput" />
            </div>
            <PrivilegeStateMap
                v-if="!isPrivsCollapsed && !isPrivilegeListView"
                :privileges="licenseePrivileges"
                :licenses="($isAppModePsyPact || $isAppModeSocialWork) ? licenseeLicenses : []"
                :homeJurisdiction="(homeJurisdiction && homeJurisdiction.abbrev) || ''"
            />
            <div v-if="!isPrivsCollapsed && isPrivilegeListView" class="privilege-list-container">
                <PracticeStates
                    :licensee="licensee"
                    :isPrivilegesOnly="!$isAppModePsyPact && !$isAppModeSocialWork"
                />
            </div>
            <div v-if="!isPrivsCollapsed && !isPrivilegeListView" class="privilege-card-list-container">
                <PrivilegeCard
                    v-for="(privilege, index) in licenseePrivileges"
                    :key="index"
                    :privilege="privilege"
                    :licensee="licensee"
                    class="no-touch-item"
                />
            </div>
        </div>
        <div v-if="$isAppModePsyPact" class="help-section">
            <div class="help-title">{{ $t('application.needHelp') }}</div>
            <div class="help-description">
                {{ $t('application.helpInstructions') }}
                <a
                    href="mailto:info@psypact.gov"
                    class="email-link"
                    target="_blank"
                    rel="noopener noreferrer"
                >
                    info@psypact.gov
                </a>.
            </div>
        </div>
        <TransitionGroup>
            <Modal
                v-if="isPurchaseUnavailableModalDisplayed"
                modalId="purchase-unavailable-modal"
                class="purchase-unavailable-modal"
                title=" "
                :showActions="true"
                @close-modal="closePurchaseUnavailableModal"
                @keydown.tab="focusTrapPurchaseUnavailable($event)"
                @keyup.esc="closePurchaseUnavailableModal"
            >
                <template v-slot:content>
                    <div class="modal-content-text">
                        <p id="purchase-unavailable-modal-title" class="purchase-unavailable-message">
                            {{ $t('licensing.purchaseUnavailableMessage') }}
                        </p>
                        <ol class="purchase-unavailable-list good-wrap">
                            <li v-if="!hasEligibleLicenses">
                                {{ $t('licensing.purchaseUnavailableNoEligibleLicenses') }}
                            </li>
                            <li v-if="isEncumbered">{{ $t('licensing.purchaseUnavailableEncumbrance') }}</li>
                            <li v-if="isMilitaryStatusInitializing">
                                {{ $t('licensing.purchaseUnavailablePendingMilitaryStatus') }}
                                <router-link
                                    id="military-status-link"
                                    :to="{ name: 'MilitaryStatus', params: { compact: currentCompactType } }"
                                    :aria-label="$t('licensing.militaryStatusLinkAriaLabel')"
                                >
                                    {{ $t('common.here') }}
                                </router-link>.
                            </li>
                            <li v-if="isPurchaseBlockedByEncumbranceWaitPeriod">
                                {{ $t('licensing.purchaseUnavailableEncumbranceLiftedWithinWaitPeriod') }}
                            </li>
                        </ol>
                    </div>
                </template>
                <template v-slot:actions>
                    <div class="action-button-row initial-action-buttons">
                        <InputSubmit
                            class="submit-btn"
                            :formInput="formData.close"
                            :label="$t('common.close')"
                            @click="closePurchaseUnavailableModal"
                        />
                    </div>
                </template>
            </Modal>
        </TransitionGroup>
    </div>
</template>

<script lang="ts" src="./LicenseeDashboard.ts"></script>
<style scoped lang="less" src="./LicenseeDashboard.less"></style>
