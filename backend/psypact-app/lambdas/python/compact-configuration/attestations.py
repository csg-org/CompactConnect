def attestations(*args, **kwargs):
    from cc_common.runtime import bind_psypact_schemas_and_config

    bind_psypact_schemas_and_config()
    from handlers.attestations import attestations as shared

    return shared(*args, **kwargs)
