//
//  routes.ts
//  InspiringApps modules
//
//  Created by InspiringApps on 4/12/20.
//

import { RouteRecordRaw as RouteConfig } from 'vue-router';
import guards from '@router/_guards';

// The route array
const routes: Array<RouteConfig> = [
    {
        path: '/',
        redirect: '/Dashboard',
        beforeEnter: guards.noAuthGuard,
    },
    {
        path: '/Dashboard',
        name: 'DashboardPublic',
        component: () => import(/* webpackChunkName: "dashboard" */ '@pages/PublicDashboard/PublicDashboard.vue'),
        beforeEnter: guards.noAuthGuard,
    },
    {
        path: '/PrivacyPolicy',
        name: 'PrivacyPolicy',
        component: () => import(/* webpackChunkName: "home" */ '@pages/PrivacyPolicy/PrivacyPolicy.vue'),
        beforeEnter: guards.noAuthGuard,
    },
    {
        path: '/Search',
        name: 'LicneseeSearchPublic',
        component: () => import(/* webpackChunkName: "search" */ '@pages/PublicLicensingList/PublicLicensingList.vue'),
        beforeEnter: guards.noAuthGuard,
    },
    {
        path: '/Search/:compact/:licenseeId/Privilege/:privilegeId',
        name: 'PrivilegeDetailPublic',
        component: () => import(/* webpackChunkName: "search" */ '@pages/PublicPrivilegeDetail/PublicPrivilegeDetail.vue'),
        beforeEnter: guards.noAuthGuard,
    },
    {
        path: '/Search/:compact/:licenseeId',
        name: 'LicenseeDetailPublic',
        component: () => import(/* webpackChunkName: "search" */ '@pages/PublicLicensingDetail/PublicLicensingDetail.vue'),
        beforeEnter: guards.noAuthGuard,
    },
    {
        path: '/Register',
        name: 'RegisterLicensee',
        component: () => import(/* webpackChunkName: "register" */ '@pages/RegisterLicensee/RegisterLicensee.vue'),
        beforeEnter: guards.noAuthGuard,
    },
    {
        path: '/Register/Psypact',
        name: 'RegisterLicenseePsypact',
        component: () => import(/* webpackChunkName: "register" */ '@pages/RegisterLicenseePsypact/RegisterLicenseePsypact.vue'),
        beforeEnter: guards.noAuthGuard,
    },
    {
        path: '/MfaResetStart',
        name: 'MfaResetStartLicensee',
        component: () => import(/* webpackChunkName: "register" */ '@pages/MfaResetStartLicensee/MfaResetStartLicensee.vue'),
        beforeEnter: guards.noAuthGuard,
    },
    {
        path: '/MfaResetConfirm',
        name: 'MfaResetConfirmLicensee',
        component: () => import(/* webpackChunkName: "register" */ '@pages/MfaResetConfirmLicensee/MfaResetConfirmLicensee.vue'),
        beforeEnter: guards.noAuthGuard,
    },
    {
        path: '/auth/login/:authType/:appMode',
        name: 'AuthLogin',
        component: () => import(/* webpackChunkName: "home" */ '@pages/AuthLogin/AuthLogin.vue'),
        beforeEnter: guards.customAuthGuard,
    },
    {
        path: '/auth/callback/staff/jcc',
        name: 'AuthCallbackStaffJcc',
        component: () => import(/* webpackChunkName: "home" */ '@pages/AuthCallback/StaffJcc/StaffJcc.vue'),
        meta: { skipTransition: true },
    },
    {
        path: '/auth/callback/staff/cosmo',
        name: 'AuthCallbackStaffCosmo',
        component: () => import(/* webpackChunkName: "home" */ '@pages/AuthCallback/StaffCosmo/StaffCosmo.vue'),
        meta: { skipTransition: true },
    },
    {
        path: '/auth/callback/staff/socialwork',
        name: 'AuthCallbackStaffSocialWork',
        component: () => import(/* webpackChunkName: "home" */ '@pages/AuthCallback/StaffSocialWork/StaffSocialWork.vue'),
        meta: { skipTransition: true },
    },
    {
        path: '/auth/callback/staff/psypact',
        name: 'AuthCallbackStaffPsyPact',
        component: () => import(/* webpackChunkName: "home" */ '@pages/AuthCallback/StaffPsyPact/StaffPsyPact.vue'),
        meta: { skipTransition: true },
    },
    {
        path: '/auth/callback/staff/dietitian',
        name: 'AuthCallbackStaffDietitians',
        component: () => import(/* webpackChunkName: "home" */ '@pages/AuthCallback/StaffDietitians/StaffDietitians.vue'),
        meta: { skipTransition: true },
    },
    {
        path: '/auth/callback/licensee/jcc',
        name: 'AuthCallbackLicenseeJcc',
        component: () => import(/* webpackChunkName: "home" */ '@pages/AuthCallback/LicenseeJcc/LicenseeJcc.vue'),
        meta: { skipTransition: true },
    },
    {
        path: '/auth/callback/licensee/psypact',
        name: 'AuthCallbackLicenseePsyPact',
        component: () => import(/* webpackChunkName: "home" */ '@pages/AuthCallback/LicenseePsyPact/LicenseePsyPact.vue'),
        meta: { skipTransition: true },
    },
    {
        path: '/auth/callback/licensee/dietitian',
        name: 'AuthCallbackLicenseeDietitians',
        component: () => import(/* webpackChunkName: "home" */ '@pages/AuthCallback/LicenseeDietitians/LicenseeDietitians.vue'),
        meta: { skipTransition: true },
    },
    {
        path: '/Logout',
        name: 'Logout',
        component: () => import(/* webpackChunkName: "home" */ '@pages/Logout/Logout.vue'),
    },
    {
        path: '/Home',
        name: 'Home',
        component: () => import(/* webpackChunkName: "home" */ '@pages/Home/Home.vue'),
        meta: { requiresAuth: true, licenseeAccess: true, staffAccess: true },
    },
    {
        path: '/Account',
        name: 'Account',
        component: () => import(/* webpackChunkName: "home" */ '@pages/Account/Account.vue'),
        meta: { requiresAuth: true, licenseeAccess: true, staffAccess: true },
    },
    {
        path: '/:compact/Licensing',
        name: 'Licensing',
        component: () => import(/* webpackChunkName: "licensing" */ '@pages/LicensingList/LicensingList.vue'),
        meta: { requiresAuth: true, staffAccess: true },
    },
    {
        path: '/:compact/Licensing/:licenseeId',
        name: 'LicensingDetail',
        component: () => import(/* webpackChunkName: "licensing" */ '@pages/LicensingDetail/LicensingDetail.vue'),
        meta: { requiresAuth: true, staffAccess: true },
    },
    {
        path: '/:compact/Licensing/:licenseeId/Privilege/:privilegeId',
        name: 'PrivilegeDetail',
        component: () => import(/* webpackChunkName: "licensing" */ '@pages/PrivilegeDetail/PrivilegeDetail.vue'),
        meta: { requiresAuth: true, licenseeAccess: true, staffAccess: true },
    },
    {
        path: '/:compact/Settings',
        name: 'CompactSettings',
        component: () => import(/* webpackChunkName: "upload" */ '@pages/CompactSettings/CompactSettings.vue'),
        meta: { requiresAuth: true, staffAccess: true },
    },
    {
        path: '/:compact/Settings/:state',
        name: 'StateSettings',
        component: () => import(/* webpackChunkName: "upload" */ '@pages/StateSettings/StateSettings.vue'),
        meta: { requiresAuth: true, staffAccess: true },
    },
    {
        path: '/:compact/StateUpload',
        name: 'StateUpload',
        component: () => import(/* webpackChunkName: "upload" */ '@pages/StateUpload/StateUpload.vue'),
        meta: { requiresAuth: true, staffAccess: true },
    },
    {
        path: '/:compact/Users',
        name: 'Users',
        component: () => import(/* webpackChunkName: "users" */ '@pages/UserList/UserList.vue'),
        meta: { requiresAuth: true, staffAccess: true },
    },
    {
        path: '/:compact/LicenseeDashboard',
        name: 'LicenseeDashboard',
        component: () => import(/* webpackChunkName: "licenseeDashboard" */ '@pages/LicenseeDashboard/LicenseeDashboard.vue'),
        meta: { requiresAuth: true, licenseeAccess: true, },
    },
    {
        path: '/:compact/Application/Start',
        name: 'ApplicationStart',
        component: () => import(/* webpackChunkName: "licenseeApplication" */ '@pages/Applications/ApplicationStart/ApplicationStart.vue'),
        meta: { requiresAuth: true, licenseeAccess: true, },
    },
    {
        path: '/:compact/Application/:applicationId',
        name: 'ApplicationChecklist',
        component: () => import(/* webpackChunkName: "licenseeApplication" */ '@pages/Applications/ApplicationChecklist/ApplicationChecklist.vue'),
        meta: { requiresAuth: true, licenseeAccess: true, },
    },
    {
        path: '/:compact/Application/:applicationId/PersonalInformation',
        name: 'ApplicationPersonalInformation',
        component: () => import(/* webpackChunkName: "licenseeApplication" */ '@pages/Applications/PersonalInformation/PersonalInformation.vue'),
        meta: { requiresAuth: true, licenseeAccess: true, },
    },
    {
        path: '/:compact/Application/:applicationId/LicenseHistory',
        name: 'ApplicationLicenseHistory',
        component: () => import(/* webpackChunkName: "licenseeApplication" */ '@pages/Applications/LicenseHistory/LicenseHistory.vue'),
        meta: { requiresAuth: true, licenseeAccess: true, },
    },
    {
        path: '/:compact/Application/:applicationId/Education',
        name: 'ApplicationEducation',
        component: () => import(/* webpackChunkName: "licenseeApplication" */ '@pages/Applications/Education/Education.vue'),
        meta: { requiresAuth: true, licenseeAccess: true, },
    },
    {
        path: '/:compact/Application/:applicationId/ConductHistory',
        name: 'ApplicationConductHistory',
        component: () => import(/* webpackChunkName: "licenseeApplication" */ '@pages/Applications/ConductHistory/ConductHistory.vue'),
        meta: { requiresAuth: true, licenseeAccess: true, },
    },
    {
        path: '/:compact/Application/:applicationId/HomeState',
        name: 'ApplicationHomeState',
        component: () => import(/* webpackChunkName: "licenseeApplication" */ '@pages/Applications/HomeState/HomeState.vue'),
        meta: { requiresAuth: true, licenseeAccess: true, },
    },
    {
        path: '/:compact/Application/:applicationId/Acknowledgements',
        name: 'ApplicationAcknowledgements',
        component: () => import(/* webpackChunkName: "licenseeApplication" */ '@pages/Applications/Acknowledgements/Acknowledgements.vue'),
        meta: { requiresAuth: true, licenseeAccess: true, },
    },
    {
        path: '/:compact/Application/:applicationId/Payment',
        name: 'ApplicationPaymentSummary',
        component: () => import(/* webpackChunkName: "licenseeApplication" */ '@pages/Applications/PaymentSummary/PaymentSummary.vue'),
        meta: { requiresAuth: true, licenseeAccess: true, },
    },
    {
        path: '/:compact/Application/:applicationId/Submitted',
        name: 'ApplicationSubmitSuccess',
        component: () => import(/* webpackChunkName: "licenseeApplication" */ '@pages/Applications/ApplicationSubmitSuccess/ApplicationSubmitSuccess.vue'),
        meta: { requiresAuth: true, licenseeAccess: true, },
    },
    {
        path: '/:compact/MilitaryStatus',
        name: 'MilitaryStatus',
        component: () => import(/* webpackChunkName: "militaryStatus" */ '@pages/MilitaryStatus/MilitaryStatus.vue'),
        meta: { requiresAuth: true, licenseeAccess: true, },
    },
    {
        path: '/:compact/MilitaryStatus/Update',
        name: 'MilitaryStatusUpdate',
        component: () => import(/* webpackChunkName: "militaryStatusUpdate" */ '@pages/MilitaryStatusUpdate/MilitaryStatusUpdate.vue'),
        meta: { requiresAuth: true, licenseeAccess: true, },
    },
    {
        path: '/:compact/LicenseeVerification',
        name: 'LicenseeVerification',
        component: () => import(/* webpackChunkName: "licenseeProof" */ '@pages/LicenseeProof/LicenseeProof.vue'),
        meta: { requiresAuth: true, licenseeAccess: true, },
    },
    {
        path: '/:compact/Privileges',
        name: 'PrivilegePurchase',
        component: () => import(/* webpackChunkName: "privilegePurchase" */ '@pages/PrivilegePurchase/PrivilegePurchase.vue'),
        beforeEnter: guards.authGuard,
        meta: { requiresAuth: true, licenseeAccess: true },
        children: [
            {
                path: 'SelectLicense',
                name: 'PrivilegePurchaseSelectLicense',
                component: () => import(/* webpackChunkName: "privilegePurchase" */ '@components/PrivilegePurchaseLicense/PrivilegePurchaseLicense.vue'),
                meta: { requiresAuth: true, licenseeAccess: true, },
            },
            {
                path: 'ConfirmInfo',
                name: 'PrivilegePurchaseInformationConfirmation',
                component: () => import(/* webpackChunkName: "privilegePurchase" */ '@components/PrivilegePurchaseInformationConfirmation/PrivilegePurchaseInformationConfirmation.vue'),
                meta: { requiresAuth: true, licenseeAccess: true, },
            },
            {
                path: 'SelectPrivileges',
                name: 'PrivilegePurchaseSelect',
                component: () => import(/* webpackChunkName: "privilegePurchase" */ '@components/PrivilegePurchaseSelect/PrivilegePurchaseSelect.vue'),
                meta: { requiresAuth: true, licenseeAccess: true, },
            },
            {
                path: 'Attestation',
                name: 'PrivilegePurchaseAttestation',
                component: () => import(/* webpackChunkName: "privilegePurchase" */ '@components/PrivilegePurchaseAttestation/PrivilegePurchaseAttestation.vue'),
                meta: { requiresAuth: true, licenseeAccess: true, },
            },
            {
                path: 'FinalizePurchase',
                name: 'PrivilegePurchaseFinalize',
                component: () => import(/* webpackChunkName: "privilegePurchase" */ '@components/PrivilegePurchaseFinalize/PrivilegePurchaseFinalize.vue'),
                meta: { requiresAuth: true, licenseeAccess: true, },
            },
            {
                path: 'PurchaseSuccessful',
                name: 'PrivilegePurchaseSuccessful',
                component: () => import(/* webpackChunkName: "privilegePurchase" */ '@components/PrivilegePurchaseSuccessful/PrivilegePurchaseSuccessful.vue'),
                meta: { requiresAuth: true, licenseeAccess: true, },
            }
        ]
    },
    {
        path: '/styleguide',
        name: 'StyleGuide',
        component: () => import(/* webpackChunkName: "styleGuide" */ '@pages/StyleGuide/StyleGuide.vue'),
    },
    //
    // KEEP "*" path AT THE BOTTOM OF THIS ARRAY
    //
    {
        path: '/:pathMatch(.*)*',
        name: '404',
        component: () => import(/* webpackChunkName: "home" */ '@pages/404/404.vue'),
    },
];

export default routes;
