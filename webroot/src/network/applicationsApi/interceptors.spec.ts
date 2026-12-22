//
//  interceptors.spec.ts
//  CompactConnect
//
//  Created by InspiringApps on 12/17/2026.
//

import { expect } from 'chai';
import sinon from 'sinon';
import { AppModes } from '@/app.config';
import { config as envConfig } from '@plugins/EnvConfig/envConfig.plugin';
import { authStorage, tokens } from '@utils/auth';
import {
    requestError,
    requestSuccess,
    responseError,
    responseSuccess
} from '@network/applicationsApi/interceptors';

const tokenKeys = [
    tokens.staff.AUTH_TOKEN,
    tokens.staff.AUTH_TOKEN_TYPE,
    tokens.licensee.ID_TOKEN,
    tokens.licensee.AUTH_TOKEN_TYPE,
];

describe('Applications API interceptors', () => {
    afterEach(() => {
        tokenKeys.forEach((key) => authStorage.removeItem(key));
        sinon.restore();
    });

    it('should add a staff authorization header and the PsyPACT application base URL', async () => {
        authStorage.setItem(tokens.staff.AUTH_TOKEN_TYPE, 'Bearer');
        authStorage.setItem(tokens.staff.AUTH_TOKEN, 'staff-token');
        const requestConfig = {
            headers: {},
            baseURL: 'original',
        };

        const result = await requestSuccess({ state: { appMode: AppModes.PSYPACT }})(requestConfig);

        expect(result.headers.Authorization).to.equal('Bearer staff-token');
        expect(result.baseURL).to.equal(envConfig.apiUrlUserPsypact);
    });
    it('should fall back to the licensee token when no staff token is present', async () => {
        authStorage.setItem(tokens.licensee.AUTH_TOKEN_TYPE, 'Bearer');
        authStorage.setItem(tokens.licensee.ID_TOKEN, 'licensee-token');
        const requestConfig = {
            headers: {},
            baseURL: 'original',
        };

        const result = await requestSuccess({ state: { appMode: AppModes.JCC }})(requestConfig);

        expect(result.headers.Authorization).to.equal('Bearer licensee-token');
        expect(result.baseURL).to.equal('original');
    });
    it('should leave the base URL unchanged when the store has no application URL', async () => {
        const requestConfig = {
            headers: {},
            baseURL: 'original',
        };

        const withoutStore = await requestSuccess(undefined)(requestConfig);
        const withoutState = await requestSuccess({})(requestConfig);

        expect(withoutStore.headers.Authorization).to.equal('null null');
        expect(withoutStore.baseURL).to.equal('original');
        expect(withoutState.baseURL).to.equal('original');
    });
    it('should reject request errors', async () => {
        const error = new Error('request failed');
        let thrownError: Error | null = null;

        try {
            await requestError()(error);
        } catch (caughtError) {
            thrownError = caughtError as Error;
        }

        expect(thrownError).to.equal(error);
    });
    it('should return the response data', () => {
        const data = { id: 'app-1' };

        expect(responseSuccess()({ data })).to.equal(data);
    });
    it('should log out and reject the server body for a 401 response', async () => {
        const router = { push: sinon.spy() };
        const serverBody = { message: 'expired' };
        let thrownError: { message?: string } | null = null;

        try {
            await responseError(router)({ response: { status: 401, data: serverBody }});
        } catch (error) {
            thrownError = error as { message?: string };
        }

        expect(router.push.calledOnceWith({ name: 'Logout' })).to.equal(true);
        expect(thrownError).to.equal(serverBody);
    });
    it('should reject an empty body for other response statuses', async () => {
        const router = { push: sinon.spy() };
        let thrownError: object | null = null;

        try {
            await responseError(router)({ response: { status: 500 }});
        } catch (error) {
            thrownError = error as object;
        }

        expect(router.push.called).to.equal(false);
        expect(thrownError).to.deep.equal({});
    });
    it('should reject the original error when the API is unavailable', async () => {
        const router = { push: sinon.spy() };
        const error = new Error('offline');
        let thrownError: Error | null = null;

        try {
            await responseError(router)(error);
        } catch (caughtError) {
            thrownError = caughtError as Error;
        }

        expect(router.push.called).to.equal(false);
        expect(thrownError).to.equal(error);
    });
});
