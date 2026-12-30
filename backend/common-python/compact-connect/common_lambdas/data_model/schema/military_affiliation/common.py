# Copied from backend/compact-connect/lambdas/python/common/cc_common/data_model/schema/military_affiliation/common.py

from common_lambdas.data_model.schema.common import CCEnum
from common_lambdas.document_upload import ALLOWED_DOCUMENT_EXTENSIONS

SUPPORTED_MILITARY_AFFILIATION_FILE_EXTENSIONS = ALLOWED_DOCUMENT_EXTENSIONS


class MilitaryAffiliationStatus(CCEnum):
    INITIALIZING = 'initializing'
    ACTIVE = 'active'
    INACTIVE = 'inactive'


class MilitaryAffiliationType(CCEnum):
    MILITARY_MEMBER = 'militaryMember'
    MILITARY_MEMBER_SPOUSE = 'militaryMemberSpouse'


class MilitaryAuditStatus(CCEnum):
    """Status of military documentation audit by compact admins."""

    APPROVED = 'approved'
    DECLINED = 'declined'


MILITARY_AFFILIATIONS_DOCUMENT_TYPE_KEY_NAME = 'military-affiliations'

MILITARY_AFFILIATION_RECORD_TYPE = 'militaryAffiliation'
