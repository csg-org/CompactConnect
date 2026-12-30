def execution_status_reconciler(*args, **kwargs):
    from cc_common.runtime import bind_psypact_schemas_and_config

    bind_psypact_schemas_and_config()
    from handlers.execution_status_reconciler import handler as _handler

    return _handler(*args, **kwargs)
