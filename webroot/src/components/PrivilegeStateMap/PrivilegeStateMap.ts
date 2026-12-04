//
//  PrivilegeStateMap.ts
//  CompactConnect
//
//  Created by InspiringApps on 11/13/2026.
//

import {
    Component,
    Prop,
    Vue,
    toNative
} from 'vue-facing-decorator';
import { geoIdentity, geoMercator, geoPath } from 'd3-geo';
import { feature } from 'topojson-client';
import atlasJson from 'us-atlas/states-albers-10m.json';
import { License, LicenseStatus, LicenseType } from '@models/License/License.model';
import { State } from '@models/State/State.model';
import territoriesJson from './territories.json';

// Territory outlines are Natural Earth 10m admin-0 map units (public domain).
// Each inset uses the largest island so the shape stays readable.
const FIPS_TO_ABBREV: Record<string, string> = {
    '01': 'al',
    '02': 'ak',
    '04': 'az',
    '05': 'ar',
    '06': 'ca',
    '08': 'co',
    '09': 'ct',
    10: 'de',
    11: 'dc',
    12: 'fl',
    13: 'ga',
    15: 'hi',
    16: 'id',
    17: 'il',
    18: 'in',
    19: 'ia',
    20: 'ks',
    21: 'ky',
    22: 'la',
    23: 'me',
    24: 'md',
    25: 'ma',
    26: 'mi',
    27: 'mn',
    28: 'ms',
    29: 'mo',
    30: 'mt',
    31: 'ne',
    32: 'nv',
    33: 'nh',
    34: 'nj',
    35: 'nm',
    36: 'ny',
    37: 'nc',
    38: 'nd',
    39: 'oh',
    40: 'ok',
    41: 'or',
    42: 'pa',
    44: 'ri',
    45: 'sc',
    46: 'sd',
    47: 'tn',
    48: 'tx',
    49: 'ut',
    50: 'vt',
    51: 'va',
    53: 'wa',
    54: 'wv',
    55: 'wi',
    56: 'wy',
};

const CALLOUT_ABBREVS = ['vt', 'nh', 'ma', 'ri', 'ct', 'nj', 'de', 'md', 'dc'];
const LABEL_NUDGE: Record<string, { x: number; y: number }> = {
    fl: { x: 16, y: 0 },
    hi: { x: 18, y: 15 },
    mi: { x: 6, y: 38 },
};
const CALLOUT_BADGE_X = 1000;
const CALLOUT_BADGE_WIDTH = 38;
const CALLOUT_BADGE_HEIGHT = 24;
const CALLOUT_BADGE_RADIUS = 5;
const CALLOUT_START_Y = 118;
const CALLOUT_LINE_HEIGHT = 32;
const INTERNAL_FONT = 14;
const SMALL_FONT = 11;
const TERRITORY_ORIGIN_X = -40;
const TERRITORY_ORIGIN_Y = 648;
const TERRITORY_BOX_WIDTH = 54;
const TERRITORY_BOX_HEIGHT = 58;
const TERRITORY_BADGE_GAP = 6;
const TERRITORY_SLOT_GAP = 22;
const MAP_VIEW_BOX = '-80 -8 1420 730';
const SOCIAL_WORK_LICENSE_SENIORITY = [
    LicenseType.LICENSED_CLINICAL_SOCIAL_WORKER,
    LicenseType.LICENSED_MASTERS_SOCIAL_WORKER,
    LicenseType.LICENSED_BACHELORS_SOCIAL_WORKER,
];

interface MapFeature {
    id?: string | number;
    geometry: unknown;
}

interface CalloutShape {
    abbrev: string;
    d: string;
    cx: number;
    cy: number;
}

interface MapShape {
    abbrev: string;
    d: string;
    labelX: number;
    labelY: number;
    textAnchor: 'start' | 'middle';
    fontSize: number;
    hasLeader: boolean;
    leaderX1: number;
    leaderY1: number;
    leaderX2: number;
    leaderY2: number;
    badgeX: number;
    badgeY: number;
    badgeWidth: number;
    badgeHeight: number;
    badgeRadius: number;
}

const textWidth = (name: string, fontSize: number): number => name.length * fontSize * 0.56;

