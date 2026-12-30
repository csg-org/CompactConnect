def backup_handler(*args, **kwargs):
    from cc_common.runtime import bind_psypact_schemas_and_config

    bind_psypact_schemas_and_config()
    from handlers.cognito_backup import backup_handler as shared

    return shared(*args, **kwargs)
