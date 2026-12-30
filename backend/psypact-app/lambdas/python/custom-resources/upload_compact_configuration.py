def upload_compact_configuration(*args, **kwargs):
    from cc_common.runtime import bind_psypact_schemas_and_config

    bind_psypact_schemas_and_config()
    from handlers.compact_config_uploader import on_event as shared

    return shared(*args, **kwargs)
