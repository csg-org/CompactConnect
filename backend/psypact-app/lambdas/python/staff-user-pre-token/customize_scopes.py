def customize_scopes(*args, **kwargs):
    from cc_common.runtime import bind_psypact_schemas_and_config

    bind_psypact_schemas_and_config()
    from main import customize_scopes as shared

    return shared(*args, **kwargs)
