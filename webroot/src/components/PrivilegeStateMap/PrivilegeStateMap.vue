<!--
    PrivilegeStateMap.vue
    CompactConnect

    Created by InspiringApps on 11/13/2026.
-->

<template>
    <div class="privilege-state-map" aria-hidden="true">
        <ul class="legend">
            <li class="legend-item">
                <span class="swatch has-privilege"></span>
                <span>{{ $t('licensing.privilegeMapHasPrivilege') }}</span>
            </li>
            <li class="legend-item">
                <span class="swatch no-privilege"></span>
                <span>{{ $t('licensing.privilegeMapNoPrivilege') }}</span>
            </li>
        </ul>
        <div class="map-scroll">
            <svg
                class="map"
                :viewBox="viewBox"
            >
                <path
                    v-for="shape in shapes"
                    :key="shape.abbrev"
                    :d="shape.d"
                    :data-abbrev="shape.abbrev"
                    :class="fillClass(shape.abbrev)"
                />
                <line
                    v-for="shape in leaderShapes"
                    :key="`leader-${shape.abbrev}`"
                    class="leader"
                    :x1="shape.leaderX1"
                    :y1="shape.leaderY1"
                    :x2="shape.leaderX2"
                    :y2="shape.leaderY2"
                />
                <text
                    v-for="shape in shapes"
                    :key="`label-${shape.abbrev}`"
                    :class="labelClass(shape)"
                    :x="shape.labelX"
                    :y="shape.labelY"
                    :text-anchor="shape.textAnchor"
                    :font-size="shape.fontSize"
                >{{ nameFor(shape.abbrev) }}</text>
            </svg>
        </div>
    </div>
</template>

<script lang="ts" src="./PrivilegeStateMap.ts"></script>
<style scoped lang="less" src="./PrivilegeStateMap.less"></style>
