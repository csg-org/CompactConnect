<!--
    PaymentSummary.vue
    CompactConnect

    Created by InspiringApps on 12/10/2026.
-->

<template>
    <div class="payment-summary-container">
        <div class="visually-hidden" role="status" aria-live="polite">
            <span v-if="isFormLoading">{{ $t('application.submittingApplication') }}</span>
        </div>
        <PageLoadingMask v-if="isFormLoading" />
        <form class="payment-summary-form" novalidate @submit.prevent="handleFormSubmit">
            <div class="payment-summary-content">
                <router-link v-if="hasChecklistRoute" class="back-link" :to="checklistRoute">
                    {{ $t('application.backToChecklist') }}
                </router-link>
                <h1 class="payment-summary-title">{{ pageTitle }}</h1>
                <p class="payment-summary-intro">{{ pageIntro }}</p>
                <div v-if="isLoadError" class="payment-summary-load-error" role="alert">
                    <p class="load-error-message">{{ $t('application.checklistLoadError') }}</p>
                    <router-link
                        class="text-link"
                        :to="{ name: 'LicenseeDashboard', params: { compact: compactType } }"
                    >
                        {{ $t('auth.backToDashboard') }}
                    </router-link>
                </div>
                <template v-else-if="application && isReadyToSubmit">
                    <MockPopulate
                        :isEnabled="isMockPopulateEnabled && !isFormLoading"
                        @selected="mockPopulate"
                        class="payment-summary-mock"
                    />
                    <section class="summary-card" aria-labelledby="payment-summary-heading">
                        <h2 id="payment-summary-heading" class="card-title">{{ $t('payment.paymentSummary') }}</h2>
                        <div v-if="isFeeUnavailable" class="fee-unavailable" role="alert">
                            {{ $t('application.applicationFeeUnavailable') }}
                        </div>
                        <template v-else>
                            <ul class="fee-list">
                                <li
                                    v-for="lineItem in feeLineItems"
                                    :key="lineItem.type"
                                    class="fee-row"
                                    :class="lineItem.type"
                                >
                                    <span class="fee-label">{{ lineItem.label }}</span>
                                    <span class="fee-amount">{{ lineItem.amountDisplay }}</span>
                                </li>
                            </ul>
                            <div class="fee-row fee-total">
                                <span class="fee-label">{{ $t('common.total') }}</span>
                                <span class="fee-amount">{{ totalFeeDisplay }}</span>
                            </div>
                        </template>
                    </section>
                    <section class="summary-card attestation-card">
                        <div v-if="isSubmitAttestationUnavailable" class="attestation-unavailable" role="alert">
                            {{ $t('application.submitAttestationUnavailable') }}
                        </div>
                        <div v-else class="submit-attestation">
                            <InputCheckbox :formInput="formData.submitAttestation" class="attestation-checkbox" />
                            <a
                                class="text-link terms-link"
                                :href="applicationTermsUrl"
                                target="_blank"
                                rel="noopener noreferrer"
                            >
                                {{ $t('application.readFullTerms') }}
                                <span class="visually-hidden">{{ $t('common.opensInNewTab') }}</span>
                            </a>
                        </div>
                    </section>
                </template>
                <div v-if="formErrorMessage" id="submit-error" class="form-error-message" role="alert">
                    {{ formErrorMessage }}
                </div>
            </div>
            <div
                v-if="application && isReadyToSubmit"
                id="payment-summary-footer"
                class="payment-summary-footer"
            >
                <div class="payment-summary-footer-content">
                    <InputSubmit
                        v-if="!isPaymentRequired"
                        :formInput="formData.submit"
                        :label="submitLabel"
                        :isEnabled="isSubmitAvailable && !isFormLoading"
                        class="submit-button"
                    />
                    <div v-else class="payment-button-container">
                        <InputSubmit
                            v-if="!isSubmitEnabled"
                            :formInput="formData.submit"
                            :label="submitLabel"
                            :isEnabled="isSubmitAvailable && !isFormLoading"
                            class="payment-overlay-button"
                            @click="handlePaymentButtonClick"
                        />
                        <PrivilegePurchaseAcceptUI
                            v-if="paymentSdkConfig"
                            ref="acceptUiComponent"
                            class="accept-ui"
                            :paymentSdkConfig="paymentSdkConfig"
                            :buttonLabel="submitLabel"
                            :isEnabled="isSubmitEnabled"
                            @success="acceptUiSuccessResponse"
                            @error="acceptUiErrorResponse"
                        />
                    </div>
                </div>
            </div>
        </form>
    </div>
</template>

<script lang="ts" src="./PaymentSummary.ts"></script>
<style scoped lang="less" src="./PaymentSummary.less"></style>
