def cleanup_records(*args, **kwargs):
    from cc_common.runtime import bind_psypact_schemas_and_config

    bind_psypact_schemas_and_config()
    from handlers.cleanup_records import cleanup_records as shared

    return shared(*args, **kwargs)
