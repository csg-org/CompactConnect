<!--
    InputToggle.vue
    CompactConnect

    Created by InspiringApps on 11/25/2026.
-->

<template>
    <div
        class="input-container input-toggle-container"
        :class="{
            'has-error': !!formInput.errorMessage,
            'disabled': formInput.isDisabled,
            'no-margin': formInput.shouldHideMargin,
        }"
    >
        <InputLabel :formInput="formInput" :isRequired="isRequired" />
        <div
            class="toggle-options"
            role="radiogroup"
            tabindex="-1"
            :aria-label="formInput.label"
            @keydown="onKeydown"
        >
            <button
                v-for="(option, index) in toggleOptions"
                :key="option.value"
                type="button"
                class="toggle-option"
                :class="{ selected: isSelected(option.value) }"
                role="radio"
                :aria-checked="isSelected(option.value)"
                :tabindex="tabIndex(option.value, index)"
                :disabled="formInput.isDisabled"
                @click="selectOption(option.value)"
                @blur="blur(formInput)"
            >
                {{ option.name }}
            </button>
        </div>
        <span
            v-if="formInput.errorMessage && !formInput.shouldHideErrorMessage"
            class="form-field-error"
            role="alert"
            aria-live="assertive"
        >
            {{ formInput.errorMessage }}
        </span>
    </div>
</template>

<script lang="ts" src="./InputToggle.ts"></script>
<style scoped lang="less" src="./InputToggle.less"></style>
