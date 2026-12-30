def populate_provider_documents(*args, **kwargs):
    from cc_common.runtime import bind_psypact_schemas_and_config

    bind_psypact_schemas_and_config()
    from handlers.populate_provider_documents import populate_provider_documents as shared

    return shared(*args, **kwargs)
