<!--
    LicenseeRow.vue
    CompactConnect

    Created by InspiringApps on 7/3/2024.
-->

<template>
    <div
        class="licensee-row"
        :class="{ 'is-header': isHeaderRow }"
        @click="!isHeaderRow && navigateToDetail(item.id)"
        @keyup.enter="!isHeaderRow && navigateToDetail(item.id)"
        tabindex="0"
        role="row"
    >
        <div
            class="cell first-name"
            :class="{ 'is-sort-enabled': isSortOptionEnabled('firstName') }"
            @click="isSortOptionEnabled('firstName') && handleSortSelect('firstName')"
            @keyup.enter="isSortOptionEnabled('firstName') && handleSortSelect('firstName')"
            :tabindex="(isHeaderRow && isSortOptionEnabled('firstName')) ? 0 : -1"
            :role="(isHeaderRow) ? 'columnheader' : 'cell'"
        >
            <span v-if="$matches.phone.only" class="cell-title">{{ $t('common.firstName') }}:</span>
            {{ item.firstName }}
            <span v-if="isSortOptionEnabled('firstName')" class="sort-icon" :class="{
                'is-selected': isSortOptionSelected('firstName'),
                'asc': isSortOptionAscending('firstName'),
                'desc': isSortOptionDescending('firstName'),
            }"></span>
        </div>
        <div
            class="cell last-name"
            :class="{ 'is-sort-enabled': isSortOptionEnabled('lastName') }"
            @click="isSortOptionEnabled('lastName') && handleSortSelect('lastName')"
            @keyup.enter="isSortOptionEnabled('lastName') && handleSortSelect('lastName')"
            :tabindex="(isHeaderRow && isSortOptionEnabled('lastName')) ? 0 : -1"
            :role="(isHeaderRow) ? 'columnheader' : 'cell'"
        >
            <span v-if="$matches.phone.only" class="cell-title">{{ $t('common.lastName') }}:</span>
            {{ item.lastName }}
            <span v-if="isSortOptionEnabled('lastName')" class="sort-icon" :class="{
                'is-selected': isSortOptionSelected('lastName'),
                'asc': isSortOptionAscending('lastName'),
                'desc': isSortOptionDescending('lastName'),
            }"></span>
        </div>
        <div
            v-if="$isAppModeSocialWork && !isPublicSearch && !item.isPublicSearch"
            class="cell phone-number"
            :class="{ 'is-sort-enabled': isSortOptionEnabled('phoneNumber') }"
            @click="isSortOptionEnabled('phoneNumber') && handleSortSelect('phoneNumber')"
            @keyup.enter="isSortOptionEnabled('phoneNumber') && handleSortSelect('phoneNumber')"
            :tabindex="(isHeaderRow && isSortOptionEnabled('phoneNumber')) ? 0 : -1"
            :role="(isHeaderRow) ? 'columnheader' : 'cell'"
        >
            <span v-if="$matches.phone.only" class="cell-title">{{ $t('common.phoneNumber') }}:</span>
            {{ item.bestLicensePhoneNumberDisplay() }}
            <span v-if="isSortOptionEnabled('phoneNumber')" class="sort-icon" :class="{
                'is-selected': isSortOptionSelected('phoneNumber'),
                'asc': isSortOptionAscending('phoneNumber'),
                'desc': isSortOptionDescending('phoneNumber'),
            }"></span>
        </div>
        <div
            class="cell state-of-license"
            :class="{ 'is-sort-enabled': isSortOptionEnabled('stateOfLicense') }"
            @click="isSortOptionEnabled('stateOfLicense') && handleSortSelect('stateOfLicense')"
            @keyup.enter="isSortOptionEnabled('stateOfLicense') && handleSortSelect('stateOfLicense')"
            :tabindex="(isHeaderRow && isSortOptionEnabled('stateOfLicense')) ? 0 : -1"
            :role="(isHeaderRow) ? 'columnheader' : 'cell'"
        >
            <span v-if="$matches.phone.only" class="cell-title">{{ $t('licensing.homeState') }}:</span>
            {{ item.homeJurisdictionDisplay() }}
            <span v-if="isSortOptionEnabled('stateOfLicense')" class="sort-icon" :class="{
                'is-selected': isSortOptionSelected('stateOfLicense'),
                'asc': isSortOptionAscending('stateOfLicense'),
                'desc': isSortOptionDescending('stateOfLicense'),
            }"></span>
        </div>
        <div
            v-if="$isAppGroupModePrivilegePurchase"
            class="cell practicing-locations"
            :class="{ 'is-sort-enabled': isSortOptionEnabled('practicingLocations') }"
            @click="isSortOptionEnabled('practicingLocations') && handleSortSelect('practicingLocations')"
            @keyup.enter="isSortOptionEnabled('practicingLocations') && handleSortSelect('practicingLocations')"
            :tabindex="(isHeaderRow && isSortOptionEnabled('practicingLocations')) ? 0 : -1"
            :role="(isHeaderRow) ? 'columnheader' : 'cell'"
        >
            <span v-if="$matches.phone.only" class="cell-title">{{ $t('licensing.privileges') }}:</span>
            {{ item.privilegeStatesDisplay() }}
            <span v-if="isSortOptionEnabled('practicingLocations')" class="sort-icon" :class="{
                'is-selected': isSortOptionSelected('practicingLocations'),
                'asc': isSortOptionAscending('practicingLocations'),
                'desc': isSortOptionDescending('practicingLocations'),
            }"></span>
        </div>
        <div
            v-if="$isAppModeSocialWork && (isPublicSearch || item.isPublicSearch)"
            class="cell license-type"
            :class="{ 'is-sort-enabled': isSortOptionEnabled('licenseType') }"
            @click="isSortOptionEnabled('licenseType') && handleSortSelect('licenseType')"
            @keyup.enter="isSortOptionEnabled('licenseType') && handleSortSelect('licenseType')"
            :tabindex="(isHeaderRow && isSortOptionEnabled('licenseType')) ? 0 : -1"
            :role="(isHeaderRow) ? 'columnheader' : 'cell'"
        >
            <span v-if="$matches.phone.only" class="cell-title">{{ $t('licensing.category') }}:</span>
            {{ item.licenseTypeName() }}
            <span v-if="isSortOptionEnabled('licenseType')" class="sort-icon" :class="{
                'is-selected': isSortOptionSelected('licenseType'),
                'asc': isSortOptionAscending('licenseType'),
                'desc': isSortOptionDescending('licenseType'),
            }"></span>
        </div>
        <div
            v-if="$isAppGroupModeMultiState && !$isAppModePsyPact"
            class="cell license-number"
            :class="{ 'is-sort-enabled': isSortOptionEnabled('licenseNumber') }"
            @click="isSortOptionEnabled('licenseNumber') && handleSortSelect('licenseNumber')"
            @keyup.enter="isSortOptionEnabled('licenseNumber') && handleSortSelect('licenseNumber')"
            :tabindex="(isHeaderRow && isSortOptionEnabled('licenseNumber')) ? 0 : -1"
            :role="(isHeaderRow) ? 'columnheader' : 'cell'"
        >
            <span v-if="$matches.phone.only" class="cell-title">{{ $t('licensing.stateLicenseNumber') }}:</span>
            <template v-if="item.licenseNumber">{{ item.licenseNumber }}</template>
            <template v-else-if="item.bestLicense">{{ item.bestLicense().licenseNumber }}</template>
            <span v-if="isSortOptionEnabled('licenseNumber')" class="sort-icon" :class="{
                'is-selected': isSortOptionSelected('licenseNumber'),
                'asc': isSortOptionAscending('licenseNumber'),
                'desc': isSortOptionDescending('licenseNumber'),
            }"></span>
        </div>
        <div
            v-if="$isAppGroupModeMultiState && (isPublicSearch || item.isPublicSearch)"
            class="cell license-eligibility"
            :class="{ 'is-sort-enabled': isSortOptionEnabled('licenseEligibility') }"
            @click="isSortOptionEnabled('licenseEligibility') && handleSortSelect('licenseEligibility')"
            @keyup.enter="isSortOptionEnabled('licenseEligibility') && handleSortSelect('licenseEligibility')"
            :tabindex="(isHeaderRow && isSortOptionEnabled('licenseEligibility')) ? 0 : -1"
            :role="(isHeaderRow) ? 'columnheader' : 'cell'"
        >
            <span v-if="$matches.phone.only" class="cell-title">{{ $t('licensing.compactRestriction') }}:</span>
            <span :class="{ alert: item.isRestricted() }">{{ item.eligibilityDisplay() }}</span>
            <span v-if="isSortOptionEnabled('licenseEligibility')" class="sort-icon" :class="{
                'is-selected': isSortOptionSelected('licenseEligibility'),
                'asc': isSortOptionAscending('licenseEligibility'),
                'desc': isSortOptionDescending('licenseEligibility'),
            }"></span>
        </div>
    </div>
</template>

<script lang="ts" src="./LicenseeRow.ts"></script>
<style scoped lang="less" src="./LicenseeRow.less"></style>
