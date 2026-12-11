//
//  PrivilegeStateMap.spec.ts
//  CompactConnect
//
//  Created by InspiringApps on 11/13/2026.
//

import { expect } from 'chai';
import { mountShallow } from '@tests/helpers/setup';
import PrivilegeStateMap from '@components/PrivilegeStateMap/PrivilegeStateMap.vue';
import { License, LicenseStatus, LicenseType } from '@models/License/License.model';
import { State } from '@models/State/State.model';
import { AppModes } from '@/app.config';
import store from '@store/index';

const privilegeIn = (abbrev: string, status: LicenseStatus = LicenseStatus.ACTIVE): License => new License({
    isPrivilege: true,
    issueState: new State({ abbrev }),
    status,
});

const licenseIn = (abbrev: string, status: LicenseStatus = LicenseStatus.ACTIVE): License => new License({
    isPrivilege: false,
    issueState: new State({ abbrev }),
    status,
});

const socialWorkPrivilege = (
    abbrev: string,
    licenseType: LicenseType,
    status: LicenseStatus
): License => new License({
    isPrivilege: true,
    issueState: new State({ abbrev }),
    licenseType,
    status,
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
    it('should not color a state that only has inactive privileges', async () => {
        const wrapper = await mountShallow(PrivilegeStateMap, {
            props: {
                privileges: [
                    privilegeIn('oh', LicenseStatus.INACTIVE),
                    privilegeIn('oh', LicenseStatus.INACTIVE),
                    privilegeIn('ne'),
                ],
            },
        });

        expect(wrapper.find('[data-abbrev="oh"]').classes()).to.include('no-privilege');
        expect(wrapper.find('[data-abbrev="oh"]').classes()).to.not.include('has-privilege');
        expect(wrapper.find('[data-abbrev="ne"]').classes()).to.include('has-privilege');
    });
    it('should color active license states and leave inactive licenses unmarked', async () => {
        const wrapper = await mountShallow(PrivilegeStateMap, {
            props: {
                privileges: [privilegeIn('ne')],
                licenses: [licenseIn('ca'), licenseIn('tx', LicenseStatus.INACTIVE)],
                homeJurisdiction: 'CO',
            },
        });

        expect(wrapper.find('[data-abbrev="ca"]').classes()).to.include('has-privilege');
        expect(wrapper.find('[data-abbrev="tx"]').classes()).to.include('no-privilege');
        expect(wrapper.find('[data-abbrev="ne"]').classes()).to.include('has-privilege');
        expect(wrapper.find('[data-abbrev="co"]').classes()).to.include('is-home');
    });
    it('should color only active privileges of the most senior social work license type', async () => {
        await store.dispatch('setAppMode', AppModes.SOCIAL_WORK);
        const wrapper = await mountShallow(PrivilegeStateMap, {
            props: {
                privileges: [
                    socialWorkPrivilege('ne', LicenseType.LICENSED_CLINICAL_SOCIAL_WORKER, LicenseStatus.ACTIVE),
                    socialWorkPrivilege('oh', LicenseType.LICENSED_CLINICAL_SOCIAL_WORKER, LicenseStatus.INACTIVE),
                    socialWorkPrivilege('co', LicenseType.LICENSED_MASTERS_SOCIAL_WORKER, LicenseStatus.ACTIVE),
                    socialWorkPrivilege('tx', LicenseType.LICENSED_BACHELORS_SOCIAL_WORKER, LicenseStatus.ACTIVE),
                ],
                licenses: [
                    licenseIn('ca'),
                ],
            },
        });

        expect(wrapper.find('[data-abbrev="ne"]').classes()).to.include('has-privilege');
        expect(wrapper.find('[data-abbrev="oh"]').classes()).to.include('no-privilege');
        expect(wrapper.find('[data-abbrev="co"]').classes()).to.include('no-privilege');
        expect(wrapper.find('[data-abbrev="tx"]').classes()).to.include('no-privilege');
        expect(wrapper.find('[data-abbrev="ca"]').classes()).to.include('has-privilege');
    });
    it('should use the next social work license type when the senior type is inactive', async () => {
        await store.dispatch('setAppMode', AppModes.SOCIAL_WORK);
        const wrapper = await mountShallow(PrivilegeStateMap, {
            props: {
                privileges: [
                    socialWorkPrivilege('oh', LicenseType.LICENSED_CLINICAL_SOCIAL_WORKER, LicenseStatus.INACTIVE),
                    socialWorkPrivilege('co', LicenseType.LICENSED_MASTERS_SOCIAL_WORKER, LicenseStatus.ACTIVE),
                ],
            },
        });

        expect(wrapper.find('[data-abbrev="co"]').classes()).to.include('has-privilege');
        expect(wrapper.find('[data-abbrev="oh"]').classes()).to.include('no-privilege');
    });
    it('should color the home jurisdiction instead of a privilege there', async () => {
        const wrapper = await mountShallow(PrivilegeStateMap, {
            props: {
                privileges: [privilegeIn('co'), privilegeIn('ri')],
                homeJurisdiction: 'CO',
            },
        });
        const label = (name: string) => wrapper.findAll('text').find((node) => node.text() === name);

        expect(wrapper.find('[data-abbrev="co"]').classes()).to.include('is-home');
        expect(wrapper.find('[data-abbrev="co"]').classes()).to.not.include('has-privilege');
        expect(wrapper.find('[data-abbrev="ri"]').classes()).to.include('has-privilege');
        expect(label('CO')?.classes()).to.include('on-home');
        expect(label('RI')?.classes()).to.include('callout');
    });
    it('should color a home jurisdiction callout badge', async () => {
        const wrapper = await mountShallow(PrivilegeStateMap, {
            props: {
                homeJurisdiction: 'vt',
            },
        });
        const label = wrapper.findAll('text').find((node) => node.text() === 'VT');

        expect(wrapper.find('[data-abbrev="vt"]').classes()).to.include('is-home');
        expect(wrapper.find('.callout-badge.is-home').exists()).to.equal(true);
        expect(label?.classes()).to.include('callout-home');
    });
    it('should show abbreviations, with leader lines for the small northeastern states', async () => {
        const wrapper = await mountShallow(PrivilegeStateMap);
        const labels = wrapper.findAll('text').map((label) => label.text());

        expect(labels).to.include.members(['VT', 'RI', 'DC', 'AS', 'MP']);
        expect(labels).to.not.include('Rhode Island');
        expect(wrapper.findAll('line')).to.have.lengthOf(9);
        expect(wrapper.findAll('.callout-badge')).to.have.lengthOf(14); // 8 small northeastern states + DC + 5 territories get badges with lines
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

        // Label class follows layout: on-fill vs callout badge, not privilege alone.
        // NE: privileged, label on fill → light text.
        expect(label('NE')?.classes()).to.include('on-privilege');
        // RI/DC/PR: also privileged, but labels are on callout badges.
        expect(label('PR')?.classes()).to.include('callout');
        expect(label('RI')?.classes()).to.include('callout');
        expect(label('DC')?.classes()).to.include('callout');
        // VT/AS: callout badges, no privilege.
        expect(label('VT')?.classes()).to.include('callout-inactive');
        expect(label('AS')?.classes()).to.include('callout-inactive');
        // CA: on-fill label, no privilege → not light.
        expect(label('CA')?.classes()).to.not.include('on-privilege');
        // Privileged callouts: RI, DC, PR.
        expect(wrapper.findAll('.callout-badge.has-privilege')).to.have.lengthOf(3);
        expect(wrapper.findAll('.callout-badge.no-privilege').length).to.be.greaterThan(0);
    });
    it('should explain the colors in a legend', async () => {
        const wrapper = await mountShallow(PrivilegeStateMap);
        const legend = wrapper.text();

        expect(legend).to.include('Home state');
        expect(legend).to.include('Compact practice');
        expect(legend).to.include('No compact practice');
        expect(legend).to.include('This map shows where a practitioner is authorized to practice under the compact.');
    });
});
