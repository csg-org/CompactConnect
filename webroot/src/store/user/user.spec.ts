//
//  user.spec.ts
//  InspiringApps modules
//
//  Created by InspiringApps on 6/12/24.
//

import { FeeTypes, AppModes } from '@/app.config';
import {
    authStorage,
    tokens,
    AuthTypes,
    autoLogoutConfig
} from '@utils/auth';
import chaiMatchPattern from 'chai-match-pattern';
import { use, expect } from 'chai';
import { Compact, CompactType } from '@models/Compact/Compact.model';
import { PrivilegePurchaseOption } from '@models/PrivilegePurchaseOption/PrivilegePurchaseOption.model';
import { PurchaseFlowStep } from '@models/PurchaseFlowStep/PurchaseFlowStep.model';
import { PurchaseFlowState } from '@models/PurchaseFlowState/PurchaseFlowState.model';
import { State } from '@models/State/State.model';
import { License } from '@models/License/License.model';
import { LicenseeUser } from '@models/LicenseeUser/LicenseeUser.model';
import { Licensee } from '@models/Licensee/Licensee.model';
import { Application, ApplicationStatus, ApplicationType } from '@models/Application/Application.model';
import { ApplicationConfig } from '@models/ApplicationConfig/ApplicationConfig.model';
import { Address } from '@models/Address/Address.model';
import { dataApi as mockDataApi } from '@network/mocks/mock.data.api';
import _ from 'lodash';
import mutations, { MutationTypes } from './user.mutations';
import actions from './user.actions';
import getters from './user.getters';

use(chaiMatchPattern);

const sinon = require('sinon');

