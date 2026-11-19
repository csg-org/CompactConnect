//
//  PrivilegeStateMap.spec.ts
//  CompactConnect
//
//  Created by InspiringApps on 11/13/2026.
//

import { expect } from 'chai';
import { mountShallow } from '@tests/helpers/setup';
import PrivilegeStateMap from '@components/PrivilegeStateMap/PrivilegeStateMap.vue';
import { License } from '@models/License/License.model';
import { State } from '@models/State/State.model';

const privilegeIn = (abbrev: string): License => new License({
    isPrivilege: true,
    issueState: new State({ abbrev }),
});

describe('PrivilegeStateMap component', async () => {
    it('should mount the component', async () => {
        const wrapper = await mountShallow(PrivilegeStateMap);

        expect(wrapper.exists()).to.equal(true);
        expect(wrapper.findComponent(PrivilegeStateMap).exists()).to.equal(true);
    });
    it('should draw every state, Washington DC, and the five territories', async () => {
        const wrapper = await mountShallow(PrivilegeStateMap);
        const abbrevs = wrapper.findAll('path').map((path) => path.attributes('data-abbrev'));

        expect(abbrevs).to.include.members([
            'al', 'ak', 'dc', 'wy', 'as', 'gu', 'mp', 'pr', 'vi',
        ]);
        expect(abbrevs).to.have.lengthOf(56);
    });
    it('should color states and territories that have a privilege', async () => {
        const wrapper = await mountShallow(PrivilegeStateMap, {
            props: {
                privileges: [privilegeIn('ne'), privilegeIn('PR')],
            },
        });

        expect(wrapper.find('[data-abbrev="ne"]').classes()).to.include('has-privilege');
        expect(wrapper.find('[data-abbrev="pr"]').classes()).to.include('has-privilege');
        expect(wrapper.find('[data-abbrev="ca"]').classes()).to.include('no-privilege');
    });
    it('should show abbreviations, with leader lines for the small northeastern states', async () => {
        const wrapper = await mountShallow(PrivilegeStateMap);
        const labels = wrapper.findAll('text').map((label) => label.text());

        expect(labels).to.include.members(['VT', 'RI', 'DC', 'AS', 'MP']);
        expect(labels).to.not.include('Rhode Island');
        expect(wrapper.findAll('line')).to.have.lengthOf(9);
        expect(wrapper.findAll('.callout-badge')).to.have.lengthOf(14);
    });
    it('should hide the map from assistive technology', async () => {
        const wrapper = await mountShallow(PrivilegeStateMap);

        expect(wrapper.attributes('aria-hidden')).to.equal('true');
        expect(wrapper.find('[role="img"]').exists()).to.equal(false);
        expect(wrapper.find('.map-summary').exists()).to.equal(false);
    });
    it('should use a light abbreviation on a privilege fill and on a callout badge', async () => {
        const wrapper = await mountShallow(PrivilegeStateMap, {
            props: {
                privileges: [privilegeIn('ne'), privilegeIn('ri'), privilegeIn('pr'), privilegeIn('dc')],
            },
        });
        const label = (name: string) => wrapper.findAll('text').find((node) => node.text() === name);

        expect(label('NE')?.classes()).to.include('on-privilege');
        expect(label('PR')?.classes()).to.include('callout');
        expect(label('RI')?.classes()).to.include('callout');
        expect(label('DC')?.classes()).to.include('callout');
        expect(label('VT')?.classes()).to.include('callout-inactive');
        expect(label('AS')?.classes()).to.include('callout-inactive');
        expect(label('CA')?.classes()).to.not.include('on-privilege');
        expect(wrapper.findAll('.callout-badge.has-privilege')).to.have.lengthOf(3);
        expect(wrapper.findAll('.callout-badge.no-privilege').length).to.be.greaterThan(0);
    });
    it('should explain the two colors in a legend', async () => {
        const wrapper = await mountShallow(PrivilegeStateMap);
        const legend = wrapper.text();

        expect(legend).to.include('Compact practice');
        expect(legend).to.include('No compact practice');
        expect(legend).to.include('This map shows where a practitioner is authorized to practice under the compact.');
    });
});
