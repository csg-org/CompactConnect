//
//  PracticeStates.spec.ts
//  CompactConnect
//
//  Created by InspiringApps on 9/24/2026.
//

import { expect } from 'chai';
import { mountShallow } from '@tests/helpers/setup';
import PracticeStates from '@components/Licensee/PracticeStates/PracticeStates.vue';
import { Licensee } from '@models/Licensee/Licensee.model';
import { License } from '@models/License/License.model';
import { State } from '@models/State/State.model';

const credential = (abbrev: string, isPrivilege: boolean): License => new License({
    isPrivilege,
    issueState: new State({ abbrev }),
});

describe('PracticeStates component', async () => {
    it('should mount the component', async () => {
        const wrapper = await mountShallow(PracticeStates);

        expect(wrapper.exists()).to.equal(true);
        expect(wrapper.findComponent(PracticeStates).exists()).to.equal(true);
    });
    it('should list licenses and privileges, and can limit the list to privileges', async () => {
        const licensee = new Licensee({
            licenses: [credential('co', false)],
            privileges: [credential('ne', true)],
        });
        const allCredentials = await mountShallow(PracticeStates, {
            props: {
                licensee,
            },
        });
        const privilegesOnly = await mountShallow(PracticeStates, {
            props: {
                licensee,
                isPrivilegesOnly: true,
            },
        });
        const rows = (wrapper: { findAll: (selector: string) => unknown[] }) => (
            wrapper.findAll('.practice-row:not(.header)')
        );

        expect(rows(allCredentials)).to.have.lengthOf(2);
        expect(rows(privilegesOnly)).to.have.lengthOf(1);
    });
});
