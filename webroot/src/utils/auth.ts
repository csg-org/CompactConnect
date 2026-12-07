//
//  app.config.ts
//  InspiringApps modules
//
//  Created by InspiringApps on 4/27/21.
//
import { AppModes } from '@/app.config';
import { getAppModeForCompact, getCompactSetup } from '@utils/compactConfig';
import { config as envConfig } from '@plugins/EnvConfig/envConfig.plugin';
import sessionStorage from '@store/session.storage';
import localStorage from '@store/local.storage';
import { v4 as uuidv4 } from 'uuid';
import moment from 'moment';
import axios from 'axios';

// ====================
// =   Auth storage   =
// ====================
export const authStorage = localStorage;
export const tokens = {
    staff: {
        AUTH_TOKEN: 'auth_token_staff',
        AUTH_TOKEN_TYPE: 'auth_token_type_staff',
        AUTH_TOKEN_EXPIRY: 'auth_token_expiry_staff',
        ID_TOKEN: 'id_token_staff',
        REFRESH_TOKEN: 'refresh_token_staff',
        DEVICE_KEY: 'device_key_staff',
        AMPLIFY_SESSION: 'amplify_session_staff',
    },
    licensee: {
        AUTH_TOKEN: 'auth_token_licensee',
        AUTH_TOKEN_TYPE: 'auth_token_type_licensee',
        AUTH_TOKEN_EXPIRY: 'auth_token_expiry_licensee',
        ID_TOKEN: 'id_token_licensee',
        REFRESH_TOKEN: 'refresh_token_licensee',
        DEVICE_KEY: 'device_key_licensee',
        AMPLIFY_SESSION: 'amplify_session_licensee',
    },
};
export const AUTH_TYPE = 'auth_type';
export const AUTH_LOGIN_GOTO_PATH = 'login_goto';
export const AUTH_LOGIN_GOTO_PATH_AUTH_TYPE = 'login_goto_auth_type';
export const AUTH_LOGIN_GOTO_COMPACT = 'login_goto_compact';
export const AUTH_CSRF_STATE = 'auth_csrf_state';

