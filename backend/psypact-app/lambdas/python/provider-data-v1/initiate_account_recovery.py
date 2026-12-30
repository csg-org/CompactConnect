def initiate_account_recovery(*args, **kwargs):
    from cc_common.runtime import bind_psypact_schemas_and_config

    bind_psypact_schemas_and_config()
    from handlers.account_recovery import initiate_account_recovery as shared

    return shared(*args, **kwargs)
