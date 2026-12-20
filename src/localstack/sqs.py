from nick_logger import Logger

from localstack.auth import AWSAuth

class SQSClient:
    def __init__(self, auth: AWSAuth, logger: Logger) -> None:
        self._auth = auth
        self._logger = logger

    async def create_queue(self, queue_name: str) -> str:
        async with self._auth.get_client() as client:
            response = await client.create_queue(QueueName=queue_name)
            self._logger.info(f"Created queue {queue_name}")
            return response["QueueUrl"]

    async def send_message(self, queue_url: str, message: str) -> str:
        async with self._auth.get_client() as client:
            response = await client.send_message(QueueUrl=queue_url, MessageBody=message)
            message_id = response["MessageId"]
            self._logger.info(f"Sent message {message_id}")
            return message_id


    async def receive_messages(self, queue_url: str) -> list[dict]:
        async with self._auth.get_client() as client:
            response = await client.receive_message(QueueUrl=queue_url)
            messages = response.get("Messages", [])
            message_count = len(messages)
            self._logger.info(f"Received messages {message_count}")
            return messages