// Locally, CompactConnect and PsyPact share an origin so a stashed goto from one host
// can follow you onto the other. Deployed hosts would not share this storage.
export const getCompactFromGotoPath = (path?: string | null): string | null => {
    const segment = (path || '').replace(/^\//, '').split('/')[0];

    return (getCompactSetup(segment)) ? segment : null;
};

export const clearStashIfIncompatibleWithAppMode = (appMode: AppModes): void => {
    const gotoPath = authStorage.getItem(AUTH_LOGIN_GOTO_PATH);
    const storedCompact = authStorage.getItem(AUTH_LOGIN_GOTO_COMPACT);
    const gotoCompact = (getCompactSetup(storedCompact)) ? storedCompact : getCompactFromGotoPath(gotoPath);

    if (gotoCompact && getAppModeForCompact(gotoCompact) !== appMode) {
        authStorage.removeItem(AUTH_LOGIN_GOTO_PATH);
        authStorage.removeItem(AUTH_LOGIN_GOTO_PATH_AUTH_TYPE);
        authStorage.removeItem(AUTH_LOGIN_GOTO_COMPACT);
    }
};
export const AUTH_PKCE_CODE_VERIFIER = 'auth_pkce_code_verifier';

// =========================
// =  Authorization Types  =
// =========================
export enum AuthTypes {
    STAFF = 'staff',
    LICENSEE = 'licensee',
    PUBLIC = 'public',
}

// ===========================
// =  Cognito Configuration  =
// ===========================
export type CognitoConfig = {
    scopes?: string;
    clientId?: string;
    authDomain?: string;
    userPoolId?: string;
};

// ===========================
// =       CSRF Tokens       =
// ===========================
export const createAuthCsrfState = (): string => {
    const state = uuidv4();

    sessionStorage.setItem(AUTH_CSRF_STATE, state); // Specifically using sessionStorage for CSRF tokens

    return state;
};

export const consumeAuthCsrfState = (): string | null => {
    const state = sessionStorage.getItem(AUTH_CSRF_STATE);

    sessionStorage.removeItem(AUTH_CSRF_STATE);

    return state;
};

// ============================
// =           PKCE           =
// ============================
const base64UrlEncode = (bytes: Uint8Array): string => {
    let binary = '';

    bytes.forEach((byte) => { binary += String.fromCharCode(byte); });

    return btoa(binary)
        .replace(/\+/g, '-')
        .replace(/\//g, '_')
        .replace(/=+$/, '');
};

const generatePkceCodeVerifier = (): string => {
    const randomBytes = new Uint8Array(32);

    crypto.getRandomValues(randomBytes);

    return base64UrlEncode(randomBytes);
};

const generatePkceCodeChallenge = async (codeVerifier: string): Promise<string> => {
    const data = new TextEncoder().encode(codeVerifier);
    const digest = await crypto.subtle.digest('SHA-256', data);

    return base64UrlEncode(new Uint8Array(digest));
};

export const createPkceChallenge = async (): Promise<string> => {
    const codeVerifier = generatePkceCodeVerifier();
    const codeChallenge = await generatePkceCodeChallenge(codeVerifier);

    sessionStorage.setItem(AUTH_PKCE_CODE_VERIFIER, codeVerifier); // Specifically using sessionStorage for PKCE

    return codeChallenge;
};

export const consumePkceCodeVerifier = (): string | null => {
    const codeVerifier = sessionStorage.getItem(AUTH_PKCE_CODE_VERIFIER);

    sessionStorage.removeItem(AUTH_PKCE_CODE_VERIFIER);

    return codeVerifier;
};

// ===========================
// =      OAuth Scopes       =
// ===========================
export const staffLoginScopes = 'email openid phone profile aws.cognito.signin.user.admin';
export const licenseeLoginScopes = 'email openid phone profile aws.cognito.signin.user.admin';

// ===========================
// =      Login URI Setup    =
// ===========================
export const getCognitoConfig = (appMode: AppModes, authType: AuthTypes): CognitoConfig => {
    const config: CognitoConfig = {
        scopes: '',
        clientId: '',
        authDomain: '',
        userPoolId: '',
    };

    switch (authType) {
    case AuthTypes.STAFF:
        config.scopes = staffLoginScopes;

        if (appMode === AppModes.JCC) {
            config.clientId = envConfig.cognitoClientIdStaff;
            config.authDomain = envConfig.cognitoAuthDomainStaff;
            config.userPoolId = envConfig.cognitoUserPoolIdStaff;
        } else if (appMode === AppModes.COSMETOLOGY) {
            config.clientId = envConfig.cognitoClientIdStaffCosmo;
            config.authDomain = envConfig.cognitoAuthDomainStaffCosmo;
            config.userPoolId = envConfig.cognitoUserPoolIdStaffCosmo;
        } else if (appMode === AppModes.SOCIAL_WORK) {
            config.clientId = envConfig.cognitoClientIdStaffSw;
            config.authDomain = envConfig.cognitoAuthDomainStaffSw;
            config.userPoolId = envConfig.cognitoUserPoolIdStaffSw;
        } else if (appMode === AppModes.PSYPACT) {
            config.clientId = envConfig.cognitoClientIdStaffPsypact;
            config.authDomain = envConfig.cognitoAuthDomainStaffPsypact;
            config.userPoolId = envConfig.cognitoUserPoolIdStaffPsypact;
        } else if (appMode === AppModes.DIETITIANS) {
            config.clientId = envConfig.cognitoClientIdStaffDiet;
            config.authDomain = envConfig.cognitoAuthDomainStaffDiet;
            config.userPoolId = envConfig.cognitoUserPoolIdStaffDiet;
        }

        break;
    case AuthTypes.LICENSEE:
        config.scopes = licenseeLoginScopes;

        if (appMode === AppModes.JCC) {
            config.clientId = envConfig.cognitoClientIdLicensee;
            config.authDomain = envConfig.cognitoAuthDomainLicensee;
            config.userPoolId = envConfig.cognitoUserPoolIdLicensee;
        } else if (appMode === AppModes.PSYPACT) {
            config.clientId = envConfig.cognitoClientIdLicenseePsypact;
            config.authDomain = envConfig.cognitoAuthDomainLicenseePsypact;
            config.userPoolId = envConfig.cognitoUserPoolIdLicenseePsypact;
        } else if (appMode === AppModes.DIETITIANS) {
            config.clientId = envConfig.cognitoClientIdLicenseeDiet;
            config.authDomain = envConfig.cognitoAuthDomainLicenseeDiet;
            config.userPoolId = envConfig.cognitoUserPoolIdLicenseeDiet;
        }
        break;
    default:
        break;
    }

    return config;
};

export const getInAppLoginPath = (appMode: AppModes, authType: AuthTypes): string => {
    let path = '';

    if (appMode && (authType === AuthTypes.STAFF || authType === AuthTypes.LICENSEE)) {
        path = `/auth/login/${authType}/${appMode}`;
    }

    return path;
};

export const getAuthCallbackPath = (appMode: AppModes, authType: AuthTypes): string => {
    let authTypeSegment = '';

    switch (authType) {
    case AuthTypes.STAFF:
        authTypeSegment = 'staff';
        break;
    case AuthTypes.LICENSEE:
        authTypeSegment = 'licensee';
        break;
    default:
        break;
    }

    return (authTypeSegment && appMode) ? `/auth/callback/${authTypeSegment}/${appMode}` : '';
};

export const getHostedLoginUri = (appMode: AppModes, authType: AuthTypes, hostedIdpPath = '/login', state = '', codeChallenge = ''): string => {
    const { origin } = envConfig;
    const {
        scopes,
        clientId,
        authDomain
    } = getCognitoConfig(appMode, authType);
    const loginUriQuery = [
        `?client_id=${clientId}`,
        `&response_type=code`,
        `&scope=${encodeURIComponent(scopes || '')}`,
        `&state=${encodeURIComponent(state)}`,
        `&code_challenge=${encodeURIComponent(codeChallenge)}`,
        `&code_challenge_method=S256`,
        `&redirect_uri=${encodeURIComponent(`${origin}${getAuthCallbackPath(appMode, authType)}`)}`,
    ].join('');
    const loginUri = `${authDomain}${hostedIdpPath}${loginUriQuery}`;

    return loginUri;
};

// ===========================
// =    Token Revocation     =
// ===========================
// https://docs.aws.amazon.com/cognito/latest/developerguide/revocation-endpoint.html
const REVOKE_TIMEOUT_MS = 30000;
const REVOKE_MAX_ATTEMPTS = 3;

const isRetryableRevokeError = (err: any): boolean => {
    const status = err?.response?.status;

    return !status || status >= 500;
};

export const revokeCognitoRefreshToken = async (appMode: AppModes, authType: AuthTypes): Promise<void> => {
    const { clientId, authDomain } = getCognitoConfig(appMode, authType);
    const refreshToken = authStorage.getItem(tokens[authType]?.REFRESH_TOKEN);

    if (clientId && authDomain && refreshToken) {
        const params = new URLSearchParams();

        params.append('token', refreshToken);
        params.append('client_id', clientId);

        const postRevoke = (attempt = 1): Promise<any> => axios.post(
            `${authDomain}/oauth2/revoke`,
            params,
            {
                timeout: REVOKE_TIMEOUT_MS,
                headers: {
                    'Content-Type': 'application/x-www-form-urlencoded',
                    Accept: 'application/json',
                },
            }
        ).catch((err) => {
            if (attempt < REVOKE_MAX_ATTEMPTS && isRetryableRevokeError(err)) {
                return postRevoke(attempt + 1);
            }

            return Promise.reject(err);
        });

        await postRevoke();
    }
};

// ====================
// =    Auto logout   =
// ====================
export const autoLogoutConfig = {
    INACTIVITY_TIMER_DEFAULT_MS: moment.duration(10, 'minutes').asMilliseconds(),
    INACTIVITY_TIMER_STAFF_MS: moment.duration(10, 'minutes').asMilliseconds(),
    INACTIVITY_TIMER_LICENSEE_MS: moment.duration(10, 'minutes').asMilliseconds(),
    GRACE_PERIOD_MS: moment.duration(30, 'seconds').asMilliseconds(),
    LOG: (message = '') => {
        const isEnabled = false; // Helper logging for auto-logout testing

        if (isEnabled) {
            console.log(`auto-logout: ${message}`);
        }
    },
};

export default {
    authStorage,
    tokens,
    AUTH_TYPE,
    AUTH_LOGIN_GOTO_PATH,
    AUTH_LOGIN_GOTO_PATH_AUTH_TYPE,
    AUTH_LOGIN_GOTO_COMPACT,
    AUTH_CSRF_STATE,
    AUTH_PKCE_CODE_VERIFIER,
    AuthTypes,
    staffLoginScopes,
    licenseeLoginScopes,
    getCognitoConfig,
    getInAppLoginPath,
    getAuthCallbackPath,
    getHostedLoginUri,
    revokeCognitoRefreshToken,
    createAuthCsrfState,
    consumeAuthCsrfState,
    createPkceChallenge,
    consumePkceCodeVerifier,
    getCompactFromGotoPath,
    clearStashIfIncompatibleWithAppMode,
    autoLogoutConfig,
};
