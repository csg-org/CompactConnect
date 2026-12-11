//
//  PrivilegePurchaseAcceptUI.spec.ts
//  CompactConnect
//
//  Created by InspiringApps on 5/29/2025.
//

import { expect } from 'chai';
import { mountShallow } from '@tests/helpers/setup';
import PrivilegePurchaseAcceptUI from '@components/PrivilegePurchaseAcceptUI/PrivilegePurchaseAcceptUI.vue';

describe('PrivilegePurchaseAcceptUI component', async () => {
    it('should mount the component', async () => {
        const wrapper = await mountShallow(PrivilegePurchaseAcceptUI);

        expect(wrapper.exists()).to.equal(true);
        expect(wrapper.findComponent(PrivilegePurchaseAcceptUI).exists()).to.equal(true);
    });
    it('should load the payment SDK script within the component', async () => {
        const wrapper = await mountShallow(PrivilegePurchaseAcceptUI, {
            props: {
                paymentSdkConfig: { isSandboxMode: true },
            },
        });
        const script = wrapper.element.querySelector('script');

        expect(script?.getAttribute('src')).to.equal('https://jstest.authorize.net/v3/AcceptUI.js');
    });
    it('should remove the payment SDK script when unloaded', async () => {
        const wrapper = await mountShallow(PrivilegePurchaseAcceptUI, {
            props: {
                paymentSdkConfig: { isSandboxMode: false },
            },
        });
        const component = wrapper.vm;

        expect(wrapper.element.querySelector('script')?.getAttribute('src'))
            .to.equal('https://js.authorize.net/v3/AcceptUI.js');

        component.unloadPaymentDetailsUi();

        expect(wrapper.element.querySelector('script')).to.equal(null);
    });
});
