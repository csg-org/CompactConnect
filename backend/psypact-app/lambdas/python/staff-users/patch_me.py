def patch_me(*args, **kwargs):
    from cc_common.runtime import bind_psypact_schemas_and_config

    bind_psypact_schemas_and_config()
    from handlers.me import patch_me as shared

    return shared(*args, **kwargs)
