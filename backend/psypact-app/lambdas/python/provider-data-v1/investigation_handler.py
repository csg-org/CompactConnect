def investigation_handler(*args, **kwargs):
    from cc_common.runtime import bind_psypact_schemas_and_config, bind_runtime_config

    bind_psypact_schemas_and_config()
    from handlers import encumbrance as encumbrance
    from handlers import investigation as investigation

    bind_runtime_config(investigation)
    # Closing an investigation with an encumbrance calls the encumbrance helper, which has its own config.
    bind_runtime_config(encumbrance)
    return investigation.investigation_handler(*args, **kwargs)
