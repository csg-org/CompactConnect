from common_constructs.common_lambdas_sync import stage_shared_lambda_overlay
from common_constructs.python_function import PythonFunction as SharedPythonFunction
from constructs import Construct


class PythonFunction(SharedPythonFunction):
    """PSYPACT Python Lambda.

    The first import of the shared handler tree takes about 22 seconds at 128 MB.
    1024 MB is about one vCPU, which finishes that import inside the smoke client's
    10 second timeout and Cognito's pre-token limit. A caller that passes
    memory_size keeps that value.
    """

    def __init__(self, scope: Construct, construct_id: str, **kwargs):
        kwargs.setdefault('memory_size', 1024)
        if kwargs.get('entry') is None:
            kwargs['entry'] = stage_shared_lambda_overlay(kwargs['lambda_dir'])
        super().__init__(scope, construct_id, **kwargs)
