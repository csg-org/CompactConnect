def public_get_provider(*args, **kwargs):
    from cc_common.runtime import bind_psypact_schemas_and_config

    bind_psypact_schemas_and_config()
    from handlers.public_lookup import public_get_provider as shared

    return shared(*args, **kwargs)
