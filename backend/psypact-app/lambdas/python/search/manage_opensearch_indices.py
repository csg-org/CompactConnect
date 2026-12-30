def manage_opensearch_indices(*args, **kwargs):
    from cc_common.runtime import bind_psypact_schemas_and_config

    bind_psypact_schemas_and_config()
    from handlers.manage_opensearch_indices import on_event as shared

    return shared(*args, **kwargs)
