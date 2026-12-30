def manage_feature_flag(*args, **kwargs):
    from cc_common.runtime import bind_psypact_schemas_and_config

    bind_psypact_schemas_and_config()
    from handlers.manage_feature_flag import on_event as shared

    return shared(*args, **kwargs)
