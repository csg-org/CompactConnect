def expiry_deactivation(*args, **kwargs):
    from cc_common.runtime import bind_psypact_schemas_and_config

    bind_psypact_schemas_and_config()
    from handlers.expiry_deactivation import handler as _handler

    return _handler(*args, **kwargs)
