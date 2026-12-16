//
//  EnvelopeIcon.spec.ts
//  CompactConnect
//
//  Created by InspiringApps on 12/10/2026.
//

import { expect } from 'chai';
import { mountShallow } from '@tests/helpers/setup';
import EnvelopeIcon from '@components/Icons/EnvelopeIcon/EnvelopeIcon.vue';

describe('EnvelopeIcon component', async () => {
    it('should mount the component', async () => {
        const wrapper = await mountShallow(EnvelopeIcon);

        expect(wrapper.exists()).to.equal(true);
        expect(wrapper.findComponent(EnvelopeIcon).exists()).to.equal(true);
    });
});
