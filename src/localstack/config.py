import os

class AWSConfig:
    def __init__(self) -> None:
        self.access_key = os.getenv("AWS_ACCESS_KEY_ID")
        self.secret_key = os.getenv("AWS_SECRET_ACCESS_KEY")
        self.region = os.getenv("AWS_DEFAULT_REGION")
        self.endpoint_url = os.getenv("AWS_ENDPOINT_URL")
        self.role_arn = os.getenv("AWS_ROLE_ARN")
        self.external_id = os.getenv("AWS_EXTERNAL_ID")
        self._validate_config()


    def _validate_config(self) -> None:
        required_fields = {
            "access_key": self.access_key,
            "secret_key": self.secret_key,
            "region": self.region,
            "endpoint_url": self.endpoint_url,
            "role_arn": self.role_arn,
            "external_id": self.external_id,
        }
        for name, value in required_fields.items():
            if not value:
                raise ValueError(f"Missing required field: {name}")




