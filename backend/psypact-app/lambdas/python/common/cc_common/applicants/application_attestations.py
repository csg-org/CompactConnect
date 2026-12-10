"""Which current attestations are copied onto a new application.

The compact configuration table holds every version. An application stores one
frozen copy, and a later answer changes only ``value``.
"""

from collections.abc import Mapping, Sequence

from common_lambdas.exceptions import CCInternalException, CCInvalidRequestException

from cc_common.applicants.application_state import SectionName

SECTION_ATTESTATION_IDS: dict[str, tuple[str, ...]] = {
    SectionName.EDUCATION.value: ('education-institutional-verification',),
    SectionName.CONDUCT_HISTORY.value: (
        'rejected-or-denied-licensure-application',
        'disciplined-by-licensing-board',
        'jurisdiction-limited-practice',
        'publicly-reported-non-disciplinary-action',
        'disciplined-while-holding-professional-license',
        'voluntarily-surrendered-or-restricted-professional-license',
        'disciplinary-action-as-professional',
        'refused-renewal-of-any-professional-license',
        'registered-sex-offender',
        'subject-of-current-proceeding-or-investigation',
        'aided-or-abetted-another-individual-practicing-psychology',
        'practiced-psychology-without-license-or-exemption',
        'physically-or-mentally-incapable',
        'drugs-or-alcohol-affecting-competency',
        'malpractice-action-or-settlement',
        'action-by-ethics-committee',
        'denied-revoked-suspended-restricted-staff-membership',
        'status-as-provider-revoked-suspended-restricted-by-payor',
        'professional-liability-insurance-canceled',
        'governmental-agency-substantiated-allegations',
        'information-true-and-complete',
    ),
    SectionName.HOME_STATE.value: ('comply-with-state-requirements',),
    SectionName.ACKNOWLEDGEMENTS.value: (
        'home-state-is-psypact-state-with-active-license',
        'telepsychology-only-while-present-in-home-state',
        'update-home-state-within-30-days',
        'not-make-false-or-misleading-representations',
        'protect-health-and-safety-of-citizens',
        'failure-to-abide-by-acknowledgements-will-result-in-revocation',
        'agree-to-report-complaint-or-discipline',
        'sign-and-submit',
        'information-presented-is-factual',
    ),
    SectionName.PAYMENT.value: ('submission-does-not-guarantee-approval',),
}


def freeze_attestations(latest_by_id: Mapping) -> list[dict]:
    """Copy the latest text and version for every mapped id. Each answer starts unset."""
    frozen = []
    for section_name, attestation_ids in SECTION_ATTESTATION_IDS.items():
        for attestation_id in attestation_ids:
            source = latest_by_id.get(attestation_id)
            if not source or source.get('text') is None or source.get('version') is None:
                raise CCInternalException(f'Missing current attestation {attestation_id}')
            frozen.append(
                {
                    'attestationId': attestation_id,
                    'sectionName': section_name,
                    'text': source['text'],
                    'version': int(source['version']),
                    'value': None,
                }
            )
    return frozen


def public_attestations(frozen: Sequence[Mapping], section_name: str) -> list[dict]:
    """The section array returned to the UI, in the mapped order."""
    wanted = SECTION_ATTESTATION_IDS.get(section_name)
    if not wanted:
        return []
    by_id = {
        row.get('attestationId'): row
        for row in frozen
        if row.get('sectionName') == section_name and row.get('attestationId')
    }
    return [
        {
            'attestationId': attestation_id,
            'text': by_id[attestation_id]['text'],
            'version': int(by_id[attestation_id]['version']),
            'value': by_id[attestation_id].get('value'),
        }
        for attestation_id in wanted
        if attestation_id in by_id
    ]


def _section_for(attestation_id: str) -> str | None:
    for section_name, attestation_ids in SECTION_ATTESTATION_IDS.items():
        if attestation_id in attestation_ids:
            return section_name
    return None


def apply_attestation_answers(
    frozen: Sequence[Mapping],
    section_name: str,
    submitted: Sequence[Mapping],
) -> list[dict]:
    """Set ``value`` on the frozen rows for this section. Text and version stay put."""
    updated = [dict(row) for row in frozen]
    index_by_id = {row['attestationId']: index for index, row in enumerate(updated)}
    seen: set[str] = set()
    for answer in submitted:
        attestation_id = answer.get('attestationId')
        if not isinstance(attestation_id, str) or not attestation_id or attestation_id in seen:
            raise CCInvalidRequestException('Each attestation answer needs its own attestationId')
        seen.add(attestation_id)
        if _section_for(attestation_id) != section_name or attestation_id not in index_by_id:
            raise CCInvalidRequestException(f'Attestation {attestation_id} is not part of {section_name}')
        if 'value' not in answer:
            raise CCInvalidRequestException(f'Attestation {attestation_id} needs a value')
        value = answer.get('value')
        if value not in (None, True, False):
            raise CCInvalidRequestException(f'Attestation {attestation_id} value must be true, false, or null')
        updated[index_by_id[attestation_id]]['value'] = value
    return updated
