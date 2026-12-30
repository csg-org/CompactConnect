def check_feature_flag(*args, **kwargs):
    from cc_common.runtime import bind_psypact_schemas_and_config

    bind_psypact_schemas_and_config()
    from handlers.check_feature_flag import check_feature_flag as shared

    return shared(*args, **kwargs)
