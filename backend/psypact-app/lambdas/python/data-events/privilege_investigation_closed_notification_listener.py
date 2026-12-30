def privilege_investigation_closed_notification_listener(*args, **kwargs):
    from cc_common.runtime import bind_psypact_schemas_and_config

    bind_psypact_schemas_and_config()
    from handlers.investigation_events import privilege_investigation_closed_notification_listener as shared

    return shared(*args, **kwargs)
