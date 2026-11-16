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
import en from '@/locales/en.json';
import es from '@/locales/es.json';
import { License } from '@models/License/License.model';
import { State } from '@models/State/State.model';
import territoriesJson from './territories.json';

// Territory outlines are Natural Earth 10m admin-0 map units (public domain).
// Each inset uses the largest island so the shape stays readable beside its name.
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
    hi: { x: 28, y: 8 },
    mi: { x: 6, y: 38 },
};
const CALLOUT_LABEL_X = 1008;
const CALLOUT_START_Y = 118;
const CALLOUT_LINE_HEIGHT = 22;
const INTERNAL_FONT = 14;
const SMALL_FONT = 11;
const TERRITORY_ORIGIN_X = -40;
const TERRITORY_ORIGIN_Y = 648;
const TERRITORY_BOX_WIDTH = 54;
const TERRITORY_BOX_HEIGHT = 58;
const TERRITORY_LABEL_GAP = 8;
const TERRITORY_SLOT_GAP = 36;
const TERRITORY_FONT = 13;
const MAP_VIEW_BOX = '-80 -8 1420 744';

interface MapFeature {
    id?: string | number;
    geometry: unknown;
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
}

interface CalloutShape {
    abbrev: string;
    d: string;
    cx: number;
    cy: number;
}

const localeStateLists = [en.common.states, es.common.states];

const longestName = (abbrev: string): string => {
    const upper = abbrev.toUpperCase();
    let longest = upper;

    localeStateLists.forEach((list) => {
        const match = list.find((item) => item.abbrev === upper);
        const full = match?.full || '';

        if (full.length > longest.length) {
            longest = full;
        }
    });

    return longest;
};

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
            const name = longestName(abbrev);
            const fitsLarge = textWidth(name, INTERNAL_FONT) < (width * 0.9) && height > 24;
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
            labelX: CALLOUT_LABEL_X,
            labelY,
            textAnchor: 'start',
            fontSize: INTERNAL_FONT,
            hasLeader: true,
            leaderX1: item.cx,
            leaderY1: item.cy,
            leaderX2: CALLOUT_LABEL_X - 8,
            leaderY2: labelY,
        });
    });

    return shapes;
};

const buildTerritoryShapes = (): Array<MapShape> => {
    const collection = territoriesJson as { features: Array<MapFeature & { properties: { abbrev: string } }> };
    const shapes: Array<MapShape> = [];
    let originX = TERRITORY_ORIGIN_X;

    collection.features.forEach((item) => {
        const name = longestName(item.properties.abbrev);
        const projection = geoMercator().fitExtent(
            [
                [originX, TERRITORY_ORIGIN_Y],
                [originX + TERRITORY_BOX_WIDTH, TERRITORY_ORIGIN_Y + TERRITORY_BOX_HEIGHT],
            ],
            item as never
        );
        const outline = geoPath(projection)(item as never) || '';

        shapes.push({
            abbrev: item.properties.abbrev,
            d: outline,
            labelX: originX + TERRITORY_BOX_WIDTH + TERRITORY_LABEL_GAP,
            labelY: TERRITORY_ORIGIN_Y + (TERRITORY_BOX_HEIGHT / 2),
            textAnchor: 'start',
            fontSize: TERRITORY_FONT,
            hasLeader: false,
            leaderX1: 0,
            leaderY1: 0,
            leaderX2: 0,
            leaderY2: 0,
        });
        originX += TERRITORY_BOX_WIDTH + TERRITORY_LABEL_GAP + textWidth(name, TERRITORY_FONT) + TERRITORY_SLOT_GAP;
    });

    return shapes;
};

const mapShapes: Array<MapShape> = buildStateShapes().concat(buildTerritoryShapes());

@Component({
    name: 'PrivilegeStateMap',
})
class PrivilegeStateMap extends Vue {
    @Prop({ default: () => [] }) privileges!: Array<License>;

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

    get privilegeAbbrevs(): Set<string> {
        const abbrevs = (this.privileges || [])
            .map((privilege) => (privilege?.issueState?.abbrev || '').toLowerCase())
            .filter((abbrev) => abbrev !== '');

        return new Set(abbrevs);
    }

    //
    // Methods
    //
    nameFor(abbrev: string): string {
        const state = new State({ abbrev });

        return state.name();
    }

    fillClass(abbrev: string): string {
        const hasPrivilege = this.privilegeAbbrevs.has(abbrev);
        let className = 'state no-privilege';

        if (hasPrivilege) {
            className = 'state has-privilege';
        }

        return className;
    }

    // Names drawn on a privilege fill are white. Leader and territory names sit on the page, so they stay dark.
    labelClass(shape: MapShape): string {
        const onPrivilegeFill = shape.textAnchor === 'middle' && this.privilegeAbbrevs.has(shape.abbrev);
        let className = 'label';

        if (onPrivilegeFill) {
            className = 'label on-privilege';
        }

        return className;
    }
}

export default toNative(PrivilegeStateMap);
