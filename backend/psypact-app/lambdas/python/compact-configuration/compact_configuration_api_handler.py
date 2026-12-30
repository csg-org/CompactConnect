def compact_configuration_api_handler(*args, **kwargs):
    from cc_common.runtime import bind_psypact_schemas_and_config

    bind_psypact_schemas_and_config()
    from handlers.compact_configuration import compact_configuration_api_handler as shared

    return shared(*args, **kwargs)
