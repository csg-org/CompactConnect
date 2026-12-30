def post_payment_processor_credentials(*args, **kwargs):
    from cc_common.runtime import bind_psypact_schemas_and_config

    bind_psypact_schemas_and_config()
    from handlers.credentials import post_payment_processor_credentials as shared

    return shared(*args, **kwargs)
