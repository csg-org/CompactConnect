def investigation_handler(*args, **kwargs):
    from cc_common.runtime import bind_runtime_config, install

    install()
    from handlers import investigation as investigation

    bind_runtime_config(investigation)
    return investigation.investigation_handler(*args, **kwargs)
