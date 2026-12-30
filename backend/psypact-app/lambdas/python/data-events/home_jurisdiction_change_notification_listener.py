def home_jurisdiction_change_notification_listener(*args, **kwargs):
    from cc_common.runtime import bind_psypact_schemas_and_config

    bind_psypact_schemas_and_config()
    from handlers.home_jurisdiction_events import home_jurisdiction_change_notification_listener as shared

    return shared(*args, **kwargs)
