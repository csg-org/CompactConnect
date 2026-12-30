def copy_records(*args, **kwargs):
    from cc_common.runtime import bind_psypact_schemas_and_config

    bind_psypact_schemas_and_config()
    from handlers.copy_records import copy_records as shared

    return shared(*args, **kwargs)
