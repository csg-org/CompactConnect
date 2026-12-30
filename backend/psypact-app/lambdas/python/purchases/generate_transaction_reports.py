def generate_transaction_reports(*args, **kwargs):
    from cc_common.runtime import bind_psypact_schemas_and_config

    bind_psypact_schemas_and_config()
    from handlers.transaction_reporting import generate_transaction_reports as shared

    return shared(*args, **kwargs)
