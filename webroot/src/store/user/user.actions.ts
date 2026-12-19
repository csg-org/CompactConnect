//
//  user.actions.ts
//  InspiringApps modules
//
//  Created by InspiringApps on 4/12/20.
//

import { dataApi } from '@network/data.api';
import { getAppModeForCompact } from '@utils/compactConfig';
import {
    authStorage,
    AuthTypes,
    tokens,
    AUTH_TYPE,
    autoLogoutConfig,
    getCognitoConfig
} from '@utils/auth';
import localStorage from '@store/local.storage';
import { Compact } from '@models/Compact/Compact.model';
import { ApplicationFile } from '@models/Application/Application.model';
import { PurchaseFlowStep } from '@/models/PurchaseFlowStep/PurchaseFlowStep.model';
import moment from 'moment';
import axios from 'axios';
import { MutationTypes } from './user.mutations';

export interface ApplicationDocumentUploadOutcome {
    file: File;
    status: 'fulfilled' | 'rejected';
    document?: ApplicationFile;
    error?: Error;
}

export interface ApplicationDocumentUploadBatchResult {
    uploadedFiles: Array<ApplicationFile>;
    failedFiles: Array<File>;
    outcomes: Array<ApplicationDocumentUploadOutcome>;
    error: Error | null;
}

