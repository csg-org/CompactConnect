def query_providers(*args, **kwargs):
    from cc_common.runtime import bind_psypact_schemas_and_config

    bind_psypact_schemas_and_config()
    from handlers.providers import query_providers as shared

    return shared(*args, **kwargs)
