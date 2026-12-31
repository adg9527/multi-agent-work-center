import logging
import time

import pika

from ..Producers.RabbitMQTopicProducer import NAMED_QUEUE_ARGUMENTS

logger = logging.getLogger(__name__)

class AgentLogConsumer:
    def __init__(
            self, 
            host:str = '192.168.79.100',
            port: int = 5672,
            exchange: str = 'amq.topic',
            routing_key: str = 'agent.log',
            username: str = 'guest',
            password: str = 'guest',
            queue: str | None = None
        ):
        self.host = host
        self.port = port
        self.exchange = exchange
        self.routing_key = routing_key
        self.username = username
        self.password = password
        self.queue = queue
        self.messages = ""
        self.connection = None
        self.channel = None
        self.queue_name = None

    def connect(self):
        self.connection = pika.BlockingConnection(
            pika.ConnectionParameters(
                self.host,
                self.port,
                credentials=pika.PlainCredentials(
                    self.username,
                    self.password
                )
            )
        )
        self.channel = self.connection.channel()
        # amq.* 是 RabbitMQ 内置交换机（durable=true），已存在，无需声明
        if not self.exchange.startswith('amq.'):
            self.channel.exchange_declare(exchange=self.exchange, exchange_type='topic', durable=True)
        if self.queue:
            # 指定队列名时使用持久化队列，消息会在消费者离线期间保留
            result = self.channel.queue_declare(
                queue=self.queue, durable=True, arguments=NAMED_QUEUE_ARGUMENTS
            )
        else:
            # 默认创建临时独占队列，只接收启动之后发布的消息
            result = self.channel.queue_declare(queue='', exclusive=True)
        self.queue_name = result.method.queue
        self.channel.queue_bind(exchange=self.exchange, queue=self.queue_name, routing_key=self.routing_key)
        return self.channel, self.queue_name

    def callback(self, ch, method, props, body):
        self.messages = body.decode(errors="replace")
        print(f"Received message: {self.messages}")

    def start(self):
        if self.channel is None:
            self.connect()
        self.channel.basic_consume(queue=self.queue_name, on_message_callback=self.callback, auto_ack=True)
        self.channel.start_consuming()

    def receive(self, timeout: float = 2.0) -> str:
        """最多等待 timeout 秒，取到一条消息就返回；超时返回空字符串。"""
        if self.channel is None:
            self.connect()
        deadline = time.monotonic() + timeout
        while True:
            method, props, body = self.channel.basic_get(queue=self.queue_name, auto_ack=True)
            if method is not None:
                self.messages = body.decode(errors="replace")
                logger.info("Received message: %s", self.messages)
                return self.messages
            if time.monotonic() >= deadline:
                return ""
            time.sleep(0.05)

    def close(self):
        if hasattr(self, 'connection') and self.connection is not None:
            self.connection.close()
            self.connection = None
            self.channel = None
            self.queue_name = None

if __name__ == "__main__":
    consumer = AgentLogConsumer()
    consumer.start()
