//
//  InputToggle.spec.ts
//  CompactConnect
//
//  Created by InspiringApps on 11/25/2026.
//

import { expect } from 'chai';
import sinon from 'sinon';
import { mountShallow } from '@tests/helpers/setup';
import InputToggle from '@components/Forms/InputToggle/InputToggle.vue';
import { FormInput } from '@models/FormInput/FormInput.model';

const formInput = (value = 'map'): FormInput => new FormInput({
    label: 'View',
    value,
    valueOptions: [
        { value: 'map', name: 'Map view' },
        { value: 'list', name: 'List view' },
    ],
});

describe('InputToggle component', async () => {
    it('should mount the component', async () => {
        const wrapper = await mountShallow(InputToggle, {
            props: {
                formInput: new FormInput(),
            },
        });

        expect(wrapper.exists()).to.equal(true);
        expect(wrapper.findComponent(InputToggle).exists()).to.equal(true);
    });
    it('should mark the current option and emit the other option', async () => {
        const input = formInput();
        const wrapper = await mountShallow(InputToggle, {
            props: {
                formInput: input,
            },
        });
        const options = wrapper.findAll('button');
        const spy = sinon.spy((wrapper.vm as any).$, 'emit');

        expect(options[0].attributes('aria-checked')).to.equal('true');
        expect(options[1].attributes('aria-checked')).to.equal('false');
        await options[1].trigger('click');
        expect(input.value).to.equal('list');
        expect(spy.calledWith('input', input)).to.equal(true);
    });
    it('should move off the focused first option in either direction when nothing is selected', async () => {
        const rightInput = formInput('');
        const leftInput = formInput('');
        const rightWrapper = await mountShallow(InputToggle, {
            props: {
                formInput: rightInput,
            },
        });
        const leftWrapper = await mountShallow(InputToggle, {
            props: {
                formInput: leftInput,
            },
        });

        await rightWrapper.find('[role="radiogroup"]').trigger('keydown', { key: 'ArrowRight' });
        await leftWrapper.find('[role="radiogroup"]').trigger('keydown', { key: 'ArrowLeft' });
        expect(rightInput.value).to.equal('list');
        expect(leftInput.value).to.equal('list');
    });
    it('should cycle to the first/last option when arrowing past either end', async () => {
        const input = formInput();
        const wrapper = await mountShallow(InputToggle, {
            props: {
                formInput: input,
            },
        });
        const group = wrapper.find('[role="radiogroup"]');

        await group.trigger('keydown', { key: 'ArrowLeft' });
        expect(input.value).to.equal('list');
        await group.trigger('keydown', { key: 'ArrowRight' });
        expect(input.value).to.equal('map');
    });
});