const buildStateShapes = (): MapShape[] => {
    const atlas = atlasJson as { objects: { states: unknown } };
    const collection = feature(atlasJson as never, atlas.objects.states as never) as {
        features: Array<MapFeature>;
    };
    const draw = geoPath(geoIdentity());
    const shapes: Array<MapShape> = [];
    const callouts: Array<CalloutShape> = [];

    collection.features.forEach((item) => {
        const fips = String(item.id).padStart(2, '0');
        const abbrev = FIPS_TO_ABBREV[fips];
        const bounds = draw.bounds(item as never);
        const centroid = draw.centroid(item as never);
        const outline = draw(item as never) || '';
        const width = bounds[1][0] - bounds[0][0];
        const height = bounds[1][1] - bounds[0][1];

        if (abbrev && CALLOUT_ABBREVS.includes(abbrev)) {
            callouts.push({
                abbrev,
                d: outline,
                cx: centroid[0],
                cy: centroid[1],
            });
        } else if (abbrev) {
            const fitsLarge = textWidth(abbrev.toUpperCase(), INTERNAL_FONT) < (width * 0.9) && height > 16;
            let fontSize = SMALL_FONT;

            if (fitsLarge) {
                fontSize = INTERNAL_FONT;
            }

            const nudge = LABEL_NUDGE[abbrev] || { x: 0, y: 0 };

            shapes.push({
                abbrev,
                d: outline,
                labelX: centroid[0] + nudge.x,
                labelY: centroid[1] + nudge.y,
                textAnchor: 'middle',
                fontSize,
                hasLeader: false,
                leaderX1: 0,
                leaderY1: 0,
                leaderX2: 0,
                leaderY2: 0,
                badgeX: 0,
                badgeY: 0,
                badgeWidth: 0,
                badgeHeight: 0,
                badgeRadius: 0,
            });
        }
    });

    callouts.sort((left, right) => left.cy - right.cy);

    let nextLabelY = CALLOUT_START_Y;

    callouts.forEach((item) => {
        const labelY = Math.max(item.cy, nextLabelY);

        nextLabelY = labelY + CALLOUT_LINE_HEIGHT;
        shapes.push({
            abbrev: item.abbrev,
            d: item.d,
            labelX: CALLOUT_BADGE_X + (CALLOUT_BADGE_WIDTH / 2),
            labelY,
            textAnchor: 'middle',
            fontSize: INTERNAL_FONT,
            hasLeader: true,
            leaderX1: item.cx,
            leaderY1: item.cy,
            leaderX2: CALLOUT_BADGE_X,
            leaderY2: labelY,
            badgeX: CALLOUT_BADGE_X,
            badgeY: labelY - (CALLOUT_BADGE_HEIGHT / 2),
            badgeWidth: CALLOUT_BADGE_WIDTH,
            badgeHeight: CALLOUT_BADGE_HEIGHT,
            badgeRadius: CALLOUT_BADGE_RADIUS,
        });
    });

    return shapes;
};

const buildTerritoryShapes = (): Array<MapShape> => {
    const collection = territoriesJson as { features: Array<MapFeature & { properties: { abbrev: string } }> };
    const shapes: Array<MapShape> = [];
    let originX = TERRITORY_ORIGIN_X;

    collection.features.forEach((item) => {
        const projection = geoMercator().fitExtent(
            [
                [originX, TERRITORY_ORIGIN_Y],
                [originX + TERRITORY_BOX_WIDTH, TERRITORY_ORIGIN_Y + TERRITORY_BOX_HEIGHT],
            ],
            item as never
        );
        const draw = geoPath(projection);
        const outline = draw(item as never) || '';
        const bounds = draw.bounds(item as never);
        const labelY = (bounds[0][1] + bounds[1][1]) / 2;
        const badgeX = bounds[1][0] + TERRITORY_BADGE_GAP;

        shapes.push({
            abbrev: item.properties.abbrev,
            d: outline,
            labelX: badgeX + (CALLOUT_BADGE_WIDTH / 2),
            labelY,
            textAnchor: 'middle',
            fontSize: INTERNAL_FONT,
            hasLeader: true,
            leaderX1: 0,
            leaderY1: 0,
            leaderX2: 0,
            leaderY2: 0,
            badgeX,
            badgeY: labelY - (CALLOUT_BADGE_HEIGHT / 2),
            badgeWidth: CALLOUT_BADGE_WIDTH,
            badgeHeight: CALLOUT_BADGE_HEIGHT,
            badgeRadius: CALLOUT_BADGE_RADIUS,
        });
        originX += TERRITORY_BOX_WIDTH + TERRITORY_BADGE_GAP + CALLOUT_BADGE_WIDTH + TERRITORY_SLOT_GAP;
    });

    return shapes;
};

const mapShapes: Array<MapShape> = buildStateShapes().concat(buildTerritoryShapes());

@Component({
    name: 'PrivilegeStateMap',
})
class PrivilegeStateMap extends Vue {
    @Prop({ default: () => [] }) privileges!: Array<License>;
    @Prop({ default: () => [] }) licenses!: Array<License>;
    @Prop({ default: '' }) homeJurisdiction!: string;