describe('Use Store Mutations', () => {
    it('should successfully get login request', () => {
        const state = {};

        mutations[MutationTypes.LOGIN_REQUEST](state);

        expect(state.isLoadingAccount).to.equal(true);
        expect(state.error).to.equal(null);
    });
    it('should successfully get login failure', () => {
        const state = {};
        const error = new Error();

        mutations[MutationTypes.LOGIN_FAILURE](state, error);

        expect(state.isLoadingAccount).to.equal(false);
        expect(state.error).to.equal(error);
    });
    it('should successfully get login success', () => {
        const state = {};

        mutations[MutationTypes.LOGIN_SUCCESS](state, AuthTypes.LICENSEE);

        expect(state.isLoadingAccount).to.equal(false);
        expect(state.isLoggedIn).to.equal(true);
        expect(state.isLoggedInAsLicensee).to.equal(true);
        expect(state.isLoggedInAsStaff).to.equal(false);
        expect(state.error).to.equal(null);
    });
    it('should successfully get login reset', () => {
        const state = {};

        mutations[MutationTypes.LOGIN_RESET](state);

        expect(state.error).to.equal(null);
    });
    it('should successfully get logout request', () => {
        const state = {};

        mutations[MutationTypes.LOGOUT_REQUEST](state);

        expect(state.isLoadingAccount).to.equal(true);
    });
    it('should successfully get logout failure', () => {
        const state = {};
        const error = new Error();

        mutations[MutationTypes.LOGOUT_FAILURE](state, error);

        expect(state.isLoadingAccount).to.equal(false);
        expect(state.error).to.equal(error);
    });
    it('should successfully get logout success', () => {
        const state = {
            isLoggedInAsStaff: true,
            isLoggedInAsLicensee: true,
        };

        mutations[MutationTypes.LOGOUT_SUCCESS](state);

        expect(state.model).to.equal(null);
        expect(state.isLoadingAccount).to.equal(false);
        expect(state.isLoggedIn).to.equal(false);
        expect(state.isLoggedInAsStaff).to.equal(false);
        expect(state.isLoggedInAsLicensee).to.equal(false);
        expect(state.error).to.equal(null);
    });
    it('should successfully create licensee account request', () => {
        const state = {};

        mutations[MutationTypes.CREATE_LICENSEE_ACCOUNT_REQUEST](state);

        expect(state.isLoadingAccount).to.equal(true);
        expect(state.error).to.equal(null);
    });
    it('should successfully create licensee account failure', () => {
        const state = {};
        const error = new Error();

        mutations[MutationTypes.CREATE_LICENSEE_ACCOUNT_FAILURE](state, error);

        expect(state.isLoadingAccount).to.equal(false);
        expect(state.error).to.equal(error);
    });
    it('should successfully create licensee account success', () => {
        const state = {};

        mutations[MutationTypes.CREATE_LICENSEE_ACCOUNT_SUCCESS](state);

        expect(state.isLoadingAccount).to.equal(false);
        expect(state.error).to.equal(null);
    });
    it('should successfully get account request', () => {
        const state = {};

        mutations[MutationTypes.GET_ACCOUNT_REQUEST](state);

        expect(state.isLoadingAccount).to.equal(true);
        expect(state.error).to.equal(null);
    });
    it('should successfully get account failure', () => {
        const state = {};
        const error = new Error();

        mutations[MutationTypes.GET_ACCOUNT_FAILURE](state, error);

        expect(state.isLoadingAccount).to.equal(false);
        expect(state.error).to.equal(error);
    });
    it('should successfully get account success', () => {
        const state = {};

        mutations[MutationTypes.GET_ACCOUNT_SUCCESS](state);

        expect(state.isLoadingAccount).to.equal(false);
        expect(state.error).to.equal(null);
    });
    it('should successfully get compact states request', () => {
        const state = {};

        mutations[MutationTypes.GET_COMPACT_STATES_REQUEST](state);

        expect(state.isLoadingCompactStates).to.equal(true);
        expect(state.error).to.equal(null);
    });
    it('should successfully get compact states failure', () => {
        const state = {};
        const error = new Error();

        mutations[MutationTypes.GET_COMPACT_STATES_FAILURE](state, error);

        expect(state.isLoadingCompactStates).to.equal(false);
        expect(state.error).to.equal(error);
    });
    it('should successfully get compact states success (no compact to update)', () => {
        const state = {};

        mutations[MutationTypes.GET_COMPACT_STATES_SUCCESS](state);

        expect(state.isLoadingCompactStates).to.equal(false);
        expect(state.error).to.equal(null);
    });
    it('should successfully get compact states success (compact updated with states)', () => {
        const state = { currentCompact: new Compact() };

        mutations[MutationTypes.GET_COMPACT_STATES_SUCCESS](state, [new State()]);

        expect(state.isLoadingCompactStates).to.equal(false);
        expect(state.error).to.equal(null);
        expect(state.currentCompact.memberStates.length).to.equal(1);
    });
    it('should successfully get compact states for registration request', () => {
        const state = {};

        mutations[MutationTypes.GET_COMPACT_STATES_FOR_REGISTRATION_REQUEST](state);

        expect(state.isLoadingCompactStates).to.equal(true);
        expect(state.error).to.equal(null);
    });
    it('should successfully get compact states for registration failure', () => {
        const state = {};
        const error = new Error();

        mutations[MutationTypes.GET_COMPACT_STATES_FOR_REGISTRATION_FAILURE](state, error);

        expect(state.isLoadingCompactStates).to.equal(false);
        expect(state.error).to.equal(error);
    });
    it('should successfully get compact states for registration success', () => {
        const state = {};

        mutations[MutationTypes.GET_COMPACT_STATES_FOR_REGISTRATION_SUCCESS](state);

        expect(state.isLoadingCompactStates).to.equal(false);
        expect(state.error).to.equal(null);
    });
    it('should successfully update user', () => {
        const state = {};
        const user = { id: 1 };

        mutations[MutationTypes.STORE_UPDATE_USER](state, user);

        expect(state.model).to.equal(user);
    });
    it('should successfully update user and keep existing applications for the same user', () => {
        const existingApplications = [new Application({ id: 'test-application-id' })];
        const state: any = {
            model: new LicenseeUser({
                id: 'test-user-id',
                licensee: new Licensee({ applications: existingApplications }),
            }),
        };
        const user = new LicenseeUser({
            id: 'test-user-id',
            licensee: new Licensee(),
        });

        mutations[MutationTypes.STORE_UPDATE_USER](state, user);

        expect(state.model).to.equal(user);
        expect(state.model.licensee.applications).to.equal(existingApplications);
    });
    it('should successfully update user and not keep existing applications for a different user', () => {
        const state: any = {
            model: new LicenseeUser({
                id: 'test-user-id-1',
                licensee: new Licensee({ applications: [new Application({ id: 'test-application-id' })] }),
            }),
        };
        const user = new LicenseeUser({
            id: 'test-user-id-2',
            licensee: new Licensee(),
        });

        mutations[MutationTypes.STORE_UPDATE_USER](state, user);

        expect(state.model).to.equal(user);
        expect(state.model.licensee.applications).to.matchPattern([]);
    });
    it('should successfully update user and use incoming applications instead of existing applications for the same user', () => {
        const incomingApplications = [new Application({ id: 'test-application-id-2' })];
        const state: any = {
            model: new LicenseeUser({
                id: 'test-user-id',
                licensee: new Licensee({ applications: [new Application({ id: 'test-application-id-1' })] }),
            }),
        };
        const user = new LicenseeUser({
            id: 'test-user-id',
            licensee: new Licensee({ applications: incomingApplications }),
        });

        mutations[MutationTypes.STORE_UPDATE_USER](state, user);

        expect(state.model).to.equal(user);
        expect(state.model.licensee.applications).to.equal(incomingApplications);
    });
    it('should successfully reset user', () => {
        const state = {
            isLoggedInAsStaff: true,
            isLoggedInAsLicensee: true,
            purchase: new PurchaseFlowState({
                steps: [new PurchaseFlowStep({ stepNum: 0 })],
            }),
        };

        mutations[MutationTypes.STORE_RESET_USER](state);

        expect(state.model).to.equal(null);
        expect(state.isLoadingAccount).to.equal(false);
        expect(state.isLoadingApplications).to.equal(false);
        expect(state.isUpdatingApplication).to.equal(false);
        expect(state.isUploadingApplicationDocuments).to.equal(false);
        expect(state.isLoggedInAsStaff).to.equal(false);
        expect(state.isLoggedInAsLicensee).to.equal(false);
        expect(state.purchase).to.be.an.instanceof(PurchaseFlowState);
        expect(state.purchase.steps).to.deep.equal([]);
        expect(state.error).to.equal(null);
    });
    it('should successfully update account request', () => {
        const state = {};

        mutations[MutationTypes.UPDATE_ACCOUNT_REQUEST](state);

        expect(state.isLoadingAccount).to.equal(true);
        expect(state.error).to.equal(null);
    });
    it('should successfully update account failure', () => {
        const state = {};
        const error = new Error();

        mutations[MutationTypes.UPDATE_ACCOUNT_FAILURE](state, error);

        expect(state.isLoadingAccount).to.equal(false);
        expect(state.error).to.equal(error);
    });
    it('should successfully update account success', () => {
        const state = {};

        mutations[MutationTypes.UPDATE_ACCOUNT_SUCCESS](state);

        expect(state.isLoadingAccount).to.equal(false);
        expect(state.error).to.equal(null);
    });
    it('should successfully set refresh token timeout id', () => {
        const state = {};
        const timeoutId = 1;

        mutations[MutationTypes.SET_REFRESH_TIMEOUT_ID](state, timeoutId);

        expect(state.refreshTokenTimeoutId).to.equal(timeoutId);
    });
    it('should successfully set auto logout timeout id', () => {
        const state = {};
        const timeoutId = 1;

        mutations[MutationTypes.SET_LOGOUT_TIMEOUT_ID](state, timeoutId);

        expect(state.autoLogoutTimeoutId).to.equal(timeoutId);
    });
    it('should successfully update auto logout warning', () => {
        const state = {};
        const isWarning = true;

        mutations[MutationTypes.UPDATE_AUTO_LOGOUT_WARNING](state, isWarning);

        expect(state.isAutoLogoutWarning).to.equal(isWarning);
    });
    it('should successfully upload military affiliation request', () => {
        const state = {};

        mutations[MutationTypes.UPLOAD_MILITARY_AFFILIATION_REQUEST](state);

        expect(state.isLoadingAccount).to.equal(true);
        expect(state.error).to.equal(null);
    });
    it('should successfully upload military affiliation failure', () => {
        const state = {};
        const error = new Error();

        mutations[MutationTypes.UPLOAD_MILITARY_AFFILIATION_FAILURE](state, error);

        expect(state.isLoadingAccount).to.equal(false);
        expect(state.error).to.equal(error);
    });
    it('should successfully upload military affiliation success', () => {
        const state = {};

        mutations[MutationTypes.UPLOAD_MILITARY_AFFILIATION_SUCCESS](state);

        expect(state.isLoadingAccount).to.equal(false);
        expect(state.error).to.equal(null);
    });
    it('should successfully end military affiliation request', () => {
        const state = {};

        mutations[MutationTypes.END_MILITARY_AFFILIATION_REQUEST](state);

        expect(state.isLoadingAccount).to.equal(true);
        expect(state.error).to.equal(null);
    });
    it('should successfully end military affiliation failure', () => {
        const state = {};
        const error = new Error();

        mutations[MutationTypes.END_MILITARY_AFFILIATION_FAILURE](state, error);

        expect(state.isLoadingAccount).to.equal(false);
        expect(state.error).to.equal(error);
    });
    it('should successfully end military affiliation success', () => {
        const state = {};

        mutations[MutationTypes.END_MILITARY_AFFILIATION_SUCCESS](state);

        expect(state.isLoadingAccount).to.equal(false);
        expect(state.error).to.equal(null);
    });
    it('should successfully post privilege purchase request', () => {
        const state = {};

        mutations[MutationTypes.POST_PRIVILEGE_PURCHASE_REQUEST](state);

        expect(state.isLoadingPrivilegePurchaseOptions).to.equal(true);
        expect(state.error).to.equal(null);
    });
    it('should successfully post privilege purchase success', () => {
        const state = {
            selectedPrivilegesToPurchase: ['ky'],
        };

        mutations[MutationTypes.POST_PRIVILEGE_PURCHASE_SUCCESS](state);

        expect(state.isLoadingPrivilegePurchaseOptions).to.equal(false);
        expect(state.selectedPrivilegesToPurchase).to.equal(null);
        expect(state.error).to.equal(null);
    });
    it('should successfully post privilege purchase failure', () => {
        const state = {};
        const error = new Error();

        mutations[MutationTypes.POST_PRIVILEGE_PURCHASE_FAILURE](state, error);

        expect(state.isLoadingPrivilegePurchaseOptions).to.equal(false);
        expect(state.error).to.equal(error);
    });
    it('should successfully get privilege purchase information request', () => {
        const state = {};

        mutations[MutationTypes.GET_PRIVILEGE_PURCHASE_INFORMATION_REQUEST](state);

        expect(state.isLoadingPrivilegePurchaseOptions).to.equal(true);
        expect(state.error).to.equal(null);
    });
    it('should successfully get privilege purchase information failure', () => {
        const state = {};
        const error = new Error();

        mutations[MutationTypes.GET_PRIVILEGE_PURCHASE_INFORMATION_FAILURE](state, error);

        expect(state.isLoadingPrivilegePurchaseOptions).to.equal(false);
        expect(state.error).to.equal(error);
    });
    it('should successfully get privilege purchase information success', () => {
        const state = {};

        mutations[MutationTypes.GET_PRIVILEGE_PURCHASE_INFORMATION_SUCCESS](state);

        expect(state.isLoadingPrivilegePurchaseOptions).to.equal(false);
        expect(state.error).to.equal(null);
    });
    it('should successfully reset to purchase flow step', () => {
        const state = {
            purchase: new PurchaseFlowState({
                steps: [
                    new PurchaseFlowStep({
                        stepNum: 0
                    }),
                    new PurchaseFlowStep({
                        stepNum: 4
                    })
                ]
            })
        };

        mutations[MutationTypes.RESET_TO_PURCHASE_FLOW_STEP](state, 1);

        expect(state.purchase.steps.length).to.equal(1);
    });
    it('should successfully save a purchase flow step', () => {
        const purchase = new PurchaseFlowState();

        purchase.steps = [
            new PurchaseFlowStep({
                stepNum: 0
            })
        ];

        const state = {
            purchase
        };

        expect(state.purchase.steps.length).to.equal(1);

        mutations[MutationTypes.SAVE_PURCHASE_FLOW_STEP](state, new PurchaseFlowStep({
            stepNum: 1
        }));

        expect(state.purchase.steps.length).to.equal(2);
    });
    it('should handle UPDATE_HOME_JURISDICTION_REQUEST', () => {
        const state: any = {};

        mutations[MutationTypes.UPDATE_HOME_JURISDICTION_REQUEST](state);
        expect(state.isLoadingAccount).to.equal(true);
        expect(state.error).to.equal(null);
    });

    it('should handle UPDATE_HOME_JURISDICTION_FAILURE', () => {
        const state: any = {};
        const error = new Error('Test error');

        mutations[MutationTypes.UPDATE_HOME_JURISDICTION_FAILURE](state, error);
        expect(state.isLoadingAccount).to.equal(false);
        expect(state.error).to.equal(error);
    });

    it('should handle UPDATE_HOME_JURISDICTION_SUCCESS', () => {
        const state: any = {};

        mutations[MutationTypes.UPDATE_HOME_JURISDICTION_SUCCESS](state);
        expect(state.isLoadingAccount).to.equal(false);
        expect(state.error).to.equal(null);
    });
    it('should successfully get privilege history request', () => {
        const state = {};

        mutations[MutationTypes.GET_PRIVILEGE_HISTORY_REQUEST](state);

        expect(state.isLoadingPrivilegeHistory).to.equal(true);
        expect(state.error).to.equal(null);
    });
    it('should successfully get privilege history failure', () => {
        const state = {};
        const error = new Error();

        mutations[MutationTypes.GET_PRIVILEGE_HISTORY_FAILURE](state, error);

        expect(state.isLoadingPrivilegeHistory).to.equal(false);
        expect(state.error).to.equal(error);
    });
    it('should successfully get privilege history success', () => {
        const licensee = {
            id: '1',
            privileges: [
                new License({ id: '1-2-3' }),
                new License({ id: '22' }),
            ]
        };
        const model = {
            licensee,
        };
        const state = { model };
        const history = {
            providerId: '1',
            jurisdiction: '2',
            licenseType: '3',
            events: ['1']
        };

        mutations[MutationTypes.GET_PRIVILEGE_HISTORY_SUCCESS](state, { history });

        expect(state.isLoadingPrivilegeHistory).to.equal(false);
        expect(state.error).to.equal(null);
        expect(state.model.licensee.privileges[0].history.length).to.equal(1);
    });
    it('should successfully get privilege history success for privilege not found', () => {
        const licensee = {
            id: '1',
            privileges: [
                new License({ id: '1-2-4' }),
                new License({ id: '22' }),
            ]
        };
        const model = {
            licensee,
        };
        const state = { model };
        const history = {
            providerId: '1',
            jurisdiction: '2',
            licenseType: '3',
            events: ['1']
        };

        mutations[MutationTypes.GET_PRIVILEGE_HISTORY_SUCCESS](state, { history });

        expect(state.isLoadingPrivilegeHistory).to.equal(false);
        expect(state.error).to.equal(null);
        expect(state.model.licensee.privileges[0].history.length).to.equal(0);
    });
    it('should successfully reset mfa licensee account request', () => {
        const state = {};

        mutations[MutationTypes.RESET_MFA_LICENSEE_ACCOUNT_REQUEST](state);

        expect(state.isLoadingAccount).to.equal(true);
        expect(state.error).to.equal(null);
    });
    it('should successfully reset mfa licensee account failure', () => {
        const state = {};
        const error = new Error();

        mutations[MutationTypes.RESET_MFA_LICENSEE_ACCOUNT_FAILURE](state, error);

        expect(state.isLoadingAccount).to.equal(false);
        expect(state.error).to.equal(error);
    });
    it('should successfully reset mfa licensee account success', () => {
        const state = {};

        mutations[MutationTypes.RESET_MFA_LICENSEE_ACCOUNT_SUCCESS](state);

        expect(state.isLoadingAccount).to.equal(false);
        expect(state.error).to.equal(null);
    });
    it('should successfully confirm mfa licensee account request', () => {
        const state = {};

        mutations[MutationTypes.CONFIRM_MFA_LICENSEE_ACCOUNT_REQUEST](state);

        expect(state.isLoadingAccount).to.equal(false);
        expect(state.error).to.equal(null);
    });
    it('should successfully confirm mfa licensee account failure', () => {
        const state = {};
        const error = new Error();

        mutations[MutationTypes.CONFIRM_MFA_LICENSEE_ACCOUNT_FAILURE](state, error);

        expect(state.isLoadingAccount).to.equal(false);
        expect(state.error).to.equal(error);
    });
    it('should successfully confirm mfa licensee account success', () => {
        const state = {};

        mutations[MutationTypes.CONFIRM_MFA_LICENSEE_ACCOUNT_SUCCESS](state);

        expect(state.isLoadingAccount).to.equal(false);
        expect(state.error).to.equal(null);
    });
    it('should successfully get applications request', () => {
        const state: any = {};

        mutations[MutationTypes.GET_APPLICATIONS_REQUEST](state);

        expect(state.isLoadingApplications).to.equal(true);
        expect(state.error).to.equal(null);
    });
    it('should successfully get applications failure', () => {
        const state: any = {};
        const error = new Error();

        mutations[MutationTypes.GET_APPLICATIONS_FAILURE](state, error);

        expect(state.isLoadingApplications).to.equal(false);
        expect(state.error).to.equal(error);
    });
    it('should successfully get applications success', () => {
        const state: any = {
            model: new LicenseeUser({ licensee: new Licensee() }),
        };
        const applications = [new Application({ id: 'test-application-id' })];

        mutations[MutationTypes.GET_APPLICATIONS_SUCCESS](state, applications);

        expect(state.isLoadingApplications).to.equal(false);
        expect(state.error).to.equal(null);
        expect(state.model.licensee.applications).to.equal(applications);
    });
    it('should successfully get applications success (no user model)', () => {
        const state: any = { model: null };
        const applications = [new Application({ id: 'test-application-id' })];

        mutations[MutationTypes.GET_APPLICATIONS_SUCCESS](state, applications);

        expect(state.isLoadingApplications).to.equal(false);
        expect(state.error).to.equal(null);
        expect(state.model).to.equal(null);
    });
    it('should successfully get application request', () => {
        const state: any = {};

        mutations[MutationTypes.GET_APPLICATION_REQUEST](state);

        expect(state.isLoadingApplications).to.equal(true);
        expect(state.error).to.equal(null);
    });
    it('should successfully get application failure', () => {
        const state: any = {};
        const error = new Error();

        mutations[MutationTypes.GET_APPLICATION_FAILURE](state, error);

        expect(state.isLoadingApplications).to.equal(false);
        expect(state.error).to.equal(error);
    });
    it('should successfully get application success (replaces existing application with same id)', () => {
        const otherApplication = new Application({ id: 'test-application-id-1' });
        const existingApplication = new Application({
            id: 'test-application-id-2',
            status: ApplicationStatus.STARTED,
        });
        const state: any = {
            model: new LicenseeUser({
                licensee: new Licensee({
                    applications: [otherApplication, existingApplication],
                }),
            }),
        };
        const application = new Application({
            id: 'test-application-id-2',
            status: ApplicationStatus.SUBMITTED,
        });

        mutations[MutationTypes.GET_APPLICATION_SUCCESS](state, application);

        expect(state.isLoadingApplications).to.equal(false);
        expect(state.error).to.equal(null);
        expect(state.model.licensee.applications).to.have.length(2);
        expect(state.model.licensee.applications[0]).to.equal(otherApplication);
        expect(state.model.licensee.applications[1]).to.equal(application);
        expect(state.model.licensee.applications[1]).to.not.equal(existingApplication);
        expect(state.model.licensee.applications[1].status).to.equal(ApplicationStatus.SUBMITTED);
    });
    it('should successfully get application success (adds new application)', () => {
        const otherApplication = new Application({ id: 'test-application-id-1' });
        const state: any = {
            model: new LicenseeUser({
                licensee: new Licensee({ applications: [otherApplication] }),
            }),
        };
        const application = new Application({ id: 'test-application-id-2' });

        mutations[MutationTypes.GET_APPLICATION_SUCCESS](state, application);

        expect(state.isLoadingApplications).to.equal(false);
        expect(state.error).to.equal(null);
        expect(state.model.licensee.applications).to.have.length(2);
        expect(state.model.licensee.applications[0]).to.equal(otherApplication);
        expect(state.model.licensee.applications[1]).to.equal(application);
    });
    it('should successfully get application success (no user model)', () => {
        const state: any = { model: null };
        const application = new Application({ id: 'test-application-id' });

        mutations[MutationTypes.GET_APPLICATION_SUCCESS](state, application);

        expect(state.isLoadingApplications).to.equal(false);
        expect(state.error).to.equal(null);
        expect(state.model).to.equal(null);
    });
    it('should successfully create application request', () => {
        const state: any = {};

        mutations[MutationTypes.CREATE_APPLICATION_REQUEST](state);

        expect(state.isCreatingApplication).to.equal(true);
        expect(state.error).to.equal(null);
    });
    it('should successfully create application failure', () => {
        const state: any = {};
        const error = new Error();

        mutations[MutationTypes.CREATE_APPLICATION_FAILURE](state, error);

        expect(state.isCreatingApplication).to.equal(false);
        expect(state.error).to.equal(error);
    });
    it('should successfully create application success (adds new application)', () => {
        const otherApplication = new Application({ id: 'test-application-id-1' });
        const state: any = {
            model: new LicenseeUser({
                licensee: new Licensee({ applications: [otherApplication] }),
            }),
        };
        const application = new Application({ id: 'test-application-id-2' });

        mutations[MutationTypes.CREATE_APPLICATION_SUCCESS](state, application);

        expect(state.isCreatingApplication).to.equal(false);
        expect(state.error).to.equal(null);
        expect(state.model.licensee.applications).to.have.length(2);
        expect(state.model.licensee.applications[0]).to.equal(otherApplication);
        expect(state.model.licensee.applications[1]).to.equal(application);
    });
    it('should successfully create application success (no existing applications)', () => {
        const licensee = new Licensee();
        const state: any = {
            model: new LicenseeUser({ licensee }),
        };
        const application = new Application({ id: 'test-application-id' });

        licensee.applications = undefined;
        mutations[MutationTypes.CREATE_APPLICATION_SUCCESS](state, application);

        expect(state.model.licensee.applications).to.have.length(1);
        expect(state.model.licensee.applications[0]).to.equal(application);
    });
    it('should successfully create application success (no user model)', () => {
        const state: any = { model: null };
        const application = new Application({ id: 'test-application-id' });

        mutations[MutationTypes.CREATE_APPLICATION_SUCCESS](state, application);

        expect(state.isCreatingApplication).to.equal(false);
        expect(state.error).to.equal(null);
        expect(state.model).to.equal(null);
    });
    it('should successfully update application request', () => {
        const state: any = {};

        mutations[MutationTypes.UPDATE_APPLICATION_REQUEST](state);

        expect(state.isUpdatingApplication).to.equal(true);
        expect(state.error).to.equal(null);
    });
    it('should successfully update application failure', () => {
        const state: any = {};
        const error = new Error();

        mutations[MutationTypes.UPDATE_APPLICATION_FAILURE](state, error);

        expect(state.isUpdatingApplication).to.equal(false);
        expect(state.error).to.equal(error);
    });
    it('should successfully update application success (replaces existing application)', () => {
        const otherApplication = new Application({ id: 'test-application-id-1' });
        const existingApplication = new Application({ id: 'test-application-id-2' });
        const state: any = {
            model: new LicenseeUser({
                licensee: new Licensee({ applications: [otherApplication, existingApplication] }),
            }),
        };
        const application = new Application({ id: 'test-application-id-2' });

        mutations[MutationTypes.UPDATE_APPLICATION_SUCCESS](state, application);

        expect(state.isUpdatingApplication).to.equal(false);
        expect(state.error).to.equal(null);
        expect(state.model.licensee.applications).to.have.length(2);
        expect(state.model.licensee.applications[0]).to.equal(otherApplication);
        expect(state.model.licensee.applications[1]).to.equal(application);
    });
    it('should successfully update application success (no user model)', () => {
        const state: any = { model: null };
        const application = new Application({ id: 'test-application-id' });

        mutations[MutationTypes.UPDATE_APPLICATION_SUCCESS](state, application);

        expect(state.isUpdatingApplication).to.equal(false);
        expect(state.model).to.equal(null);
    });
    it('should successfully upload application documents request', () => {
        const state: any = {};

        mutations[MutationTypes.UPLOAD_APPLICATION_DOCUMENTS_REQUEST](state);

        expect(state.isUploadingApplicationDocuments).to.equal(true);
        expect(state.error).to.equal(null);
    });
    it('should successfully upload application documents failure', () => {
        const state: any = {};
        const error = new Error();

        mutations[MutationTypes.UPLOAD_APPLICATION_DOCUMENTS_FAILURE](state, error);

        expect(state.isUploadingApplicationDocuments).to.equal(false);
        expect(state.error).to.equal(error);
    });
    it('should successfully upload application documents success', () => {
        const state: any = {};

        mutations[MutationTypes.UPLOAD_APPLICATION_DOCUMENTS_SUCCESS](state);

        expect(state.isUploadingApplicationDocuments).to.equal(false);
        expect(state.error).to.equal(null);
    });
    it('should successfully get application config request', () => {
        const state: any = {};

        mutations[MutationTypes.GET_APPLICATION_CONFIG_REQUEST](state);

        expect(state.isLoadingApplicationConfig).to.equal(true);
        expect(state.error).to.equal(null);
    });
    it('should successfully get application config failure', () => {
        const state: any = {};
        const error = new Error();

        mutations[MutationTypes.GET_APPLICATION_CONFIG_FAILURE](state, error);

        expect(state.isLoadingApplicationConfig).to.equal(false);
        expect(state.error).to.equal(error);
    });
    it('should successfully get application config success', () => {
        const state: any = {};
        const applicationConfig = new ApplicationConfig({ compactType: 'psypact' });

        mutations[MutationTypes.GET_APPLICATION_CONFIG_SUCCESS](state, applicationConfig);

        expect(state.isLoadingApplicationConfig).to.equal(false);
        expect(state.error).to.equal(null);
        expect(state.applicationConfig).to.equal(applicationConfig);
    });
});
describe('User Store Actions', async () => {
    it('should successfully start login request', () => {
        const commit = sinon.spy();

        actions.loginRequest({ commit });

        expect(commit.calledOnce).to.equal(true);
        expect(commit.firstCall.args).to.matchPattern([MutationTypes.LOGIN_REQUEST]);
    });
    it('should successfully start login success', async () => {
        const commit = sinon.spy();
        const dispatch = sinon.spy();

        await actions.loginSuccess({ commit, dispatch }, AuthTypes.LICENSEE);

        expect(commit.calledOnce).to.equal(true);
        expect(commit.firstCall.args).to.matchPattern([MutationTypes.LOGIN_SUCCESS, AuthTypes.LICENSEE]);
        expect(dispatch.calledOnce).to.equal(false);
    });
    it('should successfully start login failure', () => {
        const commit = sinon.spy();
        const error = new Error();

        actions.loginFailure({ commit }, error);

        expect(commit.calledOnce).to.equal(true);
        expect(commit.firstCall.args).to.matchPattern([MutationTypes.LOGIN_FAILURE, error]);
    });
    it('should successfully start logout request', () => {
        const commit = sinon.spy();
        const dispatch = sinon.spy();

        actions.logoutRequest({ commit, dispatch }, 'staff');

        expect(commit.calledOnce).to.equal(true);
        expect(commit.firstCall.args).to.matchPattern([MutationTypes.LOGOUT_REQUEST]);
        expect(dispatch.callCount).to.equal(3);
    });
    it('should successfully start logout success', () => {
        const commit = sinon.spy();

        actions.logoutSuccess({ commit });

        expect(commit.calledOnce).to.equal(true);
        expect(commit.firstCall.args).to.matchPattern([MutationTypes.LOGOUT_SUCCESS]);
    });
    it('should successfully start logout failure', () => {
        const commit = sinon.spy();
        const error = new Error();

        actions.logoutFailure({ commit }, error);

        expect(commit.calledOnce).to.equal(true);
        expect(commit.firstCall.args).to.matchPattern([MutationTypes.LOGOUT_FAILURE, error]);
    });
    it('should successfully create licensee account request', async () => {
        const commit = sinon.spy();
        const dispatch = sinon.spy();
        const payload = {};

        await actions.createLicenseeAccountRequest({ commit, dispatch }, payload);

        expect(commit.calledOnce, 'commit').to.equal(true);
        expect(commit.firstCall.args).to.matchPattern([MutationTypes.CREATE_LICENSEE_ACCOUNT_REQUEST]);
        expect(dispatch.calledOnce, 'dispatch').to.equal(true);
    });
    it('should successfully create licensee account success', () => {
        const commit = sinon.spy();
        const dispatch = sinon.spy();

        actions.createLicenseeAccountSuccess({ commit, dispatch });

        expect(commit.calledOnce, 'commit').to.equal(true);
        expect(commit.firstCall.args).to.matchPattern([MutationTypes.CREATE_LICENSEE_ACCOUNT_SUCCESS]);
    });
    it('should successfully create licensee account failure', () => {
        const commit = sinon.spy();
        const error = new Error();

        actions.createLicenseeAccountFailure({ commit }, error);

        expect(commit.calledOnce).to.equal(true);
        expect(commit.firstCall.args).to.matchPattern([MutationTypes.CREATE_LICENSEE_ACCOUNT_FAILURE, error]);
    });
    it('should successfully create licensee account request (psypact)', async () => {
        const commit = sinon.spy();
        const dispatch = sinon.spy();
        const payload = { data: {}};

        await actions.createLicenseeAccountPsypactRequest({ commit, dispatch }, payload);

        expect(commit.calledOnce, 'commit').to.equal(true);
        expect(commit.firstCall.args).to.matchPattern([MutationTypes.CREATE_LICENSEE_ACCOUNT_REQUEST]);
        expect(dispatch.calledOnce, 'dispatch').to.equal(true);
        expect(dispatch.firstCall.args).to.matchPattern(['createLicenseeAccountPsypactSuccess']);
    });
    it('should successfully create licensee account success (psypact)', () => {
        const commit = sinon.spy();

        actions.createLicenseeAccountPsypactSuccess({ commit });

        expect(commit.calledOnce, 'commit').to.equal(true);
        expect(commit.firstCall.args).to.matchPattern([MutationTypes.CREATE_LICENSEE_ACCOUNT_SUCCESS]);
    });
    it('should successfully create licensee account failure (psypact)', () => {
        const commit = sinon.spy();
        const error = new Error();

        actions.createLicenseeAccountPsypactFailure({ commit }, error);

        expect(commit.calledOnce).to.equal(true);
        expect(commit.firstCall.args).to.matchPattern([MutationTypes.CREATE_LICENSEE_ACCOUNT_FAILURE, error]);
    });
    it('should successfully start staff account request', async () => {
        const commit = sinon.spy();
        const dispatch = sinon.spy();

        await actions.getStaffAccountRequest({ commit, dispatch });

        expect(commit.calledOnce, 'commit').to.equal(true);
        expect(commit.firstCall.args).to.matchPattern([MutationTypes.GET_ACCOUNT_REQUEST]);
        expect(dispatch.calledOnce, 'dispatch').to.equal(true);
    });
    it('should successfully start licensee account request', async () => {
        const commit = sinon.spy();
        const dispatch = sinon.spy();

        await actions.getLicenseeAccountRequest({ commit, dispatch });

        expect(commit.calledOnce, 'commit').to.equal(true);
        expect(commit.firstCall.args).to.matchPattern([MutationTypes.GET_ACCOUNT_REQUEST]);
        expect(dispatch.calledOnce, 'dispatch').to.equal(true);
    });
    it('should successfully start account success', () => {
        const commit = sinon.spy();
        const dispatch = sinon.spy();
        const account = {};

        actions.getAccountSuccess({ commit, dispatch }, account);

        expect(commit.calledOnce, 'commit').to.equal(true);
        expect(commit.firstCall.args).to.matchPattern([MutationTypes.GET_ACCOUNT_SUCCESS, account]);
        expect(dispatch.calledOnce, 'dispatch').to.equal(true);
    });
    it('should successfully start account failure', () => {
        const commit = sinon.spy();
        const error = new Error();

        actions.getAccountFailure({ commit }, error);

        expect(commit.calledOnce).to.equal(true);
        expect(commit.firstCall.args).to.matchPattern([MutationTypes.GET_ACCOUNT_FAILURE, error]);
    });
    it('should successfully set user', () => {
        const commit = sinon.spy();
        const user = {};

        actions.setStoreUser({ commit }, user);

        expect(commit.calledOnce).to.equal(true);
        expect(commit.firstCall.args).to.matchPattern([MutationTypes.STORE_UPDATE_USER, user]);
    });
    it('should successfully reset user', () => {
        const commit = sinon.spy();
        const dispatch = sinon.spy();

        actions.resetStoreUser({ commit, dispatch });

        expect(dispatch.calledOnce).to.equal(true);
        expect(dispatch.firstCall.args).to.matchPattern(['clearAutoLogoutTimeout']);
        expect(commit.calledOnce).to.equal(true);
        expect(commit.firstCall.args).to.matchPattern([MutationTypes.STORE_RESET_USER]);
    });
    it('should successfully store staff auth tokens with a tokenResponse', () => {
        const dispatch = sinon.spy();
        const authType = 'staff';

        const tokenResponse = {
            access_token: 'test_access_token',
            token_type: 'test_token_type',
            expires_in: 1,
            id_token: 'test_id_token',
            refresh_token: 'test_refresh_token',
        };

        actions.storeAuthTokens({ dispatch }, { tokenResponse, authType });

        expect(dispatch.calledOnce).to.equal(true);
        expect(dispatch.firstCall.args).to.matchPattern(['startRefreshTokenTimer', 'staff']);
    });
    it('should successfully store licensee auth tokens without a tokenResponse', () => {
        const dispatch = sinon.spy();

        const authType = 'licensee';

        actions.storeAuthTokens({ dispatch }, { tokenResponse: null, authType });

        expect(dispatch.calledOnce).to.equal(true);
        expect(dispatch.firstCall.args).to.matchPattern(['startRefreshTokenTimer', 'licensee']);
    });
    it('should successfully start refresh token timer with data', () => {
        const dispatch = sinon.spy();

        const authType = 'staff';

        actions.startRefreshTokenTimer({ dispatch }, authType);

        expect(dispatch.calledOnce).to.equal(true);
    });
    it('should successfully not start refresh token timer without data', () => {
        const dispatch = sinon.spy();

        authStorage.removeItem(tokens.staff.AUTH_TOKEN_EXPIRY);
        authStorage.removeItem(tokens.staff.REFRESH_TOKEN);

        const authType = 'licensee';

        actions.startRefreshTokenTimer({ dispatch }, authType);

        expect(dispatch.calledOnce).to.equal(false);
    });
    it('should successfully set staff refresh token timeout', () => {
        const rootState = { appMode: AppModes.JCC };
        const commit = sinon.spy();
        const dispatch = sinon.spy();
        const refreshToken = 'test_refresh_token';
        const expiresIn = 7200;
        const authType = 'staff';

        actions.setRefreshTokenTimeout({ rootState, commit, dispatch }, { refreshToken, expiresIn, authType });

        expect(commit.calledOnce).to.equal(true);
        expect(dispatch.calledOnce).to.equal(false);
    });
    it('should successfully set licensee refresh token timeout', () => {
        const rootState = { appMode: AppModes.JCC };
        const commit = sinon.spy();
        const dispatch = sinon.spy();
        const refreshToken = 'test_refresh_token';
        const expiresIn = 7200;
        const authType = 'licensee';

        actions.setRefreshTokenTimeout({ rootState, commit, dispatch }, { refreshToken, expiresIn, authType });

        expect(commit.calledOnce).to.equal(true);
        expect(dispatch.calledOnce).to.equal(false);
    });
    it('should successfully clear refresh token timeout', () => {
        const commit = sinon.spy();
        const state = { refreshTokenTimeoutId: 1 };

        actions.clearRefreshTokenTimeout({ commit, state });

        expect(commit.calledOnce).to.equal(true);
        expect(commit.firstCall.args).to.matchPattern([MutationTypes.SET_REFRESH_TIMEOUT_ID, null]);
    });
    it('should successfully clear and update auth tokens by clearing existing ones except for auth token, then storing', () => {
        const dispatch = sinon.spy();
        const authType = 'staff';

        const tokenResponse = {
            access_token: 'test_access_token',
            token_type: 'test_token_type',
            expires_in: 1,
            id_token: 'test_id_token',
            refresh_token: 'test_refresh_token',
        };

        actions.updateAuthTokens({ dispatch }, { tokenResponse, authType });

        expect(dispatch.callCount).to.equal(2);
    });
    it('should successfully start auto logout inactivity timer', () => {
        const dispatch = sinon.spy();
        const state = { isLoggedIn: true };

        actions.startAutoLogoutInactivityTimer({ dispatch, state });

        expect(dispatch.callCount).to.equal(2);
        expect([dispatch.firstCall.args[0]]).to.matchPattern(['clearAutoLogoutTimeout']);
        expect([dispatch.secondCall.args[0]]).to.matchPattern(['setAutoLogoutTimeout']);
    });
    it('should successfully set auto logout timeout (staff)', () => {
        const commit = sinon.spy();
        const dispatch = sinon.spy();
        const state = { isLoggedInAsStaff: true };

        actions.setAutoLogoutTimeout({ commit, dispatch, state });

        expect(commit.calledOnce).to.equal(true);
    });
    it('should successfully set auto logout timeout (licensee)', () => {
        const commit = sinon.spy();
        const dispatch = sinon.spy();
        const state = { isLoggedInAsLicensee: true };

        actions.setAutoLogoutTimeout({ commit, dispatch, state });

        expect(commit.calledOnce).to.equal(true);
    });
    it('should successfully show auto logout warning when still logged in when the timer fires', () => {
        const clock = sinon.useFakeTimers();
        const commit = sinon.spy();
        const dispatch = sinon.spy();
        const state = { isLoggedIn: true, isLoggedInAsStaff: true };

        try {
            actions.setAutoLogoutTimeout({ commit, dispatch, state });
            clock.tick(autoLogoutConfig.INACTIVITY_TIMER_STAFF_MS);

            expect(dispatch.calledWith('clearAutoLogoutTimeout')).to.equal(true);
            expect(dispatch.calledWith('updateAutoLogoutWarning', true)).to.equal(true);
        } finally {
            clock.restore();
        }
    });
    it('should successfully skip auto logout warning if logged out when the timer fires', () => {
        const clock = sinon.useFakeTimers();
        const commit = sinon.spy();
        const dispatch = sinon.spy();
        const state = { isLoggedIn: false, isLoggedInAsStaff: true };

        try {
            actions.setAutoLogoutTimeout({ commit, dispatch, state });
            clock.tick(autoLogoutConfig.INACTIVITY_TIMER_STAFF_MS);

            expect(dispatch.calledWith('clearAutoLogoutTimeout')).to.equal(true);
            expect(dispatch.calledWith('updateAutoLogoutWarning', true)).to.equal(false);
        } finally {
            clock.restore();
        }
    });
    it('should successfully clear auto logout timeout', () => {
        const commit = sinon.spy();
        const state = { autoLogoutTimeoutId: 1 };

        actions.clearAutoLogoutTimeout({ commit, state });

        expect(commit.calledOnce).to.equal(true);
        expect(commit.firstCall.args).to.matchPattern([MutationTypes.SET_LOGOUT_TIMEOUT_ID, null]);
    });
    it('should successfully clear session stores', () => {
        const dispatch = sinon.spy();

        actions.clearSessionStores({ dispatch });

        expect(dispatch.callCount).to.equal(5);
    });
    it('should successfully start get privilege purchase information request', () => {
        const commit = sinon.spy();
        const dispatch = sinon.spy();

        actions.getPrivilegePurchaseInformationRequest({ commit, dispatch });

        expect(commit.calledOnce).to.equal(true);
        expect(commit.firstCall.args).to.matchPattern([MutationTypes.GET_PRIVILEGE_PURCHASE_INFORMATION_REQUEST]);
    });
    it('should successfully start get privilege purchase information success', async () => {
        const commit = sinon.spy();
        const dispatch = sinon.spy();
        const state = { currentCompact: new Compact({ type: CompactType.ASLP }) };
        const privilegePurchaseData = {
            privilegePurchaseOptions: [ new PrivilegePurchaseOption() ],
            compactCommissionFee: { compactType: CompactType.ASLP, feeType: FeeTypes.FLAT_RATE, feeAmount: 3.5 }
        };

        await actions.getPrivilegePurchaseInformationSuccess({ commit, dispatch, state }, privilegePurchaseData);

        expect(commit.calledOnce).to.equal(true);
        expect(commit.firstCall.args).to.matchPattern([MutationTypes.GET_PRIVILEGE_PURCHASE_INFORMATION_SUCCESS]);
        expect(dispatch.calledOnce).to.equal(true);
        expect([dispatch.firstCall.args[0]]).to.matchPattern(['setCurrentCompact']);
    });
    it('should successfully start get privilege purchase information failure', () => {
        const commit = sinon.spy();
        const error = new Error();

        actions.getPrivilegePurchaseInformationFailure({ commit }, error);

        expect(commit.calledOnce).to.equal(true);
        expect(commit.firstCall.args).to.matchPattern(
            [MutationTypes.GET_PRIVILEGE_PURCHASE_INFORMATION_FAILURE, error]
        );
    });
    it('should successfully start post privilege purchase request', () => {
        const commit = sinon.spy();
        const dispatch = sinon.spy();

        actions.postPrivilegePurchases({ commit, dispatch }, true);

        expect(commit.calledOnce).to.equal(true);
        expect(commit.firstCall.args).to.matchPattern([MutationTypes.POST_PRIVILEGE_PURCHASE_REQUEST]);
    });
    it('should successfully start post privilege purchases success', () => {
        const commit = sinon.spy();

        actions.postPrivilegePurchasesSuccess({ commit }, true);

        expect(commit.calledOnce).to.equal(true);
        expect(commit.firstCall.args).to.matchPattern(
            [MutationTypes.POST_PRIVILEGE_PURCHASE_SUCCESS]
        );
    });
    it('should successfully start post privilege purchases failure', () => {
        const commit = sinon.spy();
        const error = new Error();

        actions.postPrivilegePurchasesFailure({ commit }, true);

        expect(commit.calledOnce).to.equal(true);
        expect(commit.firstCall.args).to.matchPattern(
            [MutationTypes.POST_PRIVILEGE_PURCHASE_FAILURE, error]
        );
    });
    it('should successfully start reset to purchase flow step', () => {
        const commit = sinon.spy();

        actions.resetToPurchaseFlowStep({ commit }, 3);

        expect(commit.calledOnce).to.equal(true);
        expect(commit.firstCall.args).to.matchPattern(
            [MutationTypes.RESET_TO_PURCHASE_FLOW_STEP, 3]
        );
    });
    it('should successfully start save purchase flow step', () => {
        const commit = sinon.spy();
        const flowStep = new PurchaseFlowStep();

        actions.saveFlowStep({ commit }, flowStep);

        expect(commit.calledOnce).to.equal(true);
        expect(commit.firstCall.args).to.matchPattern(
            [MutationTypes.SAVE_PURCHASE_FLOW_STEP, flowStep]
        );
    });
    it('should successfully start end military affiliation request', () => {
        const commit = sinon.spy();
        const dispatch = sinon.spy();

        actions.endMilitaryAffiliationRequest({ commit, dispatch });

        expect(commit.calledOnce).to.equal(true);
        expect(commit.firstCall.args).to.matchPattern([MutationTypes.END_MILITARY_AFFILIATION_REQUEST]);
    });
    it('should successfully start end military affiliation success', () => {
        const commit = sinon.spy();

        actions.endMilitaryAffiliationSuccess({ commit });

        expect(commit.calledOnce).to.equal(true);
        expect(commit.firstCall.args).to.matchPattern(
            [MutationTypes.END_MILITARY_AFFILIATION_SUCCESS]
        );
    });
    it('should successfully start end military affiliation failure', () => {
        const commit = sinon.spy();
        const error = new Error();

        actions.endMilitaryAffiliationFailure({ commit }, error);

        expect(commit.calledOnce).to.equal(true);
        expect(commit.firstCall.args).to.matchPattern(
            [MutationTypes.END_MILITARY_AFFILIATION_FAILURE, error]
        );
    });
    it('should successfully start upload military affiliation document request', () => {
        const commit = sinon.spy();
        const dispatch = sinon.spy();
        const documentData = {
            affiliationType: 'militaryMemberSpouse',
            document: {
                name: 'WyldPets_Backdrop1.jpeg'
            },
            fileNames: ['WyldPets_Backdrop1.jpeg']
        };

        actions.uploadMilitaryAffiliationRequest({ commit, dispatch }, documentData);

        expect(commit.calledOnce).to.equal(true);
        expect(commit.firstCall.args).to.matchPattern([MutationTypes.UPLOAD_MILITARY_AFFILIATION_REQUEST]);
    });
    it('should successfully start upload military affiliation document success', () => {
        const commit = sinon.spy();

        actions.uploadMilitaryAffiliationSuccess({ commit });

        expect(commit.calledOnce).to.equal(true);
        expect(commit.firstCall.args).to.matchPattern(
            [MutationTypes.UPLOAD_MILITARY_AFFILIATION_SUCCESS]
        );
    });
    it('should successfully start upload military affiliation document failure', () => {
        const commit = sinon.spy();
        const error = new Error();

        actions.uploadMilitaryAffiliationFailure({ commit }, error);

        expect(commit.calledOnce).to.equal(true);
        expect(commit.firstCall.args).to.matchPattern(
            [MutationTypes.UPLOAD_MILITARY_AFFILIATION_FAILURE, error]
        );
    });
    it('should successfully start compact states request (logged in as staff)', async () => {
        const commit = sinon.spy();
        const dispatch = sinon.spy();
        const state = { isLoggedInAsStaff: true };

        await actions.getCompactStatesRequest({ commit, dispatch, state }, CompactType.ASLP);

        expect(commit.calledOnce, 'commit').to.equal(true);
        expect(commit.firstCall.args).to.matchPattern([MutationTypes.GET_COMPACT_STATES_REQUEST]);
        expect(dispatch.calledOnce, 'dispatch').to.equal(true);
        expect([dispatch.firstCall.args[0]]).to.matchPattern(['getCompactStatesSuccess']);
    });
    it('should successfully start compact states request (not logged in as staff)', async () => {
        const commit = sinon.spy();
        const dispatch = sinon.spy();
        const state = { isLoggedInAsStaff: false };

        await actions.getCompactStatesRequest({ commit, dispatch, state }, CompactType.ASLP);

        expect(commit.calledOnce, 'commit').to.equal(true);
        expect(commit.firstCall.args).to.matchPattern([MutationTypes.GET_COMPACT_STATES_REQUEST]);
        expect(dispatch.calledOnce, 'dispatch').to.equal(true);
        expect([dispatch.firstCall.args[0]]).to.matchPattern(['getCompactStatesSuccess']);
    });
    it('should successfully start compact states success', () => {
        const commit = sinon.spy();
        const states = [new State()];

        actions.getCompactStatesSuccess({ commit }, states);

        expect(commit.calledOnce, 'commit').to.equal(true);
        expect(commit.firstCall.args[0]).to.equal(MutationTypes.GET_COMPACT_STATES_SUCCESS);
    });
    it('should successfully start compact states failure', () => {
        const commit = sinon.spy();
        const error = new Error();

        actions.getCompactStatesFailure({ commit }, error);

        expect(commit.calledOnce).to.equal(true);
        expect(commit.firstCall.args).to.matchPattern([MutationTypes.GET_COMPACT_STATES_FAILURE, error]);
    });
    it('should successfully start compact states for registration request', async () => {
        const commit = sinon.spy();
        const dispatch = sinon.spy();

        await actions.getCompactStatesForRegistrationRequest({ commit, dispatch }, CompactType.ASLP);

        expect(commit.calledOnce, 'commit').to.equal(true);
        expect(commit.firstCall.args).to.matchPattern([MutationTypes.GET_COMPACT_STATES_FOR_REGISTRATION_REQUEST]);
        expect(dispatch.calledOnce, 'dispatch').to.equal(true);
        expect([dispatch.firstCall.args[0]]).to.matchPattern(['getCompactStatesForRegistrationSuccess']);
    });
    it('should successfully start compact states for registration success', () => {
        const commit = sinon.spy();

        actions.getCompactStatesForRegistrationSuccess({ commit });

        expect(commit.calledOnce, 'commit').to.equal(true);
        expect(commit.firstCall.args[0]).to.equal(MutationTypes.GET_COMPACT_STATES_FOR_REGISTRATION_SUCCESS);
    });
    it('should successfully start compact states for registration failure', () => {
        const commit = sinon.spy();
        const error = new Error();

        actions.getCompactStatesForRegistrationFailure({ commit }, error);

        expect(commit.calledOnce).to.equal(true);
        expect(commit.firstCall.args).to.matchPattern([
            MutationTypes.GET_COMPACT_STATES_FOR_REGISTRATION_FAILURE,
            error
        ]);
    });
    it('should successfully set current compact (null)', async () => {
        const commit = sinon.spy();
        const dispatch = sinon.spy();

        await actions.setCurrentCompact({ commit, dispatch }, null);

        expect(commit.calledOnce, 'commit').to.equal(true);
        expect(commit.firstCall.args).to.matchPattern([MutationTypes.STORE_UPDATE_CURRENT_COMPACT, null]);
        expect(dispatch.callCount, 'dispatch').to.equal(0);
    });
    it('should successfully set current compact (with compact - jcc)', async () => {
        const commit = sinon.spy();
        const dispatch = sinon.spy();
        const compact = new Compact({ type: CompactType.ASLP });

        await actions.setCurrentCompact({ commit, dispatch }, compact);

        expect(commit.calledOnce, 'commit').to.equal(true);
        expect(commit.firstCall.args).to.matchPattern([MutationTypes.STORE_UPDATE_CURRENT_COMPACT, compact]);
        expect(dispatch.callCount, 'dispatch').to.equal(2);
        expect([dispatch.firstCall.args[0]]).to.matchPattern(['setAppMode']);
        expect([dispatch.firstCall.args[1]]).to.matchPattern([AppModes.JCC]);
        expect([dispatch.secondCall.args[0]]).to.matchPattern(['getCompactStatesRequest']);
    });
    it('should successfully set current compact (with compact - cosmetology)', async () => {
        const commit = sinon.spy();
        const dispatch = sinon.spy();
        const compact = new Compact({ type: CompactType.COSMETOLOGY });

        await actions.setCurrentCompact({ commit, dispatch }, compact);

        expect(commit.calledOnce, 'commit').to.equal(true);
        expect(commit.firstCall.args).to.matchPattern([MutationTypes.STORE_UPDATE_CURRENT_COMPACT, compact]);
        expect(dispatch.callCount, 'dispatch').to.equal(2);
        expect([dispatch.firstCall.args[0]]).to.matchPattern(['setAppMode']);
        expect([dispatch.firstCall.args[1]]).to.matchPattern([AppModes.COSMETOLOGY]);
        expect([dispatch.secondCall.args[0]]).to.matchPattern(['getCompactStatesRequest']);
    });
    it('should successfully start updateHomeJurisdictionRequest', async () => {
        const commit = sinon.spy();
        const dispatch = sinon.stub();
        const data = { jurisdiction: 'co' };

        dispatch.withArgs('setStoreUser').resolves();
        dispatch.withArgs('updateHomeJurisdictionSuccess').resolves();

        await actions.updateHomeJurisdictionRequest({ commit, dispatch }, data);

        expect(commit.calledWith(MutationTypes.UPDATE_HOME_JURISDICTION_REQUEST)).to.equal(true);
        expect(dispatch.calledWith('setStoreUser')).to.equal(true);
        expect(dispatch.calledWith('updateHomeJurisdictionSuccess')).to.equal(true);
    });
    it('should successfully start updateHomeJurisdictionSuccess', () => {
        const commit = sinon.spy();

        actions.updateHomeJurisdictionSuccess({ commit });
        expect(commit.calledWith(MutationTypes.UPDATE_HOME_JURISDICTION_SUCCESS)).to.equal(true);
    });
    it('should successfully start updateHomeJurisdictionFailure', () => {
        const commit = sinon.spy();
        const error = new Error('Test error');

        actions.updateHomeJurisdictionFailure({ commit }, error);
        expect(commit.calledWith(MutationTypes.UPDATE_HOME_JURISDICTION_FAILURE, error)).to.equal(true);
    });
    it('should successfully start privilege history request request', async () => {
        const commit = sinon.spy();
        const dispatch = sinon.spy();
        const licenseTypeAbbrev = 'SLP';
        const jurisdiction = 'ky';

        await actions.getPrivilegeHistoryRequestLicensee({ commit, dispatch }, { jurisdiction, licenseTypeAbbrev });

        expect(commit.calledOnce).to.equal(true);
        expect(commit.firstCall.args).to.matchPattern([MutationTypes.GET_PRIVILEGE_HISTORY_REQUEST]);
        expect(dispatch.calledOnce).to.equal(true);
    });
    it('should successfully start privilege history failure', () => {
        const commit = sinon.spy();
        const error = new Error();

        actions.getPrivilegeHistoryFailureLicensee({ commit }, error);

        expect(commit.calledOnce).to.equal(true);
        expect(commit.firstCall.args).to.matchPattern([MutationTypes.GET_PRIVILEGE_HISTORY_FAILURE, error]);
    });
    it('should successfully start start privilege history success', () => {
        const commit = sinon.spy();
        const history = {};

        actions.getPrivilegeHistorySuccessLicensee({ commit }, history);

        expect(commit.calledOnce).to.equal(true);

        expect(commit.firstCall.args).to.matchPattern([MutationTypes.GET_PRIVILEGE_HISTORY_SUCCESS, { history }]);
    });
    it('should successfully reset mfa licensee account request', async () => {
        const commit = sinon.spy();
        const dispatch = sinon.spy();
        const payload = { data: {}};

        await actions.resetMfaLicenseeAccountRequest({ commit, dispatch }, payload);

        expect(commit.calledOnce, 'commit').to.equal(true);
        expect(commit.firstCall.args).to.matchPattern([MutationTypes.RESET_MFA_LICENSEE_ACCOUNT_REQUEST]);
        expect(dispatch.calledOnce, 'dispatch').to.equal(true);
    });
    it('should successfully reset mfa licensee account request (intentional error)', async () => {
        const commit = sinon.spy();
        const dispatch = sinon.spy();
        const payload = {};

        await actions.resetMfaLicenseeAccountRequest({ commit, dispatch }, payload).catch((error) => {
            expect(error).to.be.an('error').with.property('message', 'failed mfa reset request');
        });

        expect(commit.calledOnce).to.equal(true);
        expect(commit.firstCall.args).to.matchPattern([MutationTypes.RESET_MFA_LICENSEE_ACCOUNT_REQUEST]);
        expect(dispatch.calledOnce).to.equal(true);
        expect(dispatch.firstCall.args[0]).to.equal('resetMfaLicenseeAccountFailure');
    });
    it('should successfully reset mfa licensee account success', () => {
        const commit = sinon.spy();
        const dispatch = sinon.spy();

        actions.resetMfaLicenseeAccountSuccess({ commit, dispatch });

        expect(commit.calledOnce, 'commit').to.equal(true);
        expect(commit.firstCall.args).to.matchPattern([MutationTypes.RESET_MFA_LICENSEE_ACCOUNT_SUCCESS]);
    });
    it('should successfully reset mfa licensee account failure', () => {
        const commit = sinon.spy();
        const error = new Error();

        actions.resetMfaLicenseeAccountFailure({ commit }, error);

        expect(commit.calledOnce).to.equal(true);
        expect(commit.firstCall.args).to.matchPattern([MutationTypes.RESET_MFA_LICENSEE_ACCOUNT_FAILURE, error]);
    });
    it('should successfully confirm mfa licensee account request', async () => {
        const commit = sinon.spy();
        const dispatch = sinon.spy();
        const payload = { data: {}};

        await actions.confirmMfaLicenseeAccountRequest({ commit, dispatch }, payload);

        expect(commit.calledOnce, 'commit').to.equal(true);
        expect(commit.firstCall.args).to.matchPattern([MutationTypes.CONFIRM_MFA_LICENSEE_ACCOUNT_REQUEST]);
        expect(dispatch.calledOnce, 'dispatch').to.equal(true);
    });
    it('should successfully confirm mfa licensee account request (intentional error)', async () => {
        const commit = sinon.spy();
        const dispatch = sinon.spy();
        const payload = {};

        await actions.confirmMfaLicenseeAccountRequest({ commit, dispatch }, payload).catch((error) => {
            expect(error).to.be.an('error').with.property('message', 'failed mfa reset confirm');
        });

        expect(commit.calledOnce).to.equal(true);
        expect(commit.firstCall.args).to.matchPattern([MutationTypes.CONFIRM_MFA_LICENSEE_ACCOUNT_REQUEST]);
        expect(dispatch.calledOnce).to.equal(true);
        expect(dispatch.firstCall.args[0]).to.equal('confirmMfaLicenseeAccountFailure');
    });
    it('should successfully confirm mfa licensee account success', () => {
        const commit = sinon.spy();
        const dispatch = sinon.spy();

        actions.confirmMfaLicenseeAccountSuccess({ commit, dispatch });

        expect(commit.calledOnce, 'commit').to.equal(true);
        expect(commit.firstCall.args).to.matchPattern([MutationTypes.CONFIRM_MFA_LICENSEE_ACCOUNT_SUCCESS]);
    });
    it('should successfully confirm mfa licensee account failure', () => {
        const commit = sinon.spy();
        const error = new Error();

        actions.confirmMfaLicenseeAccountFailure({ commit }, error);

        expect(commit.calledOnce).to.equal(true);
        expect(commit.firstCall.args).to.matchPattern([MutationTypes.CONFIRM_MFA_LICENSEE_ACCOUNT_FAILURE, error]);
    });
    it('should successfully start applications request', async () => {
        const commit = sinon.spy();
        const dispatch = sinon.spy();
        const state = { model: new LicenseeUser({ id: 'test-user-id' }) };

        const applications = await actions.getApplicationsRequestLicensee({ commit, dispatch, state });

        expect(commit.calledOnce).to.equal(true);
        expect(commit.firstCall.args).to.matchPattern([MutationTypes.GET_APPLICATIONS_REQUEST]);
        expect(dispatch.calledOnce).to.equal(true);
        expect(dispatch.firstCall.args[0]).to.equal('getApplicationsSuccessLicensee');
        expect(dispatch.firstCall.args[1]).to.equal(applications);
        expect(applications).to.be.an('array').that.is.not.empty;
        expect(applications.every((application) => application instanceof Application)).to.equal(true);
    });
    it('should successfully start applications request (user changed before response should return null & not dispatch mutation)', async () => {
        const commit = sinon.spy();
        const dispatch = sinon.spy();
        const state = { model: new LicenseeUser({ id: 'test-user-id-1' }) };

        const request = actions.getApplicationsRequestLicensee({ commit, dispatch, state });

        state.model = new LicenseeUser({ id: 'test-user-id-2' });

        const applications = await request;

        expect(commit.calledOnce).to.equal(true);
        expect(commit.firstCall.args).to.matchPattern([MutationTypes.GET_APPLICATIONS_REQUEST]);
        expect(dispatch.notCalled).to.equal(true);
        expect(applications).to.equal(null);
    });
    it('should successfully start applications success', () => {
        const commit = sinon.spy();
        const applications = [new Application()];

        actions.getApplicationsSuccessLicensee({ commit }, applications);

        expect(commit.calledOnce).to.equal(true);
        expect(commit.firstCall.args).to.matchPattern([MutationTypes.GET_APPLICATIONS_SUCCESS, applications]);
    });
    it('should successfully start applications failure', () => {
        const commit = sinon.spy();
        const error = new Error();

        actions.getApplicationsFailureLicensee({ commit }, error);

        expect(commit.calledOnce).to.equal(true);
        expect(commit.firstCall.args).to.matchPattern([MutationTypes.GET_APPLICATIONS_FAILURE, error]);
    });
    it('should successfully start application request', async () => {
        const commit = sinon.spy();
        const dispatch = sinon.spy();
        const state = { model: new LicenseeUser({ id: 'test-user-id' }) };
        const applicationId = '1';

        const application = await actions.getApplicationRequestLicensee({ commit, dispatch, state }, { applicationId });

        expect(commit.calledOnce).to.equal(true);
        expect(commit.firstCall.args).to.matchPattern([MutationTypes.GET_APPLICATION_REQUEST]);
        expect(dispatch.calledOnce).to.equal(true);
        expect(dispatch.firstCall.args[0]).to.equal('getApplicationSuccessLicensee');
        expect(dispatch.firstCall.args[1]).to.equal(application);
        expect(application).to.be.an.instanceof(Application);
        expect(application.id).to.equal(applicationId);
    });
    it('should successfully start application request (user changed before response should return null & not dispatch mutation)', async () => {
        const commit = sinon.spy();
        const dispatch = sinon.spy();
        const state = { model: new LicenseeUser({ id: 'test-user-id-1' }) };

        const request = actions.getApplicationRequestLicensee({ commit, dispatch, state }, { applicationId: '1' });

        state.model = new LicenseeUser({ id: 'test-user-id-2' });

        const application = await request;

        expect(commit.calledOnce).to.equal(true);
        expect(commit.firstCall.args).to.matchPattern([MutationTypes.GET_APPLICATION_REQUEST]);
        expect(dispatch.notCalled).to.equal(true);
        expect(application).to.equal(null);
    });
    it('should successfully start application request (not found)', async () => {
        const commit = sinon.spy();
        const dispatch = sinon.spy();
        const state = { model: new LicenseeUser({ id: 'test-user-id' }) };

        await actions.getApplicationRequestLicensee(
            { commit, dispatch, state },
            { applicationId: 'not-an-application-id' }
        );

        expect(commit.calledOnce).to.equal(true);
        expect(commit.firstCall.args).to.matchPattern([MutationTypes.GET_APPLICATION_REQUEST]);
        expect(dispatch.calledOnce).to.equal(true);
        expect(dispatch.firstCall.args[0]).to.equal('getApplicationFailureLicensee');
        expect(dispatch.firstCall.args[1]).to.be.an('error').with.property('message', 'not found');
    });
    it('should successfully start application request (not found, user changed before response)', async () => {
        const commit = sinon.spy();
        const dispatch = sinon.spy();
        const state = { model: new LicenseeUser({ id: 'test-user-id-1' }) };

        const request = actions.getApplicationRequestLicensee(
            { commit, dispatch, state },
            { applicationId: 'not-an-application-id' }
        );

        state.model = new LicenseeUser({ id: 'test-user-id-2' });

        await request;

        expect(commit.calledOnce).to.equal(true);
        expect(commit.firstCall.args).to.matchPattern([MutationTypes.GET_APPLICATION_REQUEST]);
        expect(dispatch.notCalled).to.equal(true);
    });
    it('should successfully start application success', () => {
        const commit = sinon.spy();
        const application = new Application();

        actions.getApplicationSuccessLicensee({ commit }, application);

        expect(commit.calledOnce).to.equal(true);
        expect(commit.firstCall.args).to.matchPattern([MutationTypes.GET_APPLICATION_SUCCESS, application]);
    });
    it('should successfully start application failure', () => {
        const commit = sinon.spy();
        const error = new Error();

        actions.getApplicationFailureLicensee({ commit }, error);

        expect(commit.calledOnce).to.equal(true);
        expect(commit.firstCall.args).to.matchPattern([MutationTypes.GET_APPLICATION_FAILURE, error]);
    });
    it('should successfully start create application request', async () => {
        const commit = sinon.spy();
        const dispatch = sinon.spy();
        const data = { types: [ApplicationType.APIT], licenseJurisdiction: 'co' };
        const state = { model: new LicenseeUser({ id: 'test-user-id' }) };

        const application = await actions.createApplicationRequestLicensee({ commit, dispatch, state }, { data });

        expect(commit.calledOnce).to.equal(true);
        expect(commit.firstCall.args).to.matchPattern([MutationTypes.CREATE_APPLICATION_REQUEST]);
        expect(dispatch.calledOnce).to.equal(true);
        expect(dispatch.firstCall.args[0]).to.equal('createApplicationSuccessLicensee');
        expect(application).to.be.an.instanceof(Application);
        expect(application.types).to.matchPattern([ApplicationType.APIT]);
        expect(application.status).to.equal(ApplicationStatus.STARTED);
    });
    it('should retain a created application in the mock API for later reads', async () => {
        const state = { model: new LicenseeUser({ id: 'test-user-id' }) };
        const data = { types: [ApplicationType.TAP], licenseJurisdiction: 'co' };

        const created = await actions.createApplicationRequestLicensee(
            { commit: sinon.spy(), dispatch: sinon.spy(), state },
            { data }
        );
        const fetched = await actions.getApplicationRequestLicensee(
            { commit: sinon.spy(), dispatch: sinon.spy(), state },
            { applicationId: created.id }
        );
        const { applications } = await mockDataApi.getAuthenticatedLicenseeApplications();

        mockDataApi.resetCreatedApplications();

        expect(fetched).to.be.an.instanceof(Application);
        expect(fetched.id).to.equal(created.id);
        expect(fetched).to.not.equal(created);
        expect(applications.some((application) => application.id === created.id)).to.equal(true);
    });
    it('should give mock applications created in the same millisecond unique retrievable IDs', async () => {
        const nowStub = sinon.stub(Date, 'now').returns(1700000000000);
        const [ first, second ] = await Promise.all([
            mockDataApi.createAuthenticatedLicenseeApplication({ types: [ApplicationType.APIT] }),
            mockDataApi.createAuthenticatedLicenseeApplication({ types: [ApplicationType.TAP] }),
        ]);
        const fetchedSecond = await mockDataApi.getAuthenticatedLicenseeApplication(second.id);

        nowStub.restore();
        mockDataApi.resetCreatedApplications();

        expect(first.id).to.not.equal(second.id);
        expect(fetchedSecond.id).to.equal(second.id);
        expect(fetchedSecond.types).to.matchPattern([ApplicationType.TAP]);
    });
    it('should successfully start create application request (intentional error)', async () => {
        const commit = sinon.spy();
        const dispatch = sinon.spy();
        const state = { model: new LicenseeUser({ id: 'test-user-id' }) };
        let thrownError;

        await actions.createApplicationRequestLicensee(
            { commit, dispatch, state },
            { data: { types: [] }}
        ).catch((err) => {
            thrownError = err;
        });

        expect(commit.calledOnce).to.equal(true);
        expect(commit.firstCall.args).to.matchPattern([MutationTypes.CREATE_APPLICATION_REQUEST]);
        expect(dispatch.calledOnce).to.equal(true);
        expect(dispatch.firstCall.args[0]).to.equal('createApplicationFailureLicensee');
        expect(thrownError).to.be.an('error').with.property('message', 'failed application create');
    });
    it('should successfully start create application request (user changed before response should return null & not dispatch mutation)', async () => {
        const commit = sinon.spy();
        const dispatch = sinon.spy();
        const state = { model: new LicenseeUser({ id: 'test-user-id-1' }) };
        const data = { types: [ApplicationType.APIT], licenseJurisdiction: 'co' };

        const request = actions.createApplicationRequestLicensee({ commit, dispatch, state }, { data });

        state.model = new LicenseeUser({ id: 'test-user-id-2' });

        const application = await request;

        expect(commit.calledOnce).to.equal(true);
        expect(commit.firstCall.args).to.matchPattern([MutationTypes.CREATE_APPLICATION_REQUEST]);
        expect(dispatch.notCalled).to.equal(true);
        expect(application).to.equal(null);
    });
    it('should successfully start create application request (user changed before error should return null & not dispatch mutation)', async () => {
        const commit = sinon.spy();
        const dispatch = sinon.spy();
        const state = { model: new LicenseeUser({ id: 'test-user-id-1' }) };

        const request = actions.createApplicationRequestLicensee({ commit, dispatch, state }, { data: { types: [] }});

        state.model = new LicenseeUser({ id: 'test-user-id-2' });

        const application = await request;

        expect(commit.calledOnce).to.equal(true);
        expect(dispatch.notCalled).to.equal(true);
        expect(application).to.equal(null);
    });
    it('should successfully start create application success', () => {
        const commit = sinon.spy();
        const application = new Application();

        actions.createApplicationSuccessLicensee({ commit }, application);

        expect(commit.calledOnce).to.equal(true);
        expect(commit.firstCall.args).to.matchPattern([MutationTypes.CREATE_APPLICATION_SUCCESS, application]);
    });
    it('should successfully start create application failure', () => {
        const commit = sinon.spy();
        const error = new Error();

        actions.createApplicationFailureLicensee({ commit }, error);

        expect(commit.calledOnce).to.equal(true);
        expect(commit.firstCall.args).to.matchPattern([MutationTypes.CREATE_APPLICATION_FAILURE, error]);
    });
    it('should successfully start update application request', async () => {
        const commit = sinon.spy();
        const dispatch = sinon.spy();
        const state = { model: new LicenseeUser({ id: 'test-user-id' }) };
        const data = { id: '2', personalInformation: { firstName: 'Updated' }};

        const application = await actions.updateApplicationRequestLicensee({ commit, dispatch, state }, { data });
        const fetched = await mockDataApi.getAuthenticatedLicenseeApplication('2');

        mockDataApi.resetCreatedApplications();

        expect(commit.calledOnce).to.equal(true);
        expect(commit.firstCall.args).to.matchPattern([MutationTypes.UPDATE_APPLICATION_REQUEST]);
        expect(dispatch.calledOnce).to.equal(true);
        expect(dispatch.firstCall.args).to.matchPattern(['updateApplicationSuccessLicensee', application]);
        expect(application).to.be.an.instanceof(Application);
        expect(application.personalInformation.firstName).to.equal('Updated');
        expect(application.personalInformation.lastName).to.equal('Applicant');
        expect(fetched.personalInformation.firstName).to.equal('Updated');
    });
    it('should successfully start submit application request (payment)', async () => {
        const commit = sinon.spy();
        const dispatch = sinon.spy();
        const state = { model: new LicenseeUser({ id: 'test-user-id' }) };
        const opaqueData = { dataDescriptor: 'test-descriptor', dataValue: 'test-value' };

        const application = await actions.submitApplicationRequestLicensee(
            { commit, dispatch, state },
            { applicationId: '7', requestId: 'request-1', opaqueData }
        );

        mockDataApi.resetCreatedApplications();

        expect(application).to.be.an.instanceof(Application);
        expect(application.status).to.equal(ApplicationStatus.STAFF_REVIEW);
        expect(application.submitted).to.be.a('string');
        expect(application.authorizationPayment).to.matchPattern({
            amount: '100.00',
            paidTypes: ['apit'],
            compensatedTypes: ['tap'],
            paidAt: application.submitted,
            transactionId: _.isString,
        });
        expect(application.personalInformation.firstName).to.equal('Test');
    });
    it('should successfully start resubmit application request', async () => {
        const commit = sinon.spy();
        const dispatch = sinon.spy();
        const state = { model: new LicenseeUser({ id: 'test-user-id' }) };

        await actions.updateApplicationRequestLicensee(
            { commit, dispatch, state },
            {
                data: {
                    id: '4',
                    personalInformation: { firstName: 'Updated' },
                },
            }
        );

        const application = await actions.resubmitApplicationRequestLicensee(
            { commit, dispatch, state },
            { applicationId: '4', requestId: 'request-2' }
        );

        mockDataApi.resetCreatedApplications();

        expect(application).to.be.an.instanceof(Application);
        expect(application.status).to.equal(ApplicationStatus.FIRST_REVIEW);
    });
    it('should successfully start update application request (intentional error)', async () => {
        const commit = sinon.spy();
        const dispatch = sinon.spy();
        const state = { model: new LicenseeUser({ id: 'test-user-id' }) };
        let thrownError;

        await actions.updateApplicationRequestLicensee(
            { commit, dispatch, state },
            { data: { id: 'not-a-real-application' }}
        ).catch((err) => {
            thrownError = err;
        });

        expect(commit.firstCall.args).to.matchPattern([MutationTypes.UPDATE_APPLICATION_REQUEST]);
        expect(dispatch.calledOnce).to.equal(true);
        expect(dispatch.firstCall.args[0]).to.equal('updateApplicationFailureLicensee');
        expect(thrownError).to.be.an('error').with.property('message', 'failed application update');
    });
    it('should successfully start update application request (user changed before response should return null & not dispatch mutation)', async () => {
        const commit = sinon.spy();
        const dispatch = sinon.spy();
        const state = { model: new LicenseeUser({ id: 'test-user-id-1' }) };
        const request = actions.updateApplicationRequestLicensee(
            { commit, dispatch, state },
            { data: { id: '2', personalInformation: { firstName: 'Updated' }}}
        );

        state.model = new LicenseeUser({ id: 'test-user-id-2' });

        const application = await request;

        mockDataApi.resetCreatedApplications();

        expect(dispatch.notCalled).to.equal(true);
        expect(application).to.equal(null);
    });
    it('should successfully start update application success', () => {
        const commit = sinon.spy();
        const application = new Application();

        actions.updateApplicationSuccessLicensee({ commit }, application);

        expect(commit.calledOnce).to.equal(true);
        expect(commit.firstCall.args).to.matchPattern([MutationTypes.UPDATE_APPLICATION_SUCCESS, application]);
    });
    it('should successfully start update application failure', () => {
        const commit = sinon.spy();
        const error = new Error();

        actions.updateApplicationFailureLicensee({ commit }, error);

        expect(commit.calledOnce).to.equal(true);
        expect(commit.firstCall.args).to.matchPattern([MutationTypes.UPDATE_APPLICATION_FAILURE, error]);
    });
    it('should successfully start upload application documents request', async () => {
        const commit = sinon.spy();
        const dispatch = sinon.spy();
        const files = [
            new File(['one'], 'one.pdf', { type: 'application/pdf' }),
            new File(['two!'], 'two.png', { type: 'image/png' }),
        ];

        const result = await actions.uploadApplicationDocumentsRequest(
            { commit, dispatch },
            { applicationId: '2', section: 'conductHistory', files }
        );

        mockDataApi.resetCreatedApplications();

        expect(commit.calledOnce).to.equal(true);
        expect(commit.firstCall.args).to.matchPattern([MutationTypes.UPLOAD_APPLICATION_DOCUMENTS_REQUEST]);
        expect(dispatch.calledOnce).to.equal(true);
        expect(dispatch.firstCall.args[0]).to.equal('uploadApplicationDocumentsSuccess');
        expect(result.error).to.equal(null);
        expect(result.failedFiles).to.matchPattern([]);
        expect(result.uploadedFiles).to.matchPattern([
            {
                documentId: _.isString,
                filename: 'one.pdf',
                s3Key: _.isString,
                sizeBytes: 3,
            },
            {
                documentId: _.isString,
                filename: 'two.png',
                s3Key: _.isString,
                sizeBytes: 4,
            },
        ]);
        expect(result.outcomes.map((outcome) => outcome.status)).to.matchPattern(['fulfilled', 'fulfilled']);
    });
    it('should settle every upload in a batch, retain successes, and clean up failed S3 uploads', async () => {
        const commit = sinon.spy();
        const dispatch = sinon.spy();
        const intentSpy = sinon.spy(mockDataApi, 'postUploadApplicationDocumentIntent');
        const uploadStub = sinon.stub(mockDataApi, 'postUploadApplicationDocument');
        const deleteSpy = sinon.spy(mockDataApi, 'deleteApplicationDocument');
        const goodFile = new File(['one'], 'one.pdf', { type: 'application/pdf' });
        const badFile = new File(['two'], 'two.pdf', { type: 'application/pdf' });

        uploadStub.onFirstCall().resolves({ status: 204 });
        uploadStub.onSecondCall().resolves({ status: 500 });

        const result = await actions.uploadApplicationDocumentsRequest(
            { commit, dispatch },
            {
                applicationId: '2',
                section: 'homeState',
                applicationType: ApplicationType.APIT,
                files: [goodFile, badFile],
            }
        );

        intentSpy.restore();
        uploadStub.restore();
        deleteSpy.restore();
        mockDataApi.resetCreatedApplications();

        expect(intentSpy.calledOnceWith('2', {
            section: 'homeState',
            applicationType: ApplicationType.APIT,
            fileNames: ['one.pdf', 'two.pdf'],
        })).to.equal(true);
        expect(deleteSpy.calledOnce).to.equal(true);
        expect(dispatch.calledOnce).to.equal(true);
        expect(dispatch.firstCall.args[0]).to.equal('uploadApplicationDocumentsFailure');
        expect(result.uploadedFiles).to.matchPattern([{
            documentId: _.isString,
            filename: 'one.pdf',
            s3Key: _.isString,
            sizeBytes: 3,
        }]);
        expect(result.failedFiles).to.deep.equal([badFile]);
        expect(result.outcomes.map((outcome) => outcome.status)).to.matchPattern(['fulfilled', 'rejected']);
        expect(result.error).to.be.an('error').with.property('message', 'Document Upload Failed');
    });
    it('should return rejected outcomes when upload fields are missing or intent fails', async () => {
        const commit = sinon.spy();
        const dispatch = sinon.spy();
        const file = new File(['one'], 'one.pdf', { type: 'application/pdf' });
        const intentStub = sinon.stub(mockDataApi, 'postUploadApplicationDocumentIntent');

        intentStub.onFirstCall().resolves({});
        intentStub.onSecondCall().rejects(new Error('Intent failed'));

        const missingFieldsResult = await actions.uploadApplicationDocumentsRequest(
            { commit, dispatch },
            {
                applicationId: '2',
                section: 'conductHistory',
                files: [file],
            }
        );
        const intentErrorResult = await actions.uploadApplicationDocumentsRequest(
            { commit, dispatch },
            {
                applicationId: '2',
                section: 'conductHistory',
                files: [file],
            }
        );

        intentStub.restore();

        expect(dispatch.firstCall.args[0]).to.equal('uploadApplicationDocumentsFailure');
        expect(missingFieldsResult.uploadedFiles).to.matchPattern([]);
        expect(missingFieldsResult.failedFiles).to.deep.equal([file]);
        expect(missingFieldsResult.error).to.be.an('error').with.property('message', 'Missing fields for Document upload');
        expect(intentErrorResult.uploadedFiles).to.matchPattern([]);
        expect(intentErrorResult.failedFiles).to.deep.equal([file]);
        expect(intentErrorResult.error).to.be.an('error').with.property('message', 'Intent failed');
    });
    it('should successfully delete an application document', async () => {
        const commit = sinon.spy();
        const dispatch = sinon.spy();
        const state = { model: new LicenseeUser({ id: 'test-user-id' }) };

        const application = await actions.deleteApplicationDocumentRequest(
            { commit, dispatch, state },
            { applicationId: '2', documentId: 'doc-conduct-1' }
        );

        mockDataApi.resetCreatedApplications();

        expect(commit.calledOnce).to.equal(true);
        expect(commit.firstCall.args).to.matchPattern([MutationTypes.UPDATE_APPLICATION_REQUEST]);
        expect(dispatch.calledOnce).to.equal(true);
        expect(dispatch.firstCall.args).to.matchPattern(['updateApplicationSuccessLicensee', application]);
        expect(application).to.be.an.instanceof(Application);
        expect(application.conductHistory.documents).to.matchPattern([]);
    });
    it('should handle delete application document errors and user changes', async () => {
        const commit = sinon.spy();
        const dispatch = sinon.spy();
        const state = { model: new LicenseeUser({ id: 'test-user-id-1' }) };
        let thrownError;

        await actions.deleteApplicationDocumentRequest(
            { commit, dispatch, state },
            { applicationId: 'missing-app', documentId: 'doc-1' }
        ).catch((err) => {
            thrownError = err;
        });

        expect(dispatch.firstCall.args[0]).to.equal('updateApplicationFailureLicensee');
        expect(thrownError).to.be.an('error');

        const staleDispatch = sinon.spy();
        const staleRequest = actions.deleteApplicationDocumentRequest(
            { commit, dispatch: staleDispatch, state },
            { applicationId: '2', documentId: 'doc-conduct-1' }
        );

        state.model = new LicenseeUser({ id: 'test-user-id-2' });

        const staleResult = await staleRequest;

        mockDataApi.resetCreatedApplications();

        expect(staleDispatch.notCalled).to.equal(true);
        expect(staleResult).to.equal(null);

        const staleErrorDispatch = sinon.spy();
        const staleErrorRequest = actions.deleteApplicationDocumentRequest(
            { commit, dispatch: staleErrorDispatch, state },
            { applicationId: 'missing-app', documentId: 'doc-1' }
        );

        state.model = new LicenseeUser({ id: 'test-user-id-3' });

        const staleErrorResult = await staleErrorRequest;

        expect(staleErrorDispatch.notCalled).to.equal(true);
        expect(staleErrorResult).to.equal(null);
    });
    it('should successfully start upload application documents success', () => {
        const commit = sinon.spy();

        actions.uploadApplicationDocumentsSuccess({ commit });

        expect(commit.calledOnce).to.equal(true);
        expect(commit.firstCall.args).to.matchPattern([MutationTypes.UPLOAD_APPLICATION_DOCUMENTS_SUCCESS]);
    });
    it('should successfully start upload application documents failure', () => {
        const commit = sinon.spy();
        const error = new Error();

        actions.uploadApplicationDocumentsFailure({ commit }, error);

        expect(commit.calledOnce).to.equal(true);
        expect(commit.firstCall.args).to.matchPattern([MutationTypes.UPLOAD_APPLICATION_DOCUMENTS_FAILURE, error]);
    });
    it('should successfully start application config request', async () => {
        const commit = sinon.spy();
        const dispatch = sinon.spy();

        const applicationConfig = await actions.getApplicationConfigRequest(
            { commit, dispatch },
            { compact: CompactType.PSYPACT }
        );

        expect(commit.calledOnce).to.equal(true);
        expect(commit.firstCall.args).to.matchPattern([MutationTypes.GET_APPLICATION_CONFIG_REQUEST]);
        expect(dispatch.calledOnce).to.equal(true);
        expect(dispatch.firstCall.args[0]).to.equal('getApplicationConfigSuccess');
        expect(applicationConfig).to.be.an.instanceof(ApplicationConfig);
        expect(applicationConfig.compactType).to.equal(CompactType.PSYPACT);
        expect(applicationConfig.totalFeeForTypes([ApplicationType.APIT, ApplicationType.TAP])).to.equal(150);
    });
    it('should successfully start application config success', () => {
        const commit = sinon.spy();
        const applicationConfig = new ApplicationConfig();

        actions.getApplicationConfigSuccess({ commit }, applicationConfig);

        expect(commit.calledOnce).to.equal(true);
        expect(commit.firstCall.args).to.matchPattern([
            MutationTypes.GET_APPLICATION_CONFIG_SUCCESS,
            applicationConfig,
        ]);
    });
    it('should successfully start application config failure', () => {
        const commit = sinon.spy();
        const error = new Error();

        actions.getApplicationConfigFailure({ commit }, error);

        expect(commit.calledOnce).to.equal(true);
        expect(commit.firstCall.args).to.matchPattern([MutationTypes.GET_APPLICATION_CONFIG_FAILURE, error]);
    });
});
describe('User Store Getters', async () => {
    it('should successfully get state', async () => {
        const state = {};
        const prevLastKey = getters.state(state);

        expect(prevLastKey).to.matchPattern(state);
    });
    it('should successfully get current compact', async () => {
        const state = { currentCompact: CompactType.ASLP };
        const compact = getters.currentCompact(state);

        expect(compact).to.equal(CompactType.ASLP);
    });
    it('should successfully get the next needed purchase flow step)', async () => {
        const state = {
            purchase: new PurchaseFlowState({
                steps: [
                    new PurchaseFlowStep({
                        stepNum: 0
                    }),
                    new PurchaseFlowStep({
                        stepNum: 4
                    })
                ]
            })
        };

        const nextStep = getters.getNextNeededPurchaseFlowStep(state)();

        expect(nextStep).to.equal(1);
    });
    it('should successfully get the saved license by Id', async () => {
        const state = {
            purchase: new PurchaseFlowState({
                steps: [
                    new PurchaseFlowStep({
                        stepNum: 0,
                        licenseSelected: 'license-1'
                    }),
                ],
            }),
            model: new LicenseeUser({
                licensee: new Licensee({
                    licenses: [
                        new License({
                            id: 'license-1',
                            issueState: new State({ abbrev: 'co' }),
                            mailingAddress: new Address({
                                street1: 'test-street1',
                                street2: 'test-street2',
                                city: 'test-city',
                                state: 'co',
                                zip: 'test-zip'
                            }),
                            licenseNumber: '1',
                            status: 'active'
                        }),
                        new License({
                            id: 'license-2',
                            issueState: new State({ abbrev: 'co' }),
                            mailingAddress: new Address({
                                street1: 'test-street1',
                                street2: 'test-street2',
                                city: 'test-city',
                                state: 'co',
                                zip: 'test-zip'
                            }),
                            licenseNumber: '2',
                            status: 'inactive'
                        }),
                        new License(),
                    ],
                })
            })
        };

        const licenseSelected = getters.getLicenseSelected(state)();

        expect(licenseSelected.licenseNumber).to.equal('1');
    });
    it('should successfully get the user privilege by Id', async () => {
        const state = {
            model: new LicenseeUser({
                licensee: new Licensee({
                    privileges: [
                        new License({
                            id: 'license-1',
                            issueState: new State({ abbrev: 'co' }),
                            mailingAddress: new Address({
                                street1: 'test-street1',
                                street2: 'test-street2',
                                city: 'test-city',
                                state: 'co',
                                zip: 'test-zip'
                            }),
                            licenseNumber: '1',
                            status: 'active'
                        }),
                        new License({
                            id: 'license-2',
                            issueState: new State({ abbrev: 'mi' }),
                            mailingAddress: new Address({
                                street1: 'test-street1',
                                street2: 'test-street2',
                                city: 'test-city',
                                state: 'co',
                                zip: 'test-zip'
                            }),
                            status: 'inactive'
                        }),
                        new License(),
                    ],
                })
            })
        };

        const licenseSelected = getters.getUserPrivilegeById(state)('license-2');

        expect(licenseSelected.id).to.equal('license-2');
    });
    it('should not successfully get the user privilege by Id', async () => {
        const state = {
            model: new LicenseeUser({
                licensee: new Licensee({
                    privileges: [
                        new License({
                            id: 'license-1',
                            issueState: new State({ abbrev: 'co' }),
                            mailingAddress: new Address({
                                street1: 'test-street1',
                                street2: 'test-street2',
                                city: 'test-city',
                                state: 'co',
                                zip: 'test-zip'
                            }),
                            licenseNumber: '1',
                            status: 'active'
                        }),
                        new License({
                            id: 'license-2',
                            issueState: new State({ abbrev: 'mi' }),
                            mailingAddress: new Address({
                                street1: 'test-street1',
                                street2: 'test-street2',
                                city: 'test-city',
                                state: 'co',
                                zip: 'test-zip'
                            }),
                            status: 'inactive'
                        }),
                        new License(),
                    ],
                })
            })
        };

        const licenseSelected = getters.getUserPrivilegeById(state)('license-3');

        expect(licenseSelected).to.equal(null);
    });
});
