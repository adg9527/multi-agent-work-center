import pika
import sys

class AgentLogProducer:
    def __init__(
            self, 
            host: str='192.168.79.100',
            port: int=5672,
            exchange: str='amq.topic',
            routing_key: str='agent.log',
            username: str='guest',
            password: str='guest'
        ):
        self.host = host
        self.port = port
        self.exchange = exchange
        self.routing_key = routing_key
        self.channel = None
        self.connection = None
        self.username = username
        self.password = password

    def CreateConnection(self):
        self.connection = pika.Connection(
            pika.ConnectionParameters(
                host=self.host, 
                port=self.port,
                credentials=pika.PlainCredentials(
                    username=self.username,
                    password=self.password
                )
            ))
        self.channel = self.connection.channel()
        # amq.* 是 RabbitMQ 内置交换机（durable=true），已存在，无需也不应声明；
        # 自定义交换机才声明，durable 与内置保持一致
        if not self.exchange.startswith('amq.'):
            self.channel.exchange_declare(exchange=self.exchange, exchange_type='topic', durable=True)
        return self.channel
        
    def PublishLog(self, message):
        if self.channel is None:
            self.CreateConnection()
        self.channel.basic_publish(exchange=self.exchange, routing_key=self.routing_key, body=message)

    def CloseConnection(self):
        if self.connection is not None:
            self.connection.close()
            self.connection = None
            self.channel = None

if __name__ == "__main__":
    producer = AgentLogProducer()
    
    while True:
        messages = input("请输入日志消息: ")
        producer.PublishLog(messages)