    //
    // Computed
    //
    get viewBox(): string {
        return MAP_VIEW_BOX;
    }

    get shapes(): Array<MapShape> {
        return mapShapes;
    }

    get leaderShapes(): Array<MapShape> {
        return this.shapes.filter((shape) => shape.hasLeader);
    }

    get leaderLineShapes(): Array<MapShape> {
        return this.leaderShapes.filter((shape) => CALLOUT_ABBREVS.includes(shape.abbrev));
    }

    get displayedPrivileges(): Array<License> {
        const activePrivileges = (this.privileges || []).filter((privilege) => (
            privilege?.status === LicenseStatus.ACTIVE
        ));
        const activeLicenses = (this.licenses || []).filter((license) => (
            license?.status === LicenseStatus.ACTIVE
        ));
        let displayed = activePrivileges;

        if (this.$isAppModeSocialWork) {
            displayed = this.seniorActiveSocialWorkPrivileges(activePrivileges);
        }

        return displayed.concat(activeLicenses);
    }

    get seniorSocialWorkLicenseType(): LicenseType | undefined {
        const privileges = this.privileges || [];
        const active = privileges.filter((privilege) => privilege?.status === LicenseStatus.ACTIVE);
        let seniorType: LicenseType | undefined;

        if (this.$isAppModeSocialWork) {
            seniorType = SOCIAL_WORK_LICENSE_SENIORITY.find((licenseType) => (
                active.some((privilege) => (privilege.licenseType as LicenseType | null) === licenseType)
            ));
        }

        return seniorType;
    }

    get privilegeAbbrevs(): Set<string> {
        const abbrevs = this.displayedPrivileges
            .map((privilege) => (privilege?.issueState?.abbrev || '').toLowerCase())
            .filter((abbrev) => abbrev !== '');

        return new Set(abbrevs);
    }

    get homeAbbrev(): string {
        return (this.homeJurisdiction || '').toLowerCase();
    }

    //
    // Methods
    //
    labelFor(abbrev: string): string {
        const state = new State({ abbrev });
        const upper = (state.abbrev || '').toUpperCase();
        const states = state.$tm('common.states') || [];
        const match = states.find((item) => item.abbrev === upper);
        let label = upper;

        if (match?.abbrev) {
            label = match.abbrev;
        }

        return label;
    }

    seniorActiveSocialWorkPrivileges(privileges: Array<License>): Array<License> {
        const seniorType = this.seniorSocialWorkLicenseType;
        let seniorPrivileges: Array<License> = [];

        if (seniorType) {
            seniorPrivileges = privileges.filter((privilege) => (
                privilege?.status === LicenseStatus.ACTIVE
                && (privilege.licenseType as LicenseType | null) === seniorType
            ));
        }

        return seniorPrivileges;
    }

    isHomeJurisdiction(abbrev: string): boolean {
        const isHome = this.homeAbbrev !== '' && this.homeAbbrev === abbrev;

        return isHome;
    }

    fillClass(abbrev: string): string {
        const isHome = this.isHomeJurisdiction(abbrev);
        const hasPrivilege = this.privilegeAbbrevs.has(abbrev);
        let className = 'state no-privilege';

        if (isHome) {
            className = 'state is-home';
        } else if (hasPrivilege) {
            className = 'state has-privilege';
        }

        return className;
    }

    badgeClass(abbrev: string): string {
        const isHome = this.isHomeJurisdiction(abbrev);
        const hasPrivilege = this.privilegeAbbrevs.has(abbrev);
        let className = 'callout-badge no-privilege';

        if (isHome) {
            className = 'callout-badge is-home';
        } else if (hasPrivilege) {
            className = 'callout-badge has-privilege';
        }

        return className;
    }

    // Privilege fills use a light abbreviation. Home and other labels stay dark.
    labelClass(shape: MapShape): string {
        const isHome = this.isHomeJurisdiction(shape.abbrev);
        const hasPrivilege = this.privilegeAbbrevs.has(shape.abbrev);
        const onPrivilegeFill = !shape.hasLeader && shape.textAnchor === 'middle' && hasPrivilege;
        let className = 'label';

        if (shape.hasLeader && isHome) {
            className = 'label callout-home';
        } else if (isHome) {
            className = 'label on-home';
        } else if (shape.hasLeader && hasPrivilege) {
            className = 'label callout';
        } else if (shape.hasLeader) {
            className = 'label callout-inactive';
        } else if (onPrivilegeFill) {
            className = 'label on-privilege';
        }

        return className;
    }
}

export default toNative(PrivilegeStateMap);
