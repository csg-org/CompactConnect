def handle_data_events(*args, **kwargs):
    from cc_common.runtime import bind_psypact_schemas_and_config

    bind_psypact_schemas_and_config()
    from handlers.data_events import handle_data_events as shared

    return shared(*args, **kwargs)
