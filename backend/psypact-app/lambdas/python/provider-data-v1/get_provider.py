def get_provider(*args, **kwargs):
    from cc_common.runtime import bind_psypact_schemas_and_config

    bind_psypact_schemas_and_config()
    from handlers.providers import get_provider as shared

    return shared(*args, **kwargs)
