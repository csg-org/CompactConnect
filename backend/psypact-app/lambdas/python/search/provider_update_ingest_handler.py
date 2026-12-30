def provider_update_ingest_handler(*args, **kwargs):
    from cc_common.runtime import bind_psypact_schemas_and_config

    bind_psypact_schemas_and_config()
    from handlers.provider_update_ingest import provider_update_ingest_handler as shared

    return shared(*args, **kwargs)
