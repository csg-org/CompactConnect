def process_settled_transactions(*args, **kwargs):
    from cc_common.runtime import bind_psypact_schemas_and_config

    bind_psypact_schemas_and_config()
    from handlers.transaction_history import process_settled_transactions as shared

    return shared(*args, **kwargs)