export default {
    // ========================================================================
    // =                       GENERAL USER ACTIONS                           =
    // =                                                                      =
    // = These are higher-level actions that commit the store mutations.      =
    // = These actions might dispatch more specific actions.                  =
    // ========================================================================
    // LOGIN
    loginRequest: ({ commit }) => {
        commit(MutationTypes.LOGIN_REQUEST);
    },
    loginSuccess: async ({ commit }, authType) => {
        commit(MutationTypes.LOGIN_SUCCESS, authType);
    },
    loginFailure: async ({ commit }, error: Error) => {
        commit(MutationTypes.LOGIN_FAILURE, error);
    },
    // LOGOUT
    logoutRequest: ({ commit, dispatch }, authType) => {
        dispatch('clearSessionStores');
        let tokenType = AuthTypes.STAFF;

        if (authType === AuthTypes.LICENSEE) {
            tokenType = authType;
        }
        dispatch('clearAuthToken', tokenType);
        commit(MutationTypes.LOGOUT_REQUEST);
        dispatch('logoutSuccess');
    },
    logoutSuccess: ({ commit }) => {
        commit(MutationTypes.LOGOUT_SUCCESS);
    },
    logoutFailure: ({ commit }, error: Error) => {
        commit(MutationTypes.LOGOUT_FAILURE, error);
    },
    // CREATE LICENSEE ACCOUNT
    createLicenseeAccountRequest: async ({ commit, dispatch }, { compact, data }: any) => {
        commit(MutationTypes.CREATE_LICENSEE_ACCOUNT_REQUEST);
        return dataApi.createLicenseeAccount(compact, data).then((response) => {
            dispatch('createLicenseeAccountSuccess');

            return response;
        }).catch((error) => {
            dispatch('createLicenseeAccountFailure', error);

            throw error;
        });
    },
    createLicenseeAccountSuccess: ({ commit }) => {
        commit(MutationTypes.CREATE_LICENSEE_ACCOUNT_SUCCESS);
    },
    createLicenseeAccountFailure: ({ commit }, error: Error) => {
        commit(MutationTypes.CREATE_LICENSEE_ACCOUNT_FAILURE, error);
    },
    // CREATE LICENSEE ACCOUNT (PSYPACT)
    createLicenseeAccountPsypactRequest: async ({ commit, dispatch }, { data }: any) => {
        commit(MutationTypes.CREATE_LICENSEE_ACCOUNT_REQUEST);
        return dataApi.createLicenseeAccountPsypact(data).then((response) => {
            dispatch('createLicenseeAccountPsypactSuccess');

            return response;
        }).catch((error) => {
            dispatch('createLicenseeAccountPsypactFailure', error);

            throw error;
        });
    },
    createLicenseeAccountPsypactSuccess: ({ commit }) => {
        commit(MutationTypes.CREATE_LICENSEE_ACCOUNT_SUCCESS);
    },
    createLicenseeAccountPsypactFailure: ({ commit }, error: Error) => {
        commit(MutationTypes.CREATE_LICENSEE_ACCOUNT_FAILURE, error);
    },
    // GET STAFF ACCOUNT
    getStaffAccountRequest: async ({ commit, dispatch }) => {
        commit(MutationTypes.GET_ACCOUNT_REQUEST);
        return dataApi.getAuthenticatedStaffUser().then((account) => {
            dispatch('getAccountSuccess', account);

            return account;
        }).catch((error) => {
            dispatch('getAccountFailure', error);
        });
    },
    // GET LICENSEE ACCOUNT
    getLicenseeAccountRequest: async ({ commit, dispatch }) => {
        commit(MutationTypes.GET_ACCOUNT_REQUEST);
        return dataApi.getAuthenticatedLicenseeUser().then((account) => {
            dispatch('getAccountSuccess', account);

            return account;
        }).catch((error) => {
            dispatch('getAccountFailure', error);
        });
    },
    // GET ACCOUNT SUCCESS / FAIL HANDLERS
    getAccountSuccess: ({ commit, dispatch }, account) => {
        commit(MutationTypes.GET_ACCOUNT_SUCCESS, account);
        if (account) {
            dispatch('setStoreUser', account);
        }
    },
    getAccountFailure: ({ commit }, error: Error) => {
        commit(MutationTypes.GET_ACCOUNT_FAILURE, error);
    },
    // GET LICENSEE PRIVILEGE HISTORY
    getPrivilegeHistoryRequestLicensee: async ({ commit, dispatch }, { jurisdiction, licenseTypeAbbrev }) => {
        commit(MutationTypes.GET_PRIVILEGE_HISTORY_REQUEST);
        return dataApi.getPrivilegeHistoryLicensee(jurisdiction, licenseTypeAbbrev).then((history) => {
            dispatch('getPrivilegeHistorySuccessLicensee', history);

            return history;
        }).catch((error) => {
            dispatch('getPrivilegeHistoryFailureLicensee', error);
        });
    },
    // GET LICENSEE PRIVILEGE HISTORY SUCCESS / FAIL HANDLERS
    getPrivilegeHistorySuccessLicensee: ({ commit }, history) => {
        commit(MutationTypes.GET_PRIVILEGE_HISTORY_SUCCESS, { history });
    },
    getPrivilegeHistoryFailureLicensee: ({ commit }, error: Error) => {
        commit(MutationTypes.GET_PRIVILEGE_HISTORY_FAILURE, error);
    },
    // GET LICENSEE APPLICATIONS
    getApplicationsRequestLicensee: async ({ commit, dispatch, state }) => {
        const requestUserId = state.model?.id;

        commit(MutationTypes.GET_APPLICATIONS_REQUEST);
        return dataApi.getAuthenticatedLicenseeApplications().then(({ applications }) => {
            if (state.model?.id !== requestUserId) {
                return null;
            }

            dispatch('getApplicationsSuccessLicensee', applications);

            return applications;
        }).catch((error) => {
            if (state.model?.id === requestUserId) {
                dispatch('getApplicationsFailureLicensee', error);
            }
        });
    },
    // GET LICENSEE APPLICATIONS SUCCESS / FAIL HANDLERS
    getApplicationsSuccessLicensee: ({ commit }, applications) => {
        commit(MutationTypes.GET_APPLICATIONS_SUCCESS, applications);
    },
    getApplicationsFailureLicensee: ({ commit }, error: Error) => {
        commit(MutationTypes.GET_APPLICATIONS_FAILURE, error);
    },
    // GET LICENSEE APPLICATION
    getApplicationRequestLicensee: async ({ commit, dispatch, state }, { applicationId }) => {
        const requestUserId = state.model?.id;

        commit(MutationTypes.GET_APPLICATION_REQUEST);
        return dataApi.getAuthenticatedLicenseeApplication(applicationId).then((application) => {
            if (state.model?.id !== requestUserId) {
                return null;
            }

            dispatch('getApplicationSuccessLicensee', application);

            return application;
        }).catch((error) => {
            if (state.model?.id === requestUserId) {
                dispatch('getApplicationFailureLicensee', error);
            }
        });
    },
    // GET LICENSEE APPLICATION SUCCESS / FAIL HANDLERS
    getApplicationSuccessLicensee: ({ commit }, application) => {
        commit(MutationTypes.GET_APPLICATION_SUCCESS, application);
    },
    getApplicationFailureLicensee: ({ commit }, error: Error) => {
        commit(MutationTypes.GET_APPLICATION_FAILURE, error);
    },
    // CREATE LICENSEE APPLICATION
    createApplicationRequestLicensee: async ({ commit, dispatch, state }, { data }) => {
        const requestUserId = state.model?.id;

        commit(MutationTypes.CREATE_APPLICATION_REQUEST);
        return dataApi.createAuthenticatedLicenseeApplication(data).then((application) => {
            const isRequestUserCurrent = state.model?.id === requestUserId;

            if (isRequestUserCurrent) {
                dispatch('createApplicationSuccessLicensee', application);
            }

            return (isRequestUserCurrent) ? application : null;
        }).catch((error) => {
            if (state.model?.id === requestUserId) {
                dispatch('createApplicationFailureLicensee', error);

                throw error;
            }

            return null;
        });
    },
    createApplicationSuccessLicensee: ({ commit }, application) => {
        commit(MutationTypes.CREATE_APPLICATION_SUCCESS, application);
    },
    createApplicationFailureLicensee: ({ commit }, error: Error) => {
        commit(MutationTypes.CREATE_APPLICATION_FAILURE, error);
    },
    // UPDATE LICENSEE APPLICATION
    updateApplicationRequestLicensee: async ({ commit, dispatch, state }, { data }) => {
        const requestUserId = state.model?.id;

        commit(MutationTypes.UPDATE_APPLICATION_REQUEST);
        return dataApi.updateAuthenticatedLicenseeApplication(data).then((application) => {
            const isRequestUserCurrent = state.model?.id === requestUserId;

            if (isRequestUserCurrent) {
                dispatch('updateApplicationSuccessLicensee', application);
            }

            return (isRequestUserCurrent) ? application : null;
        }).catch((error) => {
            if (state.model?.id === requestUserId) {
                dispatch('updateApplicationFailureLicensee', error);

                throw error;
            }

            return null;
        });
    },
    updateApplicationSuccessLicensee: ({ commit }, application) => {
        commit(MutationTypes.UPDATE_APPLICATION_SUCCESS, application);
    },
    updateApplicationFailureLicensee: ({ commit }, error: Error) => {
        commit(MutationTypes.UPDATE_APPLICATION_FAILURE, error);
    },
    // SUBMIT LICENSEE APPLICATION (PAYMENT)
    submitApplicationRequestLicensee: async ({ commit, dispatch, state }, { applicationId, requestId, opaqueData }) => {
        const requestUserId = state.model?.id;

        commit(MutationTypes.UPDATE_APPLICATION_REQUEST);
        return dataApi.submitAuthenticatedLicenseeApplication(applicationId, { requestId, opaqueData })
            .then((application) => {
                const isRequestUserCurrent = state.model?.id === requestUserId;

                if (isRequestUserCurrent) {
                    dispatch('updateApplicationSuccessLicensee', application);
                }

                return (isRequestUserCurrent) ? application : null;
            }).catch((error) => {
                if (state.model?.id === requestUserId) {
                    dispatch('updateApplicationFailureLicensee', error);

                    throw error;
                }

                return null;
            });
    },
    // RESUBMIT LICENSEE APPLICATION
    resubmitApplicationRequestLicensee: async ({ commit, dispatch, state }, { applicationId, requestId }) => {
        const requestUserId = state.model?.id;

        commit(MutationTypes.UPDATE_APPLICATION_REQUEST);
        return dataApi.resubmitAuthenticatedLicenseeApplication(applicationId, requestId).then((application) => {
            const isRequestUserCurrent = state.model?.id === requestUserId;

            if (isRequestUserCurrent) {
                dispatch('updateApplicationSuccessLicensee', application);
            }

            return (isRequestUserCurrent) ? application : null;
        }).catch((error) => {
            if (state.model?.id === requestUserId) {
                dispatch('updateApplicationFailureLicensee', error);

                throw error;
            }

            return null;
        });
    },
    // UPLOAD LICENSEE APPLICATION DOCUMENTS
    uploadApplicationDocumentsRequest: async (
        { commit, dispatch },
        {
            applicationId,
            section,
            applicationType,
            files = [],
        }
    ) => {
        commit(MutationTypes.UPLOAD_APPLICATION_DOCUMENTS_REQUEST);

        const fileNames = files.map((file: File) => file.name);
        const intentRequest: any = {
            section,
            fileNames,
        };

        if (applicationType) {
            intentRequest.applicationType = applicationType;
        }

        return dataApi.postUploadApplicationDocumentIntent(applicationId, intentRequest).then(async (intent) => {
            const documents = intent?.documents || [];
            const settledResults = await Promise.allSettled(files.map(async (file: File, index: number) => {
                const { documentId, s3Key, upload } = documents[index] || {};
                const { url: postUrl, fields: uploadFields } = upload || {};

                if (!postUrl || !uploadFields) {
                    throw new Error('Missing fields for Document upload');
                }

                try {
                    const uploadServerResponse = await dataApi.postUploadApplicationDocument(
                        postUrl,
                        { ...uploadFields },
                        file
                    );

                    if (uploadServerResponse?.status !== 204) {
                        throw new Error('Document Upload Failed');
                    }

                    return {
                        documentId,
                        filename: file.name,
                        s3Key: s3Key || uploadFields.key,
                        sizeBytes: file.size,
                    } as ApplicationFile;
                } catch (uploadError) {
                    if (documentId) {
                        // Best-effort cleanup since POST /documents already stored the S3 key on the section
                        await dataApi.deleteApplicationDocument(applicationId, documentId).catch(() => null);
                    }

                    throw uploadError;
                }
            }));
            const uploadedFiles: Array<ApplicationFile> = [];
            const failedFiles: Array<File> = [];
            const outcomes: Array<ApplicationDocumentUploadOutcome> = [];
            let firstError: Error | null = null;

            settledResults.forEach((result, index) => {
                const file = files[index];

                if (result.status === 'fulfilled') {
                    uploadedFiles.push(result.value);
                    outcomes.push({
                        file,
                        status: 'fulfilled',
                        document: result.value,
                    });
                } else {
                    const reason = (result.reason instanceof Error)
                        ? result.reason
                        : new Error(String(result.reason || 'Document Upload Failed'));

                    failedFiles.push(file);
                    if (!firstError) {
                        firstError = reason;
                    }
                    outcomes.push({
                        file,
                        status: 'rejected',
                        error: reason,
                    });
                }
            });

            if (failedFiles.length) {
                dispatch('uploadApplicationDocumentsFailure', firstError);
            } else {
                dispatch('uploadApplicationDocumentsSuccess');
            }

            return {
                uploadedFiles,
                failedFiles,
                outcomes,
                error: firstError,
            } as ApplicationDocumentUploadBatchResult;
        }).catch((error) => {
            dispatch('uploadApplicationDocumentsFailure', error);

            return {
                uploadedFiles: [],
                failedFiles: [...files],
                outcomes: files.map((file: File) => ({
                    file,
                    status: 'rejected' as const,
                    error,
                })),
                error,
            } as ApplicationDocumentUploadBatchResult;
        });
    },
    uploadApplicationDocumentsSuccess: ({ commit }) => {
        commit(MutationTypes.UPLOAD_APPLICATION_DOCUMENTS_SUCCESS);
    },
    uploadApplicationDocumentsFailure: ({ commit }, error: Error) => {
        commit(MutationTypes.UPLOAD_APPLICATION_DOCUMENTS_FAILURE, error);
    },
    // DELETE LICENSEE APPLICATION DOCUMENT
    deleteApplicationDocumentRequest: async ({ commit, dispatch, state }, { applicationId, documentId }) => {
        const requestUserId = state.model?.id;

        commit(MutationTypes.UPDATE_APPLICATION_REQUEST);
        return dataApi.deleteApplicationDocument(applicationId, documentId).then((application) => {
            const isRequestUserCurrent = state.model?.id === requestUserId;

            if (isRequestUserCurrent) {
                dispatch('updateApplicationSuccessLicensee', application);
            }

            return (isRequestUserCurrent) ? application : null;
        }).catch((error) => {
            if (state.model?.id === requestUserId) {
                dispatch('updateApplicationFailureLicensee', error);

                throw error;
            }

            return null;
        });
    },
    // GET APPLICATION CONFIG
    getApplicationConfigRequest: async ({ commit, dispatch }, { compact }) => {
        commit(MutationTypes.GET_APPLICATION_CONFIG_REQUEST);
        return dataApi.getApplicationConfig(compact).then((applicationConfig) => {
            dispatch('getApplicationConfigSuccess', applicationConfig);

            return applicationConfig;
        }).catch((error) => {
            dispatch('getApplicationConfigFailure', error);
        });
    },
    getApplicationConfigSuccess: ({ commit }, applicationConfig) => {
        commit(MutationTypes.GET_APPLICATION_CONFIG_SUCCESS, applicationConfig);
    },
    getApplicationConfigFailure: ({ commit }, error: Error) => {
        commit(MutationTypes.GET_APPLICATION_CONFIG_FAILURE, error);
    },
    // GET COMPACT STATES FOR USER
    getCompactStatesRequest: async ({ commit, dispatch, state }, { compact }) => {
        commit(MutationTypes.GET_COMPACT_STATES_REQUEST);

        const apiRequest = (state.isLoggedInAsStaff) ? dataApi.getCompactStates : dataApi.getCompactStatesPublic;

        return apiRequest(compact).then((states) => {
            dispatch('getCompactStatesSuccess', states);

            return states;
        }).catch((error) => {
            dispatch('getCompactStatesFailure', error);
        });
    },
    getCompactStatesSuccess: ({ commit }, states) => {
        commit(MutationTypes.GET_COMPACT_STATES_SUCCESS, states);
    },
    getCompactStatesFailure: ({ commit }, error: Error) => {
        commit(MutationTypes.GET_COMPACT_STATES_FAILURE, error);
    },
    // GET COMPACT STATES FOR REGISTRATION
    getCompactStatesForRegistrationRequest: async ({ commit, dispatch }) => {
        commit(MutationTypes.GET_COMPACT_STATES_FOR_REGISTRATION_REQUEST);

        return dataApi.getCompactStatesForRegistrationPublic().then((compacts) => {
            dispatch('getCompactStatesForRegistrationSuccess', compacts);

            return compacts;
        }).catch((error) => {
            dispatch('getCompactStatesForRegistrationFailure', error);
            throw error;
        });
    },
    getCompactStatesForRegistrationSuccess: ({ commit }, states) => {
        commit(MutationTypes.GET_COMPACT_STATES_FOR_REGISTRATION_SUCCESS, states);
    },
    getCompactStatesForRegistrationFailure: ({ commit }, error: Error) => {
        commit(MutationTypes.GET_COMPACT_STATES_FOR_REGISTRATION_FAILURE, error);
    },
    // SET THE STORE STATE
    setCurrentCompact: async ({ commit, dispatch }, compact: Compact | null) => {
        commit(MutationTypes.STORE_UPDATE_CURRENT_COMPACT, compact);

        if (compact?.type) {
            // Set the AppMode based on compact
            dispatch('setAppMode', getAppModeForCompact(compact.type), { root: true });

            // Fetch the states for the compact
            await dispatch('getCompactStatesRequest', { compact: compact.type });
        }
    },
    setStoreUser: ({ commit }, user) => {
        commit(MutationTypes.STORE_UPDATE_USER, user);
    },
    resetStoreUser: ({ commit, dispatch }) => {
        dispatch('clearAutoLogoutTimeout');
        commit(MutationTypes.STORE_RESET_USER);
    },
    updateAuthTokens: ({ dispatch }, { tokenResponse, authType }) => {
        dispatch('clearAllNonAccessTokens');
        dispatch('storeAuthTokens', { tokenResponse, authType });
    },
    storeAuthTokens: ({ dispatch }, { tokenResponse, authType }) => {
        const {
            access_token: accessToken,
            token_type: tokenType,
            expires_in: expiresIn,
            id_token: idToken,
            refresh_token: refreshToken,
        } = tokenResponse || {};

        authStorage.setItem(AUTH_TYPE, authType);

        if (accessToken) {
            authStorage.setItem(tokens[authType].AUTH_TOKEN, accessToken);
        }

        if (tokenType) {
            authStorage.setItem(tokens[authType].AUTH_TOKEN_TYPE, tokenType);
        }

        if (refreshToken) {
            authStorage.setItem(tokens[authType].REFRESH_TOKEN, refreshToken);
        }

        if (expiresIn) {
            const expiry = moment().add(expiresIn, 'seconds').format('YYYY-MM-DD:HH:mm:ss');

            authStorage.setItem(tokens[authType].AUTH_TOKEN_EXPIRY, expiry);
        }

        if (idToken) {
            authStorage.setItem(tokens[authType].ID_TOKEN, idToken);
        }

        dispatch('startRefreshTokenTimer', authType);
    },
    startRefreshTokenTimer: ({ dispatch }, authType) => {
        const expiry = authStorage.getItem(tokens[authType]?.AUTH_TOKEN_EXPIRY);
        const refreshToken = authStorage.getItem(tokens[authType]?.REFRESH_TOKEN);

        if (expiry && refreshToken) {
            const expiresIn = moment(expiry, 'YYYY-MM-DD:HH:mm:ss').diff(moment(), 'seconds');

            dispatch('setRefreshTokenTimeout', { refreshToken, expiresIn, authType });
        }
    },
    setRefreshTokenTimeout: async ({ rootState, commit, dispatch }, { refreshToken, expiresIn, authType }) => {
        const { appMode } = rootState;
        const { clientId: cognitoClientId, authDomain: cognitoAuthDomain } = getCognitoConfig(appMode, authType);
        const params = new URLSearchParams();
        const refreshInMs = moment().add(expiresIn, 'seconds').subtract(1, 'minutes').diff(moment(), 'milliseconds');
        const refreshTokens = async () => {
            let isError = false;

            params.append('grant_type', 'refresh_token');
            params.append('client_id', cognitoClientId || '');
            params.append('refresh_token', refreshToken);

            const { data } = await axios.post(`${cognitoAuthDomain}/oauth2/token`, params).catch(() => {
                isError = true;

                return { data: {}};
            });

            if (!isError) {
                dispatch('storeAuthTokens', { tokenResponse: data, authType });
            }
        };
        const timeoutId = setTimeout(refreshTokens, refreshInMs);

        commit(MutationTypes.SET_REFRESH_TIMEOUT_ID, timeoutId);
    },
    clearRefreshTokenTimeout: ({ commit, state }) => {
        const { refreshTokenTimeoutId } = state;

        clearTimeout(refreshTokenTimeoutId);
        commit(MutationTypes.SET_REFRESH_TIMEOUT_ID, null);
    },
    startAutoLogoutInactivityTimer: ({ dispatch, state }) => {
        const { isLoggedIn, isAutoLogoutWarning } = state;

        dispatch('clearAutoLogoutTimeout');

        if (isLoggedIn && !isAutoLogoutWarning) {
            dispatch('setAutoLogoutTimeout');
        }
    },
    setAutoLogoutTimeout: async ({ commit, dispatch, state }) => {
        const { isLoggedInAsStaff, isLoggedInAsLicensee } = state;
        let initiateInMs = autoLogoutConfig.INACTIVITY_TIMER_DEFAULT_MS; // Default inactivity timer

        if (isLoggedInAsStaff) {
            initiateInMs = autoLogoutConfig.INACTIVITY_TIMER_STAFF_MS; // Inactivity timer for Staff
        } else if (isLoggedInAsLicensee) {
            initiateInMs = autoLogoutConfig.INACTIVITY_TIMER_LICENSEE_MS; // Inactivity timer for Licensees
        }

        const initiateAutoLogout = () => {
            dispatch('clearAutoLogoutTimeout');

            if (!state.isLoggedIn) {
                return;
            }

            dispatch('updateAutoLogoutWarning', true);
            autoLogoutConfig.LOG(`auto logout warning: ${state.isAutoLogoutWarning}`);
        };
        const timeoutId = setTimeout(initiateAutoLogout, initiateInMs);

        autoLogoutConfig.LOG(`timer started in store`);

        commit(MutationTypes.SET_LOGOUT_TIMEOUT_ID, timeoutId);
    },
    clearAutoLogoutTimeout: ({ commit, state }) => {
        const { autoLogoutTimeoutId } = state;

        if (autoLogoutTimeoutId) {
            clearTimeout(autoLogoutTimeoutId);
            autoLogoutConfig.LOG(`timer cleared in store`);
        }

        commit(MutationTypes.SET_LOGOUT_TIMEOUT_ID, null);
    },
    updateAutoLogoutWarning: ({ commit }, isWarning) => {
        commit(MutationTypes.UPDATE_AUTO_LOGOUT_WARNING, isWarning);
    },
    clearSearchStores: ({ dispatch }) => {
        dispatch('license/resetStoreLicense', null, { root: true });
        dispatch('pagination/resetStorePagination', null, { root: true });
        dispatch('sorting/resetStoreSorting', null, { root: true });
    },
    clearSessionStores: ({ dispatch }) => {
        dispatch('resetStoreUser');
        dispatch('license/resetStoreLicense', null, { root: true });
        dispatch('pagination/resetStorePagination', null, { root: true });
        dispatch('sorting/resetStoreSorting', null, { root: true });
        dispatch('reset', null, { root: true });
    },
    clearAllNonAccessTokens: () => {
        authStorage.removeItem(AUTH_TYPE);

        /* istanbul ignore next */
        Object.keys(tokens[AuthTypes.STAFF]).forEach((key) => {
            if (key !== 'AUTH_TOKEN') {
                authStorage.removeItem(tokens[AuthTypes.STAFF][key]);
            }
        });

        /* istanbul ignore next */
        Object.keys(tokens[AuthTypes.LICENSEE]).forEach((key) => {
            if (key !== 'AUTH_TOKEN') {
                authStorage.removeItem(tokens[AuthTypes.LICENSEE][key]);
            }
        });
    },
    clearAuthToken: (def, authType) => {
        authStorage.removeItem(AUTH_TYPE);

        /* istanbul ignore next */
        Object.keys(tokens[authType]).forEach((key) => {
            authStorage.removeItem(tokens[authType][key]);
            localStorage.removeItem(tokens[authType][key]); // Always remove localStorage to reduce edge cache states; e.g. from switching auth storage
        });
    },
    getPrivilegePurchaseInformationRequest: ({ commit, dispatch }) => {
        commit(MutationTypes.GET_PRIVILEGE_PURCHASE_INFORMATION_REQUEST);
        return dataApi.getPrivilegePurchaseInformation().then((privilegePurchaseData) => {
            dispatch('getPrivilegePurchaseInformationSuccess', privilegePurchaseData);
            return privilegePurchaseData;
        }).catch((error) => {
            dispatch('getPrivilegePurchaseInformationFailure', error);
        });
    },
    getPrivilegePurchaseInformationSuccess: ({ dispatch, commit, state }, privilegePurchaseData) => {
        if (privilegePurchaseData?.compactCommissionFee?.compactType === state?.currentCompact?.type) {
            const newCompact = new Compact({
                ...state.currentCompact,
                privilegePurchaseOptions: privilegePurchaseData.privilegePurchaseOptions,
                fees: privilegePurchaseData.compactCommissionFee
            });

            dispatch('setCurrentCompact', newCompact);
            commit(MutationTypes.GET_PRIVILEGE_PURCHASE_INFORMATION_SUCCESS);
        } else {
            dispatch('getPrivilegePurchaseInformationFailure', new Error('Compact mismatch'));
        }
    },
    getPrivilegePurchaseInformationFailure: ({ commit }, error: Error) => {
        commit(MutationTypes.GET_PRIVILEGE_PURCHASE_INFORMATION_FAILURE, error);
    },
    postPrivilegePurchases: ({ commit, dispatch }, privilegePurchases) => {
        commit(MutationTypes.POST_PRIVILEGE_PURCHASE_REQUEST);
        return dataApi.postPrivilegePurchases(privilegePurchases).then((serverResponse) => {
            dispatch('postPrivilegePurchasesSuccess');
            return serverResponse;
        }).catch((error) => {
            dispatch('postPrivilegePurchasesFailure', error);
            return error;
        });
    },
    postPrivilegePurchasesSuccess: ({ commit }) => {
        commit(MutationTypes.POST_PRIVILEGE_PURCHASE_SUCCESS);
    },
    postPrivilegePurchasesFailure: ({ commit }, error: Error) => {
        commit(MutationTypes.POST_PRIVILEGE_PURCHASE_FAILURE, error);
    },
    uploadMilitaryAffiliationRequest: ({ commit, dispatch }, documentData) => {
        commit(MutationTypes.UPLOAD_MILITARY_AFFILIATION_REQUEST);

        const documentIntentData = { ...documentData };

        delete documentIntentData.document;
        return dataApi.postUploadMilitaryDocumentIntent(documentIntentData).then((intentServerResponse) => {
            const postUrl = intentServerResponse.documentUploadFields[0].url;
            const uploadFields = intentServerResponse.documentUploadFields[0].fields;

            if (postUrl && uploadFields && documentData.document) {
                const documentUploadData = { ...uploadFields };

                return dataApi.postUploadMilitaryAffiliationDocument(postUrl, documentUploadData, documentData.document)
                    .then((uploadServerResponse) => {
                        if (uploadServerResponse?.status === 204) {
                            dispatch('uploadMilitaryAffiliationSuccess');

                            return uploadServerResponse;
                        }

                        throw new Error('Document Upload Failed');
                    });
            }

            throw new Error('Missing fields for Document upload');
        }).catch((error) => {
            dispatch('uploadMilitaryAffiliationFailure', error);
            return error;
        });
    },
    uploadMilitaryAffiliationSuccess: async ({ commit }) => {
        commit(MutationTypes.UPLOAD_MILITARY_AFFILIATION_SUCCESS);
    },
    uploadMilitaryAffiliationFailure: async ({ commit }, error: Error) => {
        commit(MutationTypes.UPLOAD_MILITARY_AFFILIATION_FAILURE, error);
    },
    endMilitaryAffiliationRequest: ({ commit, dispatch }) => {
        commit(MutationTypes.END_MILITARY_AFFILIATION_REQUEST);
        return dataApi.endMilitaryAffiliation().then((serverResponse) => {
            dispatch('endMilitaryAffiliationSuccess');
            return serverResponse;
        }).catch((error) => {
            dispatch('endMilitaryAffiliationFailure', error);
            return error;
        });
    },
    endMilitaryAffiliationSuccess: async ({ commit }) => {
        commit(MutationTypes.END_MILITARY_AFFILIATION_SUCCESS);
    },
    endMilitaryAffiliationFailure: async ({ commit }, error: Error) => {
        commit(MutationTypes.END_MILITARY_AFFILIATION_FAILURE, error);
    },
    resetToPurchaseFlowStep: ({ commit }, flowStepNum: number) => {
        commit(MutationTypes.RESET_TO_PURCHASE_FLOW_STEP, flowStepNum);
    },
    saveFlowStep: ({ commit }, flowStep: PurchaseFlowStep) => {
        commit(MutationTypes.SAVE_PURCHASE_FLOW_STEP, flowStep);
    },
    updateHomeJurisdictionRequest: async ({ commit, dispatch }, data: any) => {
        commit(MutationTypes.UPDATE_HOME_JURISDICTION_REQUEST);
        return dataApi.updateHomeJurisdiction(data).then(async (response) => {
            // Fetch the latest user info after updating home jurisdiction
            const updatedUser = await dataApi.getAuthenticatedLicenseeUser();

            await dispatch('setStoreUser', updatedUser);
            dispatch('updateHomeJurisdictionSuccess');
            return response;
        }).catch((error) => {
            dispatch('updateHomeJurisdictionFailure', error);
            throw error;
        });
    },
    updateHomeJurisdictionSuccess: ({ commit }) => {
        commit(MutationTypes.UPDATE_HOME_JURISDICTION_SUCCESS);
    },
    updateHomeJurisdictionFailure: ({ commit }, error: Error) => {
        commit(MutationTypes.UPDATE_HOME_JURISDICTION_FAILURE, error);
    },
    // RESET MFA LICENSEE ACCOUNT
    resetMfaLicenseeAccountRequest: async ({ commit, dispatch }, { data }: any) => {
        commit(MutationTypes.RESET_MFA_LICENSEE_ACCOUNT_REQUEST);
        return dataApi.resetMfaLicenseeAccount(data).then(async (response) => {
            dispatch('resetMfaLicenseeAccountSuccess');

            return response;
        }).catch((error) => {
            dispatch('resetMfaLicenseeAccountFailure', error);
            throw error;
        });
    },
    resetMfaLicenseeAccountSuccess: ({ commit }) => {
        commit(MutationTypes.RESET_MFA_LICENSEE_ACCOUNT_SUCCESS);
    },
    resetMfaLicenseeAccountFailure: ({ commit }, error: Error) => {
        commit(MutationTypes.RESET_MFA_LICENSEE_ACCOUNT_FAILURE, error);
    },
    confirmMfaLicenseeAccountRequest: async ({ commit, dispatch }, { data }: any) => {
        commit(MutationTypes.CONFIRM_MFA_LICENSEE_ACCOUNT_REQUEST);
        return dataApi.confirmMfaLicenseeAccount(data).then(async (response) => {
            dispatch('confirmMfaLicenseeAccountSuccess');

            return response;
        }).catch((error) => {
            dispatch('confirmMfaLicenseeAccountFailure', error);
            throw error;
        });
    },
    confirmMfaLicenseeAccountSuccess: ({ commit }) => {
        commit(MutationTypes.CONFIRM_MFA_LICENSEE_ACCOUNT_SUCCESS);
    },
    confirmMfaLicenseeAccountFailure: ({ commit }, error: Error) => {
        commit(MutationTypes.CONFIRM_MFA_LICENSEE_ACCOUNT_FAILURE, error);
    },
};
