//
//  ApplicationSubmitSuccess.spec.ts
//  CompactConnect
//
//  Created by InspiringApps on 12/10/2026.
//

import chaiMatchPattern from 'chai-match-pattern';
import { use, expect } from 'chai';
import sinon from 'sinon';
import { mountFull, mountShallow } from '@tests/helpers/setup';
import ApplicationSubmitSuccess from '@pages/Applications/ApplicationSubmitSuccess/ApplicationSubmitSuccess.vue';
import { CompactSerializer, CompactType } from '@models/Compact/Compact.model';
import store from '@store/index';
import { nextTick } from 'vue';

use(chaiMatchPattern);

describe('ApplicationSubmitSuccess page', async () => {
    beforeEach(async () => {
        await store.dispatch('user/setCurrentCompact', CompactSerializer.fromServer({ type: CompactType.PSYPACT }));
    });
    it('should mount the page component', async () => {
        const wrapper = await mountShallow(ApplicationSubmitSuccess);

        expect(wrapper.exists()).to.equal(true);
        expect(wrapper.findComponent(ApplicationSubmitSuccess).exists()).to.equal(true);
    });
    it('should display the submission confirmation and next steps', async () => {
        const wrapper = await mountFull(ApplicationSubmitSuccess);

        expect(wrapper.find('.submit-success-title').text()).to.equal('Application submitted');
        expect(wrapper.find('.next-steps-title').text()).to.equal('What happens next');
        expect(wrapper.findAll('.next-step-text').map((step) => step.text())).to.matchPattern([
            'Your application will be reviewed by our staff',
            'You\'ll be emailed if anything needs clarification',
            'Check your status anytime from your dashboard',
        ]);
        expect(wrapper.find('.dashboard-button input').attributes('value')).to.equal('Back to dashboard');
    });
    it('should display the updated title for resubmissions', async () => {
        const wrapper = await mountFull(ApplicationSubmitSuccess);
        const component = wrapper.vm;

        await component.$router.push({
            name: 'ApplicationSubmitSuccess',
            params: { compact: CompactType.PSYPACT, applicationId: '4' },
            query: { updated: 'true' },
        });
        await nextTick();

        expect(component.isUpdated).to.equal(true);
        expect(wrapper.find('.submit-success-title').text()).to.equal('Application updated');
    });
    it('should refresh applications and route to the dashboard', async () => {
        const wrapper = await mountShallow(ApplicationSubmitSuccess);
        const component = wrapper.vm;
        const dispatchStub = sinon.stub(component.$store, 'dispatch');
        const pushStub = sinon.stub(component.$router, 'push');

        component.goToDashboard();
        dispatchStub.restore();
        pushStub.restore();

        expect(dispatchStub.calledOnceWith('user/getApplicationsRequestLicensee')).to.equal(true);
        expect(pushStub.firstCall.args[0]).to.matchPattern({
            name: 'LicenseeDashboard',
            params: { compact: CompactType.PSYPACT },
        });
    });
});
