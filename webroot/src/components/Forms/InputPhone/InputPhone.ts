//
//  InputPhone.ts
//  InspiringApps modules
//
//  Created by InspiringApps on 6/19/2020.
//

import {
    Component,
    mixins,
    Watch,
    toNative
} from 'vue-facing-decorator';
import { reactive } from 'vue';
import MixinInput from '@components/Forms/_mixins/input.mixin';
import InputSelect from '@components/Forms/InputSelect/InputSelect.vue';
import { FormInput } from '@models/FormInput/FormInput.model';
import { countries as countryData } from 'country-codes-flags-phone-codes';
import { AsYouType, parsePhoneNumber, CountryCode } from 'libphonenumber-js';

@Component({
    name: 'InputPhone',
    components: {
        InputSelect,
    },
})
class InputPhone extends mixins(MixinInput) {
    //
    // Data
    //
    formData: any = {};
    localValue = '';

    //
    // Lifecycle
    //
    created() {
        this.initFormInputs();
        this.syncFromValue(this.formInput.value);
    }

    //
    // Computed
    //
    get countryCodes(): Array<{ value: string, name: string }> {
        const allowedCountryCodes = ['US'];
        const allowedCountries = countryData.filter((country) => allowedCountryCodes.includes(country.code));
        const sortedCountries = allowedCountries.sort((a, b) =>
            allowedCountryCodes.indexOf(a.code) - allowedCountryCodes.indexOf(b.code));
        const countries = sortedCountries.map((country) => ({
            value: country.code,
            name: `${country.flag} ${country.dialCode}`,
        }));

        return countries;
    }

    get selectedCountry(): CountryCode {
        return this.formData.country?.value || 'US';
    }

    get phoneRaw(): string {
        const { selectedCountry } = this;
        let raw = '';

        try {
            const parsed = parsePhoneNumber(this.localValue, selectedCountry);

            raw = parsed.number;
        } catch (e) {
            // Continue
        }

        return raw;
    }

    get isPhoneValid(): boolean {
        const { selectedCountry } = this;
        let isValid = false;

        try {
            const parsed = parsePhoneNumber(this.localValue, selectedCountry);

            isValid = parsed.isValid();
        } catch (e) {
            // Continue
        }

        return isValid;
    }

    //
    // Watchers
    //
    @Watch('formInput.value')
    onFormInputValueChange(value: string): void {
        if ((value || '') !== this.phoneRaw) {
            this.syncFromValue(value);
        }
    }

    //
    // Methods
    //
    initFormInputs(): void {
        const countryId = `${this.formInput.id || 'phone'}-country`;

        this.formData = reactive({
            country: new FormInput({
                id: countryId,
                name: countryId,
                label: 'country',
                shouldHideLabel: true,
                value: this.countryCodes[0]?.value || '',
                valueOptions: this.countryCodes,
            }),
        });
    }

    syncFromValue(value = ''): void {
        let displayValue = value || '';

        try {
            const parsed = parsePhoneNumber(displayValue, this.selectedCountry);
            const isAllowedCountry = this.countryCodes.some((country) => country.value === parsed.country);

            if (isAllowedCountry) {
                this.formData.country.value = parsed.country;
                displayValue = parsed.formatNational();
            }
        } catch (e) {
            // Continue
        }

        this.localValue = displayValue;
    }

    emitValue(): void {
        const trimmedLocalValue = (this.localValue || '').trim();

        // Empty field → empty model; unparseable text stays non-empty so submit validation fails
        if (!trimmedLocalValue) {
            this.formInput.value = '';
        } else if (this.phoneRaw) {
            this.formInput.value = this.phoneRaw;
        } else {
            this.formInput.value = trimmedLocalValue;
        }

        this.validate();
    }

    validate(): void {
        const { isPhoneValid, formInput, isRequired } = this;
        const isEmptyOptional = !this.localValue && !isRequired;

        if (!isPhoneValid && formInput.isTouched && !isEmptyOptional) {
            formInput.errorMessage = this.$t('inputErrors.phone');
            formInput.isValid = false;
        } else {
            formInput.errorMessage = ``;
            formInput.isValid = true;
        }
    }

    input(): void {
        this.emitValue();
    }

    blur(formInput: FormInput): void {
        formInput.isTouched = true;

        if (this.phoneRaw) {
            this.syncFromValue(this.phoneRaw);
        } else if (this.localValue) {
            const formattedValue = new AsYouType(this.selectedCountry).input(this.localValue);

            // Preserve unparseable input when AsYouType yields nothing
            if (formattedValue) {
                this.localValue = formattedValue;
            }
        }

        this.emitValue();
    }

    inputCountry(): void {
        this.emitValue();
    }

    blurCountry(): void {
        this.validate();
    }
}

export default toNative(InputPhone);

// export { InputPhone };
