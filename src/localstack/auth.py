import aioboto3
from localstack.config import AWSConfig


class AWSAuth:
    def __init__(self, config: AWSConfig) -> None:
        self._config = config
        self._assumed_session: aioboto3.Session | None = None
        self._session = aioboto3.Session(
            aws_access_key_id=config.access_key,
            aws_secret_access_key=config.secret_key,
            region_name=config.region
        )

    def get_client(self):
        if self._assumed_session is None:
            raise RuntimeError("AssumeRole must be called first")
        return self._assumed_session.client(
            service_name="sqs",
            endpoint_url=self._config.endpoint_url
        )

    async def assume_role(self) -> None:
        async with self._session.client(
            service_name="sts",
            endpoint_url=self._config.endpoint_url
        ) as client:
            response = await client.assume_role(
                RoleArn=self._config.role_arn,
                RoleSessionName="sqs-session",
                ExternalId=self._config.external_id
            )
        credentials = response["Credentials"]
        self._assumed_session = aioboto3.Session(
            aws_access_key_id=credentials["AccessKeyId"],
            aws_secret_access_key=credentials["SecretAccessKey"],
            aws_session_token=credentials["SessionToken"],
            region_name=self._config.region
        )