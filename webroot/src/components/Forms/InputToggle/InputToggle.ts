//
//  InputToggle.ts
//  CompactConnect
//
//  Created by InspiringApps on 11/25/2026.
//

import {
    Component,
    mixins,
    toNative
} from 'vue-facing-decorator';
import MixinInput from '@components/Forms/_mixins/input.mixin';
import InputLabel from '@components/Forms/InputLabel/InputLabel.vue';
import { InterfaceFormInput } from '@models/FormInput/FormInput.model';

type ValueOption = NonNullable<InterfaceFormInput['valueOptions']>[number];

@Component({
    name: 'InputToggle',
    components: {
        InputLabel,
    },
})
class InputToggle extends mixins(MixinInput) {
    //
    // Computed
    //
    get toggleOptions(): Array<ValueOption> {
        const options = (this.formInput.valueOptions || []) as Array<ValueOption>;

        return options;
    }

    //
    // Methods
    //
    isSelected(value: string): boolean {
        const isOptionSelected = this.formInput.value === value;

        return isOptionSelected;
    }

    tabIndex(value: string, index: number): number {
        const { toggleOptions } = this;
        const selectedIndex = toggleOptions.findIndex((option) => option.value === this.formInput.value);
        const tabStopIndex = (selectedIndex === -1) ? 0 : selectedIndex;
        let tabindex = -1;

        if (index === tabStopIndex) {
            tabindex = 0;
        }

        return tabindex;
    }

    selectOption(value: string): void {
        if (!this.formInput.isDisabled) {
            this.formInput.value = value;
            this.input(this.formInput);
        }
    }

    onKeydown(event: KeyboardEvent): void {
        const values = this.toggleOptions.map((option) => option.value);
        const selectedIndex = values.indexOf(this.formInput.value);
        const currentIndex = (selectedIndex === -1) ? 0 : selectedIndex;
        let nextValue = '';

        if (values.length && (event.key === 'ArrowRight' || event.key === 'ArrowDown')) {
            nextValue = values[(currentIndex + 1) % values.length];
        } else if (values.length && (event.key === 'ArrowLeft' || event.key === 'ArrowUp')) {
            nextValue = values[(currentIndex - 1 + values.length) % values.length];
        }

        if (nextValue) {
            event.preventDefault();
            this.selectOption(nextValue);
            this.$nextTick(() => {
                const selected = this.$el.querySelector('.toggle-option.selected') as HTMLElement | null;

                if (selected) {
                    selected.focus();
                }
            });
        }
    }
}

export default toNative(InputToggle);
