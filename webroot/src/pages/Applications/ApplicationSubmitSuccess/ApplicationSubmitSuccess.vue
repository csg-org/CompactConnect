<!--
    ApplicationSubmitSuccess.vue
    CompactConnect

    Created by InspiringApps on 12/10/2026.
-->

<template>
    <div class="application-submit-success-container">
        <section class="submit-success-card" aria-labelledby="submit-success-title">
            <span class="success-icon-container" aria-hidden="true">
                <CheckCircleIcon class="success-icon" />
            </span>
            <h1 id="submit-success-title" class="submit-success-title">{{ successTitle }}</h1>
            <h2 class="next-steps-title">{{ $t('application.whatHappensNext') }}</h2>
            <ul class="next-steps-list">
                <li class="next-step review">
                    <ClipboardCheckIcon class="next-step-icon" />
                    <span class="next-step-text">{{ $t('application.nextStepReview') }}</span>
                </li>
                <li class="next-step email">
                    <EnvelopeIcon class="next-step-icon" />
                    <span class="next-step-text">{{ $t('application.nextStepEmail') }}</span>
                </li>
                <li class="next-step status">
                    <ClockIcon class="next-step-icon" />
                    <span class="next-step-text">{{ $t('application.nextStepStatus') }}</span>
                </li>
            </ul>
            <InputButton
                :label="$t('auth.backToDashboard')"
                :shouldHideMargin="true"
                class="dashboard-button"
                @click="goToDashboard"
            />
        </section>
    </div>
</template>

<script lang="ts" src="./ApplicationSubmitSuccess.ts"></script>
<style scoped lang="less" src="./ApplicationSubmitSuccess.less"></style>
