def verify_ses_email_identity(*args, **kwargs):
    from cc_common.runtime import bind_psypact_schemas_and_config

    bind_psypact_schemas_and_config()
    from handlers.ses_email_identity_verification_handler import on_event as shared

    return shared(*args, **kwargs)
